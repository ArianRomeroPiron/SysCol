from decimal import Decimal
from uuid import uuid4

from tests.test_business import money, sale, setup

PASS = "correct-horse-123"


def owner(api, email="owner@example.com"):
    """Cuenta de dueño sin abrir la caja."""
    data = {"nombre": "Arian", "colmado": "La Esquina", "email": email, "password": PASS}
    assert api.post("/auth/register", json=data).status_code == 201
    return login(api, email)


def login(api, email):
    token = api.post("/auth/login", data={"username": email, "password": PASS}).json()["access_token"]
    return {"Authorization": "Bearer " + token}


def employee(api, h, email="cajero@example.com", rol="cajero"):
    data = {"nombre": "Yeison", "email": email, "password": PASS, "rol": rol}
    assert api.post("/auth/usuarios", headers=h, json=data).status_code == 201
    return login(api, email)


def open_cash(api, h, amount="1000"):
    r = api.post("/caja/abrir", headers=h, json={"monto_inicial": amount})
    assert r.status_code == 201, r.text
    return r.json()


def move(api, h, tipo, monto, motivo):
    return api.post(
        "/caja/movimientos",
        headers=h,
        json={"referencia": str(uuid4()), "tipo": tipo, "monto": monto, "motivo": motivo},
    )


def close(api, h, shift_id, counted, nota=None):
    return api.post(
        f"/caja/turnos/{shift_id}/cerrar", headers=h, json={"efectivo_contado": counted, "nota": nota}
    )


def restock(api, h, product, amount=50):
    api.post(f"/productos/{product}/stock", headers=h, json={"cantidad": amount, "motivo": "Compra"})


def test_nothing_moves_money_without_an_open_cash_drawer(api):
    h = owner(api)
    p, c = setup(api, h)
    assert (
        api.post("/ventas", headers=h, json=sale(p)).json()["detail"]
        == "Abre la caja antes de cobrar o devolver dinero"
    )
    assert move(api, h, "salida", "50", "Pago del hielo").status_code == 409
    shift = open_cash(api, h)
    sold = api.post("/ventas", headers=h, json=sale(p, c)).json()
    debt = api.get("/deudas", headers=h).json()[0]
    assert close(api, h, shift["id"], "1000").status_code == 200
    pay = {"referencia": str(uuid4()), "monto": "10.00"}
    assert api.post(f"/deudas/{debt['id']}/abonos", headers=h, json=pay).status_code == 409
    back = {
        "referencia": str(uuid4()),
        "motivo": "Venía roto",
        "detalles": [{"id_producto": p, "cantidad": 1}],
    }
    assert api.post(f"/ventas/{sold['id']}/devoluciones", headers=h, json=back).status_code == 409
    # Reemplazar una unidad dañada no mueve dinero: se permite con la caja cerrada.
    assert api.post(f"/ventas/{sold['id']}/reemplazo", headers=h, json=back).status_code == 201


