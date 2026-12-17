from uuid import uuid4

from tests.test_business import money, setup
from tests.test_caja import employee, owner


def supplier(api, h, nombre="Distribuidora Duarte", **extra):
    r = api.post("/proveedores", headers=h, json={"nombre": nombre, **extra})
    assert r.status_code == 201, r.text
    return r.json()


def buy(api, h, supplier_id, items, ref=None, **extra):
    data = {"referencia": ref or str(uuid4()), "id_proveedor": supplier_id, "detalles": items, **extra}
    return api.post("/compras", headers=h, json=data)


def product(api, h, id):
    return next(p for p in api.get("/productos", headers=h).json() if p["id"] == id)


def test_purchase_adds_stock_keeps_last_cost_and_never_touches_the_sale_price(api):
    h = owner(api)
    p, _ = setup(api, h)  # Arroz: costo 20.10, precio 35.50, 10 unidades
    s = supplier(api, h, telefono="809-555-1234", rnc="101-00000-1")
    assert s["rnc"] == "101000001" and s["activo"] is True
    r = buy(api, h, s["id"], [{"id_producto": p, "cantidad": 24, "costo_unitario": "22.75"}], factura="B0100000012")
    assert r.status_code == 201, r.text
    compra = r.json()
    assert money(compra["total"]) == money("546.00")
    assert compra["proveedor"] == "Distribuidora Duarte" and compra["factura"] == "B0100000012"
    assert compra["detalles"][0]["nombre"] == "Arroz" and compra["detalles"][0]["cantidad"] == 24
    arroz = product(api, h, p)
    assert arroz["stock"] == 34
    assert money(arroz["precio_compra"]) == money("22.75")  # costo de la última compra
    assert money(arroz["precio_venta"]) == money("35.50")  # el precio de venta no cambia
    # Una compra más cara que el precio de venta se registra igual; el precio sigue sin cambiar.
    assert buy(api, h, s["id"], [{"id_producto": p, "cantidad": 1, "costo_unitario": "40"}]).status_code == 201
    arroz = product(api, h, p)
    assert money(arroz["precio_compra"]) == money("40.00") and money(arroz["precio_venta"]) == money("35.50")
    # Queda en el historial de existencias y de compras.
    motivos = [m["motivo"] for m in api.get("/movimientos", headers=h).json()]
    assert f"Compra #{compra['id']} · Distribuidora Duarte" in motivos
    history = api.get("/compras", headers=h).json()
    assert [c["id"] for c in history][-1] == compra["id"] and len(history) == 2
    assert api.get(f"/compras/{compra['id']}", headers=h).json()["usuario"] == "Arian"
    other = supplier(api, h, "Embotelladora")
    assert api.get(f"/compras?id_proveedor={other['id']}", headers=h).json() == []


def test_retry_does_not_duplicate_and_bad_purchases_change_nothing(api):
    h = owner(api)
    p, _ = setup(api, h)
    s = supplier(api, h)
    ref = str(uuid4())
    item = [{"id_producto": p, "cantidad": 5, "costo_unitario": "21"}]
    first = buy(api, h, s["id"], item, ref).json()
    assert buy(api, h, s["id"], item, ref).json()["id"] == first["id"]
    assert product(api, h, p)["stock"] == 15
    other = supplier(api, h, "Otro")
    assert buy(api, h, other["id"], item, ref).status_code == 409
    twice = [item[0], item[0]]
    assert buy(api, h, s["id"], twice).status_code == 422
    assert buy(api, h, s["id"], [{"id_producto": p, "cantidad": 0, "costo_unitario": "1"}]).status_code == 422
    assert buy(api, h, s["id"], [{"id_producto": p, "cantidad": 1, "costo_unitario": "-1"}]).status_code == 422
    # Proveedor desactivado: conserva su historial, pero no recibe compras nuevas.
    off = api.put(f"/proveedores/{s['id']}", headers=h, json={"nombre": s["nombre"], "activo": False})
    assert off.status_code == 200 and off.json()["activo"] is False
    assert buy(api, h, s["id"], item).status_code == 409
    assert len(api.get(f"/compras?id_proveedor={s['id']}", headers=h).json()) == 1
    assert product(api, h, p)["stock"] == 15


def test_only_managers_buy_and_each_store_sees_only_its_own(api):
    h = owner(api)
    p, _ = setup(api, h)
    s = supplier(api, h)
    compra = buy(api, h, s["id"], [{"id_producto": p, "cantidad": 2, "costo_unitario": "20"}]).json()
    cajero = employee(api, h)
    assert api.get("/proveedores", headers=cajero).status_code == 403
    assert api.get("/compras", headers=cajero).status_code == 403
    assert buy(api, cajero, s["id"], [{"id_producto": p, "cantidad": 1, "costo_unitario": "1"}]).status_code == 403
    admin = employee(api, h, "admin@example.com", "admin")
    assert buy(api, admin, s["id"], [{"id_producto": p, "cantidad": 1, "costo_unitario": "20"}]).status_code == 201
    otro = owner(api, "otro@example.com")
    assert api.get("/proveedores", headers=otro).json() == []
    assert api.get("/compras", headers=otro).json() == []
    assert api.get(f"/compras/{compra['id']}", headers=otro).status_code == 404
    assert api.put(f"/proveedores/{s['id']}", headers=otro, json={"nombre": "x"}).status_code == 404
    # No puede comprar con el proveedor ni el producto de otro colmado.
    mine = supplier(api, otro, "Mío")
    assert buy(api, otro, s["id"], [{"id_producto": p, "cantidad": 1, "costo_unitario": "1"}]).status_code == 404
    assert buy(api, otro, mine["id"], [{"id_producto": p, "cantidad": 1, "costo_unitario": "1"}]).status_code == 404
    assert product(api, h, p)["stock"] == 13
