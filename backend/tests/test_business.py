from decimal import Decimal
from uuid import uuid4


def account(api, email="owner@example.com"):
    r = api.post(
        "/auth/register",
        json={"nombre": "Arian", "colmado": "La Esquina", "email": email, "password": "correct-horse-123"},
    )
    assert r.status_code == 201, r.text
    token = api.post("/auth/login", data={"username": email, "password": "correct-horse-123"}).json()[
        "access_token"
    ]
    headers = {"Authorization": "Bearer " + token}
    # Sin caja abierta no se puede cobrar; las pruebas de negocio parten con una abierta.
    assert api.post("/caja/abrir", headers=headers, json={"monto_inicial": 0}).status_code == 201
    return headers


def setup(api, headers):
    cat = api.post("/categorias", headers=headers, json={"nombre": "Alimentos"}).json()
    r = api.post(
        "/productos",
        headers=headers,
        json={
            "nombre": "Arroz",
            "id_categoria": cat["id"],
            "precio_compra": "20.10",
            "precio_venta": "35.50",
        },
    )
    assert r.status_code == 201, r.text
    product = r.json()
    assert (
        api.post(
            f"/productos/{product['id']}/stock",
            headers=headers,
            json={"cantidad": 10, "motivo": "Compra inicial"},
        ).status_code
        == 200
    )
    customer = api.post(
        "/clientes",
        headers=headers,
        json={
            "nombre": "Ana",
            "telefono": "+18095551234",
            "limite_credito": "200",
            "consentimiento_whatsapp": True,
        },
    ).json()
    return product["id"], customer["id"]


def sale(product, customer=None, quantity=2, ref=None):
    return {
        "referencia": ref or str(uuid4()),
        "metodo_pago": "fiao" if customer else "efectivo",
        "id_cliente": customer,
        "detalles": [{"id_producto": product, "cantidad": quantity}],
    }


def test_sale_credit_payment_and_reports(api):
    h = account(api)
    p, c = setup(api, h)
    data = sale(p, c)
    r = api.post("/ventas", headers=h, json=data)
    assert r.status_code == 201, r.text
    assert float(r.json()["total"]) == 71
    assert api.post("/ventas", headers=h, json=data).json()["id"] == r.json()["id"]
    assert api.get("/productos", headers=h).json()[0]["stock"] == 8
    debt = api.get("/deudas", headers=h).json()[0]
    pay = {"referencia": str(uuid4()), "monto": "21.00"}
    url = f"/deudas/{debt['id']}/abonos"
    assert api.post(url, headers=h, json=pay).status_code == 201
    assert api.post(url, headers=h, json=pay).status_code == 201
    assert float(api.get("/clientes", headers=h).json()[0]["saldo"]) == 50
    assert api.post(url, headers=h, json={"referencia": str(uuid4()), "monto": "51"}).status_code == 409
    assert api.get(f"/whatsapp/{c}", headers=h).json()["url"].startswith("https://wa.me/18095551234")
    from datetime import datetime, timedelta, timezone

    today = datetime.now(timezone(timedelta(hours=-4))).date().isoformat()
    report = api.get("/reportes", headers=h, params={"desde": today, "hasta": today}).json()
    assert report["ventas"] == 1
    assert float(report["total"]) == 71
    assert float(report["deuda_pendiente"]) == 50


def test_rejections_rollback_and_isolation(api):
    h = account(api)
    p, c = setup(api, h)
    assert api.post("/ventas", headers=h, json=sale(p, c, 6)).status_code == 409
    assert api.get("/productos", headers=h).json()[0]["stock"] == 10
    assert api.post("/ventas", headers=h, json=sale(p, quantity=11)).status_code == 409
    data = sale(p)
    data["detalles"][0]["precio_venta"] = "0.01"
    assert api.post("/ventas", headers=h, json=data).status_code == 422
    data = sale(p)
    data["detalles"].append(data["detalles"][0])
    assert api.post("/ventas", headers=h, json=data).status_code == 422
    other = account(api, "other@example.com")
    assert api.get("/productos", headers=other).json() == []
    assert api.post("/ventas", headers=other, json=sale(p)).status_code == 404
    assert api.get(f"/whatsapp/{c}", headers=other).status_code == 404
    assert api.get("/productos").status_code == 401


