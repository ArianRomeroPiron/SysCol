from datetime import UTC, datetime, timedelta

from app import recuperar
from app.models import CodigoAcceso
from tests.test_business import account

PASS = "correct-horse-123"
NEW = "nueva-clave-segura-456"


def employee(api, owner, email="cajero@example.com"):
    data = {"nombre": "Cajero", "email": email, "password": PASS}
    emp = api.post("/auth/usuarios", headers=owner, json=data).json()
    token = api.post("/auth/login", data={"username": email, "password": PASS}).json()["access_token"]
    return emp, {"Authorization": "Bearer " + token}


def reset(api, email, code, password=NEW):
    return api.post("/auth/restablecer", json={"email": email, "codigo": code, "password": password})


def login(api, email, password):
    return api.post("/auth/login", data={"username": email, "password": password})


def test_owner_resets_employee_once_and_old_sessions_close(api):
    owner = account(api)
    emp, session = employee(api, owner)
    assert api.get("/auth/me", headers=session).status_code == 200
    r = api.post(f"/auth/usuarios/{emp['id']}/codigo", headers=owner)
    assert r.status_code == 200, r.text
    code = r.json()["codigo"]
    assert len(code.replace("-", "")) == 10 and r.json()["expira"]
    # El código no depende de mayúsculas, guiones ni espacios al dictarlo.
    assert reset(api, "CAJERO@example.com", " " + code.lower().replace("-", " ") + " ").status_code == 200
    assert api.get("/auth/me", headers=session).status_code == 401
    assert login(api, "cajero@example.com", PASS).status_code == 401
    assert login(api, "cajero@example.com", NEW).status_code == 200
    assert reset(api, "cajero@example.com", code, "otra-clave-distinta-789").status_code == 400
    assert api.get("/auth/me", headers=owner).status_code == 200  # el dueño sigue dentro


def test_same_answer_whether_email_exists_or_not(api):
    owner = account(api)
    emp, _ = employee(api, owner)
    api.post(f"/auth/usuarios/{emp['id']}/codigo", headers=owner)
    answers = [
        reset(api, "nadie@example.com", "ABCD-EFGH-JK"),
        reset(api, "cajero@example.com", "ABCD-EFGH-JK"),
        reset(api, "owner@example.com", "ABCD-EFGH-JK"),  # existe pero no tiene código
    ]
    assert {(a.status_code, a.text) for a in answers} == {(400, '{"detail":"Código inválido o vencido"}')}


def test_code_expires_burns_after_five_failures_and_new_code_replaces_old(api):
    owner = account(api)
    emp, _ = employee(api, owner)
    first = api.post(f"/auth/usuarios/{emp['id']}/codigo", headers=owner).json()["codigo"]
    second = api.post(f"/auth/usuarios/{emp['id']}/codigo", headers=owner).json()["codigo"]
    assert reset(api, "cajero@example.com", first).status_code == 400
    for _ in range(4):
        assert reset(api, "cajero@example.com", "ZZZZ-ZZZZ-ZZ").status_code == 400
    assert reset(api, "cajero@example.com", second).status_code == 400  # 5 fallos: anulado
    third = api.post(f"/auth/usuarios/{emp['id']}/codigo", headers=owner).json()["codigo"]
    with api.db_factory() as db:
        db.query(CodigoAcceso).filter(CodigoAcceso.usado.is_(None)).update(
            {CodigoAcceso.expira: datetime.now(UTC) - timedelta(seconds=1)}
        )
        db.commit()
    assert reset(api, "cajero@example.com", third).status_code == 400
    assert login(api, "cajero@example.com", PASS).status_code == 200


def test_only_the_owner_of_that_colmado_can_issue_codes(api):
    owner = account(api)
    emp, cashier = employee(api, owner)
    other = account(api, "otro@example.com")
    owner_id = api.get("/auth/me", headers=owner).json()["id"]
    assert api.post(f"/auth/usuarios/{emp['id']}/codigo", headers=cashier).status_code == 403
    assert api.post(f"/auth/usuarios/{emp['id']}/codigo", headers=other).status_code == 404
    assert api.post(f"/auth/usuarios/{owner_id}/codigo", headers=owner).status_code == 409
    api.patch(f"/auth/usuarios/{emp['id']}/estado?activo=false", headers=owner)
    assert api.post(f"/auth/usuarios/{emp['id']}/codigo", headers=owner).status_code == 409


def test_owner_recovers_access_with_server_command(api, monkeypatch, capsys):
    owner = account(api)
    monkeypatch.setattr(recuperar, "SessionLocal", api.db_factory)
    assert recuperar.main(["nadie@example.com"]) == 1
    assert recuperar.main(["OWNER@example.com"]) == 0
    out = capsys.readouterr().out
    code = next(line.split(": ")[1] for line in out.splitlines() if line.startswith("Código para"))
    assert reset(api, "owner@example.com", code).status_code == 200
    assert api.get("/auth/me", headers=owner).status_code == 401
    assert login(api, "owner@example.com", NEW).status_code == 200
