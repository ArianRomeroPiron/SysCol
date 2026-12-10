"""Recuperación de acceso desde el equipo donde corre SysCol (sin correo ni costo).

Uso: docker compose exec backend python -m app.recuperar dueno@correo.com
Muestra un código de un solo uso; la persona lo escribe en «¿Olvidaste tu contraseña?».
"""

import sys
from datetime import timedelta, timezone

from app.core.database import SessionLocal
from app.models import Usuario
from app.routers.auth import issue_reset_code


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("Uso: python -m app.recuperar correo@ejemplo.com")
        return 2
    with SessionLocal() as db:
        user = db.query(Usuario).filter_by(email=argv[0].strip().lower()).first()
        if not user:
            print("No hay ninguna cuenta con ese correo.")
            return 1
        if not user.esta_activo:
            print("Esa cuenta está desactivada; actívala desde Mi equipo.")
            return 1
        result = issue_reset_code(user, db)
        nombre = user.nombre
    hora = result["expira"].astimezone(timezone(timedelta(hours=-4))).strftime("%I:%M %p")  # hora dominicana
    print(f"Código para {nombre}: {result['codigo']}")
    print(f"Vence a las {hora} (30 minutos) y sirve una sola vez.")
    print("En la pantalla de entrada pulsa «¿Olvidaste tu contraseña?» y escríbelo.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