def test_roles_and_disabled_user(api):
    h = account(api)
    data = {"nombre": "Cajero", "email": "cashier@example.com", "password": "correct-horse-123"}
    emp = api.post("/auth/usuarios", headers=h, json=data).json()
    token = api.post("/auth/login", data={"username": data["email"], "password": data["password"]}).json()[
        "access_token"
    ]
    cashier = {"Authorization": "Bearer " + token}
    assert api.post("/categorias", headers=cashier, json={"nombre": "No"}).status_code == 403
    assert api.post("/auth/usuarios", headers=cashier, json=data).status_code == 403
    assert api.patch(f"/auth/usuarios/{emp['id']}/estado?activo=false", headers=h).status_code == 200
    assert api.get("/auth/me", headers=cashier).status_code == 401
    data.update({"colmado": "Bad", "rol": "admin"})
    assert api.post("/auth/register", json=data).status_code == 422


def test_pagination_and_input_validation(api):
    h = account(api)
    assert (
        api.post(
            "/auth/register",
            json={
                "nombre": "Test",
                "colmado": "x" * 121,
                "email": "invalid-length@example.com",
                "password": "correct-horse-123",
            },
        ).status_code
        == 422
    )
    assert api.get("/reportes?desde=9999-12-31&hasta=9999-12-31", headers=h).status_code == 422
    assert api.get("/productos?limit=201", headers=h).status_code == 422
    assert api.post("/clientes", headers=h, json={"nombre": "", "telefono": "abc"}).status_code == 422
    assert api.get("/reportes?desde=2026-10-31&hasta=2026-10-01", headers=h).status_code == 422


def test_search_finds_customers_beyond_first_page(api):
    from app.models import Cliente

    h = account(api)
    store = api.get("/auth/me", headers=h).json()["colmado_id"]
    with api.db_factory() as db:
        db.add_all(
            Cliente(colmado_id=store, nombre=f"Cliente {i:04}", telefono="+18095551234") for i in range(250)
        )
        db.commit()
    assert len(api.get("/clientes?limit=200", headers=h).json()) == 200
    found = api.get("/clientes?q=Cliente%200249", headers=h).json()
    assert len(found) == 1
    assert found[0]["nombre"] == "Cliente 0249"


def test_search_ignores_case_accents_and_wildcards(api):
    h = account(api)
    cat = api.post("/categorias", headers=h, json={"nombre": "Víveres"}).json()
    for name, code in (("Café Molido", "7461234500017"), ("Azúcar crema", None), ("Jabón 100%", None)):
        r = api.post(
            "/productos",
            headers=h,
            json={
                "nombre": name,
                "id_categoria": cat["id"],
                "codigo_barras": code,
                "precio_compra": "10",
                "precio_venta": "15",
            },
        )
        assert r.status_code == 201, r.text
    names = lambda q: [p["nombre"] for p in api.get("/productos", params={"q": q}, headers=h).json()]  # noqa: E731
    assert names("cafe") == ["Café Molido"]
    assert names("AZUCAR") == ["Azúcar crema"]
    assert names("74612345") == ["Café Molido"]
    assert names("100%") == ["Jabón 100%"]
    assert names("%") == ["Jabón 100%"]
    assert len(names("  ")) == 3
    api.post("/clientes", headers=h, json={"nombre": "José Núñez", "telefono": "+18095550000"})
    found = api.get("/clientes", params={"q": "jose nunez"}, headers=h).json()
    assert [c["nombre"] for c in found] == ["José Núñez"]
    assert len(api.get("/clientes", params={"q": "555000"}, headers=h).json()) == 1