def test_full_shift_expected_cash_blind_close_and_frozen_report(api):
    h = owner(api)
    p, c = setup(api, h)  # Arroz RD$35.50, Ana con límite RD$200
    restock(api, h, p)
    cashier = employee(api, h)
    shift = open_cash(api, cashier, "1000")
    assert api.post("/caja/abrir", headers=h, json={"monto_inicial": 5}).json()["detail"] == (
        "La caja ya está abierta por Yeison"
    )
    cash = api.post("/ventas", headers=cashier, json=sale(p, quantity=2)).json()  # 71.00 efectivo
    card = sale(p, quantity=1) | {"metodo_pago": "tarjeta"}
    assert api.post("/ventas", headers=cashier, json=card).status_code == 201  # 35.50 tarjeta
    assert (
        api.post("/ventas", headers=h, json=sale(p, c, quantity=2)).status_code == 201
    )  # 71.00 fiao, la vende el dueño
    debt = api.get("/deudas", headers=h).json()[0]
    for monto, metodo in (("20.00", "efectivo"), ("10.00", "transferencia")):
        pay = {"referencia": str(uuid4()), "monto": monto, "metodo_pago": metodo}
        assert api.post(f"/deudas/{debt['id']}/abonos", headers=cashier, json=pay).status_code == 201
    back = {
        "referencia": str(uuid4()),
        "motivo": "No lo quería",
        "detalles": [{"id_producto": p, "cantidad": 1}],
    }
    assert (
        api.post(f"/ventas/{cash['id']}/devoluciones", headers=h, json=back).status_code == 201
    )  # sale 35.50
    assert move(api, cashier, "entrada", "200", "Cambio traído del banco").status_code == 201
    assert move(api, cashier, "salida", "150", "Pago del hielo").status_code == 201
    assert move(api, cashier, "salida", "0", "Nada").status_code == 422
    assert move(api, cashier, "salida", "10", "").status_code == 422

    blind = api.get("/caja/actual", headers=cashier).json()
    assert "efectivo_esperado" not in blind and "ventas" not in blind and len(blind["movimientos"]) == 2
    live = api.get("/caja/actual", headers=h).json()
    expected = (
        Decimal("1000") + Decimal("71") + Decimal("20") + Decimal("200") - Decimal("150") - Decimal("35.50")
    )
    assert money(live["efectivo_esperado"]) == expected == Decimal("1105.50")

    r = close(api, cashier, shift["id"], "1100", "Faltaron 5.50, revisar el cambio")
    assert r.status_code == 200, r.text
    report = r.json()
    assert money(report["diferencia"]) == Decimal("-5.50")
    assert {k: money(v) for k, v in report["ventas"].items()} == {
        "efectivo": Decimal("71.00"),
        "tarjeta": Decimal("35.50"),
        "transferencia": Decimal("0.00"),
        "fiao": Decimal("71.00"),
    }
    assert money(report["abonos"]["efectivo"]) == 20 and money(report["abonos"]["transferencia"]) == 10
    assert money(report["devoluciones"]) == Decimal("35.50")
    assert money(report["entradas"]) == 200 and money(report["salidas"]) == 150
    people = {x["nombre"]: x["ventas"] for x in report["por_persona"]}
    assert people == {"Yeison": 2, "Arian": 1}  # lo que vendió el dueño cuenta en el turno abierto
    assert report["nota"] == "Faltaron 5.50, revisar el cambio" and report["cerrado_por"] == "Yeison"

    # Cerrado: no se reabre ni recibe nada, y su reporte no cambia aunque se siga vendiendo.
    assert close(api, h, shift["id"], "1105.50").status_code == 409
    assert move(api, cashier, "entrada", "5", "Apareció en el piso").status_code == 409
    assert api.get("/caja/actual", headers=h).json() is None
    open_cash(api, h, "500")
    api.post("/ventas", headers=h, json=sale(p, quantity=1))
    again = api.get(f"/caja/turnos/{shift['id']}", headers=cashier).json()
    assert money(again["efectivo_esperado"]) == Decimal("1105.50") and money(again["diferencia"]) == Decimal(
        "-5.50"
    )
    assert money(again["ventas"]["efectivo"]) == Decimal("71.00")


def test_who_can_close_and_see_shifts(api):
    h = owner(api)
    cashier = employee(api, h)
    other = employee(api, h, "otro@example.com")
    shift = open_cash(api, cashier, "300")
    assert close(api, other, shift["id"], "300").status_code == 403
    assert close(api, h, shift["id"], "300").status_code == 200  # el dueño cierra la caja que quedó abierta
    mine = open_cash(api, other, "100")
    close(api, other, mine["id"], "90")
    assert [s["id"] for s in api.get("/caja/turnos", headers=cashier).json()] == [shift["id"]]
    assert len(api.get("/caja/turnos", headers=h).json()) == 2
    assert api.get(f"/caja/turnos/{mine['id']}", headers=cashier).status_code == 404
    assert money(api.get("/caja/turnos", headers=h).json()[0]["diferencia"]) == Decimal("-10.00")
    stranger = owner(api, "ajeno@example.com")
    open_cash(api, stranger, "50")  # cada colmado tiene su propia caja
    assert api.get(f"/caja/turnos/{shift['id']}", headers=stranger).status_code == 404


def test_delivery_change_and_card_exchange_keep_the_drawer_right(api):
    h = owner(api)
    p, _ = setup(api, h)
    restock(api, h, p)
    shift = open_cash(api, h, "1000")
    # Delivery: se le dan 500 de cambio, cobra 71 y devuelve el cambio.
    assert move(api, h, "salida", "500", "Cambio para el delivery de Juan").status_code == 201
    api.post("/ventas", headers=h, json=sale(p, quantity=2))
    assert move(api, h, "entrada", "500", "Regresó el delivery de Juan").status_code == 201
    # Cambio pagado con tarjeta: devuelve 1 (35.50) y se lleva 2 (71.00); la tarjeta cobra solo 35.50.
    first = api.post("/ventas", headers=h, json=sale(p, quantity=1) | {"metodo_pago": "tarjeta"}).json()
    swap = {
        "referencia": str(uuid4()),
        "motivo": "Quería dos",
        "devolver": [{"id_producto": p, "cantidad": 1}],
        "llevar": [{"id_producto": p, "cantidad": 2}],
        "metodo_pago": "tarjeta",
    }
    assert api.post(f"/ventas/{first['id']}/cambio", headers=h, json=swap).status_code == 201
    report = close(api, h, shift["id"], "1071").json()
    assert money(report["efectivo_esperado"]) == Decimal("1071.00")
    assert money(report["diferencia"]) == 0
    assert money(report["devoluciones"]) == 0
    assert money(report["ventas"]["tarjeta"]) == Decimal("71.00")  # 35.50 + 71.00 − 35.50 descontado
