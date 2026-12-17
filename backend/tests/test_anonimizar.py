import os
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import create_engine, text

from tests.test_business import account, sale, setup


def cashier(api, h):
    data = {"nombre": "Caja", "email": "caja@example.com", "password": "correct-horse-123", "rol": "cajero"}
    assert api.post("/auth/usuarios", headers=h, json=data).status_code == 201
    token = api.post("/auth/login", data={"username": data["email"], "password": data["password"]}).json()
    return {"Authorization": "Bearer " + token["access_token"]}


def test_anonymize_keeps_history_and_fiscal_copy(api):
    h = account(api)
    p, c = setup(api, h)  # Ana, límite 200, WhatsApp; Arroz 35.50
    api.put(
        f"/clientes/{c}",
        headers=h,
        json={
            "nombre": "Ana",
            "telefono": "+18095551234",
            "limite_credito": "200",
            "consentimiento_whatsapp": True,
            "rnc": "001-1234567-8",
            "razon_social": "Ana Pérez",
        },
    )
    sold = api.post("/ventas", headers=h, json=sale(p, c)).json()  # fiao 71.00
    assert sold["rnc_cliente"] == "00112345678"
    url = f"/clientes/{c}/anonimizar"

    # Con fiao pendiente no se puede; el cajero nunca puede; otro colmado no lo ve.
    assert api.post(url, headers=h).status_code == 409
    assert api.post(url, headers=cashier(api, h)).status_code == 403
    assert api.post(url, headers=account(api, "other@example.com")).status_code == 404

    debt = api.get("/deudas", headers=h).json()[0]
    pay = {"referencia": str(uuid4()), "monto": "71.00"}
    assert api.post(f"/deudas/{debt['id']}/abonos", headers=h, json=pay).status_code == 201

    today = datetime.now(timezone(timedelta(hours=-4))).date().isoformat()
    span = {"desde": today, "hasta": today}
    before = api.get("/reportes", headers=h, params=span).json()

    r = api.post(url, headers=h)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["nombre"] == f"Cliente anonimizado #{c}"
    assert body["telefono"] == ""
    assert body["rnc"] is None and body["razon_social"] is None
    assert body["consentimiento_whatsapp"] is False
    assert Decimal(body["limite_credito"]) == 0
    assert body["anonimizado"]
    assert api.post(url, headers=h).json() == body  # repetir no cambia nada

    # Ventas, deuda y abonos siguen; los reportes suman igual.
    assert api.get(f"/ventas/{sold['id']}", headers=h).json()["id_cliente"] == c
    debt = api.get("/deudas", headers=h).json()[0]
    assert debt["id_cliente"] == c and Decimal(debt["saldo_pendiente"]) == 0
    assert api.get("/reportes", headers=h, params=span).json() == before

    # El CSV conserva el RNC de la venta ya hecha, pero no el nombre ni el teléfono.
    csv = api.get(
        "/ventas/exportar", headers=h, params={"desde": "2026-01-01", "hasta": date.today().isoformat()}
    ).text
    assert "00112345678" in csv and "Ana Pérez" in csv
    assert f"Cliente anonimizado #{c}" in csv
    assert "Ana," not in csv and "8095551234" not in csv
    assert api.get("/clientes", headers=h, params={"q": "Ana"}).json() == []

    # Ya no se edita, no se le vende ni se le escribe.
    edit = {"nombre": "Ana", "telefono": "+18095551234"}
    assert api.put(f"/clientes/{c}", headers=h, json=edit).status_code == 409
    assert api.post("/ventas", headers=h, json=sale(p, c)).status_code == 409
    cash = sale(p)
    cash["id_cliente"] = c
    assert api.post("/ventas", headers=h, json=cash).status_code == 409
    assert api.get(f"/whatsapp/{c}", headers=h).status_code == 409


def test_exchange_of_anonymized_customer_sale_has_no_customer(api):
    h = account(api)
    p, c = setup(api, h)
    first = sale(p)
    first["id_cliente"] = c
    sold = api.post("/ventas", headers=h, json=first).json()
    assert api.post(f"/clientes/{c}/anonimizar", headers=h).status_code == 200
    r = api.post(
        f"/ventas/{sold['id']}/cambio",
        headers=h,
        json={
            "referencia": str(uuid4()),
            "motivo": "Otro tamaño",
            "devolver": [{"id_producto": p, "cantidad": 1}],
            "llevar": [{"id_producto": p, "cantidad": 1}],
            "metodo_pago": "efectivo",
        },
    )
    assert r.status_code == 201, r.text
    assert r.json()["venta"]["id_cliente"] is None


def test_migration_copies_fiscal_data_to_existing_sales(tmp_path):
    url = "sqlite:///" + str(tmp_path / "old.db")
    env = {**os.environ, "DATABASE_URL": url}
    command = [sys.executable, "-m", "alembic", "upgrade"]
    subprocess.run(command + ["f5b7c9d1e3a4"], env=env, check=True, capture_output=True)
    engine = create_engine(url)
    with engine.begin() as db:
        db.execute(text("INSERT INTO colmados (id, nombre) VALUES (1, 'La Esquina')"))
        db.execute(
            text(
                "INSERT INTO usuarios (id, nombre, email, hashed_password, rol, esta_activo, colmado_id) "
                "VALUES (1, 'Ana', 'a@example.com', 'x', 'dueno', 1, 1)"
            )
        )
        db.execute(
            text(
                "INSERT INTO clientes (id, colmado_id, nombre, telefono, limite_credito, saldo, "
                "consentimiento_whatsapp, rnc, razon_social) "
                "VALUES (1, 1, 'Ferretería', '+18095550000', 0, 0, 0, '101234567', 'Ferretería SRL')"
            )
        )
        db.execute(
            text(
                "INSERT INTO ventas (id, colmado_id, usuario_id, id_cliente, referencia, subtotal, impuesto, "
                "total, metodo_pago, anulada) VALUES "
                "(1, 1, 1, 1, 'a', 10, 0, 10, 'efectivo', 0), (2, 1, 1, NULL, 'b', 10, 0, 10, 'efectivo', 0)"
            )
        )
    subprocess.run(command + ["head"], env=env, check=True, capture_output=True)
    with engine.connect() as db:
        rows = db.execute(text("SELECT rnc_cliente, razon_social_cliente FROM ventas ORDER BY id")).all()
    assert rows == [("101234567", "Ferretería SRL"), (None, None)]
    # Bajar y volver a subir no pierde las ventas y deja un solo head sin diferencias.
    alembic = [sys.executable, "-m", "alembic"]
    subprocess.run(alembic + ["downgrade", "f5b7c9d1e3a4"], env=env, check=True, capture_output=True)
    with engine.connect() as db:
        assert db.execute(text("SELECT count(*) FROM ventas")).scalar() == 2
    subprocess.run(command + ["head"], env=env, check=True, capture_output=True)
    heads = subprocess.run(alembic + ["heads"], env=env, check=True, capture_output=True, text=True).stdout
    assert heads.split() == ["a9c1e3f5b7d2", "(head)"]
    subprocess.run(alembic + ["check"], env=env, check=True, capture_output=True)
    engine.dispose()