def test_itbis_fiscal_data_summary_and_export(api):
    from datetime import date

    h = account(api)
    cat = api.post("/categorias", headers=h, json={"nombre": "Víveres"}).json()

    def product(name, price, rate):
        r = api.post(
            "/productos",
            headers=h,
            json={
                "nombre": name,
                "id_categoria": cat["id"],
                "precio_compra": "1",
                "precio_venta": price,
                "tasa_itbis": rate,
            },
        )
        assert r.status_code == 201, r.text
        pid = r.json()["id"]
        api.post(f"/productos/{pid}/stock", headers=h, json={"cantidad": 50, "motivo": "Compra"})
        return pid

    soda = product("Refresco", "118.00", 18)
    rice = product("Arroz", "50.00", 0)
    assert api.post(
        "/productos",
        headers=h,
        json={"nombre": "X", "id_categoria": cat["id"], "precio_compra": "1", "precio_venta": "1", "tasa_itbis": 12},
    ).status_code == 422

    # Datos fiscales del cliente: acepta guiones, rechaza longitudes inválidas.
    bad = {"nombre": "Ferretería", "telefono": "+18095550000", "rnc": "1234"}
    assert api.post("/clientes", headers=h, json=bad).status_code == 422
    client = api.post(
        "/clientes",
        headers=h,
        json={"nombre": "Ferretería", "telefono": "+18095550000", "rnc": "1-01-23456-7", "razon_social": "Ferretería SRL"},
    ).json()
    assert client["rnc"] == "101234567"

    sale = api.post(
        "/ventas",
        headers=h,
        json={
            "referencia": str(uuid4()),
            "metodo_pago": "efectivo",
            "id_cliente": client["id"],
            "detalles": [{"id_producto": soda, "cantidad": 2}, {"id_producto": rice, "cantidad": 1}],
        },
    ).json()
    assert Decimal(sale["total"]) == Decimal("286.00")
    assert Decimal(sale["impuesto"]) == Decimal("36.00")  # 236 * 18/118
    assert Decimal(sale["subtotal"]) == Decimal("250.00")
    lines = {d["nombre"]: d for d in sale["detalles"]}
    assert (lines["Refresco"]["tasa_itbis"], Decimal(lines["Refresco"]["itbis"])) == (18, Decimal("36.00"))
    assert (lines["Arroz"]["tasa_itbis"], Decimal(lines["Arroz"]["itbis"])) == (0, Decimal("0.00"))

    today = date.today().isoformat()
    report = api.get(f"/reportes?desde={today}&hasta={today}", headers=h)
    if report.json()["ventas"]:  # el día dominicano puede diferir del día UTC del servidor
        assert Decimal(report.json()["itbis"]) == Decimal("36.00")

    # Datos fiscales del colmado y pasos de incorporación.
    assert api.get("/colmado", headers=h).json()["pasos_fe"] == []
    assert api.put("/colmado", headers=h, json={"rnc": "12345"}).status_code == 422
    store = api.put(
        "/colmado",
        headers=h,
        json={"rnc": "401-00000-1", "razon_social": "La Esquina SRL", "pasos_fe": ["certificado", "rnc"]},
    ).json()
    assert store["rnc"] == "401000001"
    assert store["pasos_fe"] == ["rnc", "certificado"]

    summary = api.get("/fiscal/resumen", headers=h).json()
    assert summary["ventas_30_dias"] == 1
    assert summary["recomendacion"] == "facturador_gratuito"
    assert summary["ventas_con_rnc_30_dias"] == 1
    assert Decimal(str(summary["mes"]["itbis"])) == Decimal("36.00")

    export = api.get(f"/ventas/exportar?desde=2026-01-01&hasta={date.today().isoformat()}", headers=h)
    assert export.status_code == 200
    assert export.headers["content-type"].startswith("text/csv")
    rows = export.text.lstrip("\ufeff").splitlines()
    assert rows[0].startswith("venta,fecha,hora,metodo_pago")
    assert len(rows) == 3
    assert "101234567" in rows[1] and "Ferretería SRL" in rows[1]

    cashier = {"nombre": "Caja", "email": "caja@example.com", "password": "correct-horse-123", "rol": "cajero"}
    api.post("/auth/usuarios", headers=h, json=cashier)
    token = api.post("/auth/login", data={"username": "caja@example.com", "password": "correct-horse-123"}).json()
    ch = {"Authorization": "Bearer " + token["access_token"]}
    assert api.get("/ventas/exportar?desde=2026-01-01&hasta=2026-01-02", headers=ch).status_code == 403
    assert api.put("/colmado", headers=ch, json={}).status_code == 403


def money(value):
    return Decimal(str(value)).quantize(Decimal("0.01"))


def test_partial_return_and_void_adjust_stock_debt_itbis_and_reports(api):
    from datetime import date, timedelta

    h = account(api)
    p, c = setup(api, h)  # Arroz 35.50 con ITBIS 18 %, 10 unidades; Ana con límite 200
    sold = api.post("/ventas", headers=h, json=sale(p, c, 4)).json()
    assert money(sold["total"]) == Decimal("142.00") and money(sold["impuesto"]) == Decimal("21.66")
    returns, void = f"/ventas/{sold['id']}/devoluciones", f"/ventas/{sold['id']}/anular"

    def back(qty, ref=None, motivo="Producto dañado"):
        body = {"referencia": ref or str(uuid4()), "motivo": motivo}
        return api.post(returns, headers=h, json={**body, "detalles": [{"id_producto": p, "cantidad": qty}]})

    def stock():
        return api.get("/productos", headers=h).json()[0]["stock"]

    def saldo():
        return money(api.get("/clientes", headers=h).json()[0]["saldo"])

    # Solo dueño o administrador, con motivo, y nunca más de lo vendido.
    data = {"nombre": "Caja", "email": "caja@example.com", "password": "correct-horse-123"}
    api.post("/auth/usuarios", headers=h, json=data)
    token = api.post("/auth/login", data={"username": data["email"], "password": data["password"]}).json()
    cashier = {"Authorization": "Bearer " + token["access_token"]}
    assert api.post(void, headers=cashier, json={"referencia": str(uuid4()), "motivo": "Error"}).status_code == 403
    assert api.post(void, headers=h, json={"referencia": str(uuid4())}).status_code == 422
    assert back(1, motivo="ab").status_code == 422
    assert back(5).status_code == 409
    missing = {"referencia": str(uuid4()), "motivo": "Error", "detalles": [{"id_producto": 999, "cantidad": 1}]}
    assert api.post(returns, headers=h, json=missing).status_code == 422
    other = account(api, "other@example.com")
    assert api.post(void, headers=other, json={"referencia": str(uuid4()), "motivo": "Error"}).status_code == 404
    assert stock() == 6 and saldo() == Decimal("142.00")

    # Devolución parcial: vuelve al inventario y descuenta el fiao; reintentar no duplica.
    ref = str(uuid4())
    first = back(1, ref)
    assert first.status_code == 201, first.text
    r = first.json()
    assert (money(r["total"]), money(r["impuesto"]), money(r["reembolso"])) == (
        Decimal("35.50"),
        Decimal("5.42"),
        Decimal("0.00"),
    )
    assert back(1, ref).json()["id"] == r["id"]
    assert back(2, ref).status_code == 409
    assert stock() == 7 and saldo() == Decimal("106.50")
    assert back(4).status_code == 409  # quedan 3

    # Con abono previo, lo que no cubre la deuda queda como reembolso al cliente.
    debt = api.get("/deudas", headers=h).json()[0]
    pay = {"referencia": str(uuid4()), "monto": "100.00"}
    assert api.post(f"/deudas/{debt['id']}/abonos", headers=h, json=pay).status_code == 201
    voided = api.post(void, headers=h, json={"referencia": str(uuid4()), "motivo": "Cliente desistió"})
    assert voided.status_code == 201, voided.text
    v = voided.json()
    assert v["tipo"] == "anulacion" and [x["cantidad"] for x in v["detalles"]] == [3]
    assert (money(v["total"]), money(v["impuesto"]), money(v["reembolso"])) == (
        Decimal("106.50"),
        Decimal("16.24"),  # 21.66 - 5.42: el ITBIS devuelto suma exactamente el original
        Decimal("100.00"),
    )
    assert stock() == 10 and saldo() == 0
    assert money(api.get("/deudas", headers=h).json()[0]["saldo_pendiente"]) == 0

    # No se anula dos veces ni se devuelve después; la venta original se conserva.
    assert api.post(void, headers=h, json={"referencia": str(uuid4()), "motivo": "Otra vez"}).status_code == 409
    assert back(1).status_code == 409
    kept = api.get(f"/ventas/{sold['id']}", headers=h).json()
    assert kept["anulada"] is True and money(kept["total"]) == Decimal("142.00")
    assert kept["detalles"][0]["cantidad"] == 4 and len(kept["devoluciones"]) == 2
    moves = [m for m in api.get("/movimientos", headers=h).json() if m["cantidad"] > 0 and "venta" in m["motivo"]]
    assert sorted(m["cantidad"] for m in moves) == [1, 3]

    # Reportes, resumen fiscal y CSV quedan netos.
    span = {"desde": (date.today() - timedelta(days=1)).isoformat(), "hasta": (date.today() + timedelta(days=1)).isoformat()}
    report = api.get("/reportes", headers=h, params=span).json()
    assert report["ventas"] == 0 and money(report["total"]) == 0 and money(report["itbis"]) == 0
    assert money(report["devoluciones"]) == Decimal("142.00") and report["productos"] == []
    summary = api.get("/fiscal/resumen", headers=h).json()
    assert summary["ventas_30_dias"] == 0 and money(summary["mes"]["itbis"]) == 0
    rows = api.get("/ventas/exportar", headers=h, params=span).text.lstrip("\ufeff").splitlines()
    assert rows[0].endswith(",tipo,motivo") and len(rows) == 4
    assert rows[2].split(",")[8] == "-1" and rows[3].endswith("anulacion,Cliente desistió")


def test_cash_return_refunds_and_void_after_full_return(api):
    h = account(api)
    p, _ = setup(api, h)
    sold = api.post("/ventas", headers=h, json=sale(p, quantity=2)).json()
    url = f"/ventas/{sold['id']}/devoluciones"
    body = {"motivo": "Vencido", "detalles": [{"id_producto": p, "cantidad": 2}]}
    r = api.post(url, headers=h, json={**body, "referencia": str(uuid4())}).json()
    assert money(r["reembolso"]) == Decimal("71.00") == money(r["total"])
    assert api.post(url, headers=h, json={**body, "referencia": str(uuid4())}).status_code == 409
    voided = api.post(f"/ventas/{sold['id']}/anular", headers=h, json={"referencia": str(uuid4()), "motivo": "Cierre"})
    assert voided.status_code == 201 and money(voided.json()["total"]) == 0
    assert api.get("/productos", headers=h).json()[0]["stock"] == 10


def test_exchange_is_one_transaction_with_difference(api):
    h = account(api)
    p, c = setup(api, h)  # Arroz 35.50, 10 unidades
    cat = api.get("/categorias", headers=h).json()[0]["id"]
    oil = {"nombre": "Aceite", "id_categoria": cat, "precio_compra": "60", "precio_venta": "100.00"}
    q = api.post("/productos", headers=h, json=oil).json()["id"]
    api.post(f"/productos/{q}/stock", headers=h, json={"cantidad": 5, "motivo": "Compra inicial"})

    def stock():
        return {x["id"]: x["stock"] for x in api.get("/productos", headers=h).json()}

    def swap(sale_id, back, take, method="efectivo", ref=None):
        return api.post(
            f"/ventas/{sale_id}/cambio",
            headers=h,
            json={
                "referencia": ref or str(uuid4()),
                "motivo": "Se equivocó de producto",
                "devolver": [{"id_producto": back[0], "cantidad": back[1]}],
                "llevar": [{"id_producto": take[0], "cantidad": take[1]}],
                "metodo_pago": method,
            },
        )

    sold = api.post("/ventas", headers=h, json=sale(p, quantity=2)).json()

    # Por algo más caro: el cliente paga la diferencia; reintentar no duplica.
    ref = str(uuid4())
    r = swap(sold["id"], (p, 1), (q, 1), ref=ref)
    assert r.status_code == 201, r.text
    body = r.json()
    assert (money(body["cobrar"]), money(body["devolver"])) == (Decimal("64.50"), 0)
    assert body["devolucion"]["tipo"] == "cambio"
    assert body["devolucion"]["id_venta_nueva"] == body["venta"]["id"]
    assert swap(sold["id"], (p, 1), (q, 1), ref=ref).json()["venta"]["id"] == body["venta"]["id"]
    assert stock() == {p: 9, q: 4}

    # Por algo más barato: se le devuelve la diferencia.
    cheaper = swap(body["venta"]["id"], (q, 1), (p, 1)).json()
    assert (money(cheaper["cobrar"]), money(cheaper["devolver"])) == (0, Decimal("64.50"))
    assert stock() == {p: 8, q: 5}

    # Sin stock o sin permiso no se guarda nada.
    assert swap(sold["id"], (p, 1), (q, 50)).status_code == 409
    assert stock() == {p: 8, q: 5}
    assert len(api.get(f"/ventas/{sold['id']}", headers=h).json()["devoluciones"]) == 1
    data = {"nombre": "Caja", "email": "caja@example.com", "password": "correct-horse-123"}
    api.post("/auth/usuarios", headers=h, json=data)
    token = api.post("/auth/login", data={"username": data["email"], "password": data["password"]}).json()
    cashier = {"Authorization": "Bearer " + token["access_token"]}
    assert (
        api.post(
            f"/ventas/{sold['id']}/cambio",
            headers=cashier,
            json={
                "referencia": str(uuid4()),
                "motivo": "Cambio",
                "devolver": [{"id_producto": p, "cantidad": 1}],
                "llevar": [{"id_producto": q, "cantidad": 1}],
                "metodo_pago": "efectivo",
            },
        ).status_code
        == 403
    )

    # Fiao: la diferencia va a la cuenta y respeta el límite (200).
    fiado = api.post("/ventas", headers=h, json=sale(p, c, 4)).json()  # 142.00

    def saldo():
        return money(api.get("/clientes", headers=h).json()[0]["saldo"])

    assert swap(fiado["id"], (p, 1), (q, 1), "fiao").status_code == 409  # 142 - 35.50 + 100 > 200
    assert saldo() == Decimal("142.00")
    ok = swap(fiado["id"], (p, 2), (q, 1), "fiao").json()
    assert (money(ok["cobrar"]), money(ok["devolver"])) == (0, 0)
    assert saldo() == Decimal("171.00")
    before = stock()
    assert swap(sold["id"], (p, 1), (q, 1), "fiao").status_code == 422  # venta sin cliente
    assert stock() == before


def test_defect_replacement_and_damaged_returns_keep_inventory_honest(api):
    from datetime import date, timedelta

    h = account(api)
    p, _ = setup(api, h)  # Arroz 35.50, 10 unidades
    sold = api.post("/ventas", headers=h, json=sale(p, quantity=2)).json()  # quedan 8
    url = f"/ventas/{sold['id']}"

    def stock():
        return api.get("/productos", headers=h).json()[0]["stock"]

    def body(qty, **extra):
        return {"referencia": str(uuid4()), "motivo": "Saco roto", "detalles": [{"id_producto": p, "cantidad": qty}], **extra}

    # Reemplazo: sale una unidad buena como merma; la venta y el dinero no cambian; reintentar no duplica.
    data = body(1)
    r = api.post(url + "/reemplazo", headers=h, json=data)
    assert r.status_code == 201, r.text
    assert r.json()["tipo"] == "reemplazo" and r.json()["danado"] is True
    assert money(r.json()["total"]) == 0 and money(r.json()["reembolso"]) == 0
    assert api.post(url + "/reemplazo", headers=h, json=data).json()["id"] == r.json()["id"]
    assert stock() == 7
    kept = api.get(url, headers=h).json()
    assert money(kept["total"]) == Decimal("71.00") and kept["anulada"] is False
    merma = [m for m in api.get("/movimientos", headers=h).json() if "Reemplazo" in m["motivo"]]
    assert [m["cantidad"] for m in merma] == [-1]
    assert api.post(url + "/reemplazo", headers=h, json=body(3)).status_code == 409  # más de lo vendido

    # El cliente aún tiene sus 2 unidades: puede devolverlas; si están dañadas no vuelven al inventario.
    back = api.post(url + "/devoluciones", headers=h, json=body(2, danado=True)).json()
    assert money(back["reembolso"]) == Decimal("71.00") and back["danado"] is True
    assert stock() == 7

    # Reportes: el reemplazo no resta ventas ni dinero; la devolución sí.
    span = {
        "desde": (date.today() - timedelta(days=1)).isoformat(),
        "hasta": (date.today() + timedelta(days=1)).isoformat(),
    }
    report = api.get("/reportes", headers=h, params=span).json()
    assert money(report["total"]) == 0 and report["productos"] == []
    rows = api.get("/ventas/exportar", headers=h, params=span).text.lstrip("\ufeff").splitlines()
    assert len(rows) == 3 and "reemplazo" not in "".join(rows)

    # Sin stock para entregar el reemplazo, no se guarda nada.
    other = api.post("/ventas", headers=h, json=sale(p, quantity=7)).json()
    assert stock() == 0
    assert api.post(f"/ventas/{other['id']}/reemplazo", headers=h, json=body(1)).status_code == 409
    assert len(api.get(f"/ventas/{other['id']}", headers=h).json()["devoluciones"]) == 0
