import hmac
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import (
    CODE_ATTEMPTS,
    CODE_MINUTES,
    create_access_token,
    hash_password,
    hash_reset_code,
    new_reset_code,
    verify_password,
)
from app.dependencies import get_current_user
from app.models import CodigoAcceso, Colmado, Usuario
from app.schemas.negocio import Employee, Register, ResetPassword
from app.schemas.usuario import CodigoOut, Token, UsuarioOut

router = APIRouter(prefix="/auth", tags=["Autenticación"])


@router.post("/register", response_model=UsuarioOut, status_code=201)
def register(data: Register, db: Session = Depends(get_db)):
    email = str(data.email).lower()
    if db.query(Usuario).filter_by(email=email).first():
        raise HTTPException(409, "Correo ya registrado")
    store = Colmado(nombre=data.colmado)
    db.add(store)
    db.flush()
    user = Usuario(
        nombre=data.nombre,
        email=email,
        colmado_id=store.id,
        hashed_password=hash_password(data.password),
        rol="dueno",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=Token)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(Usuario).filter_by(email=form.username.lower()).first()
    if not user or not verify_password(form.password, user.hashed_password) or not user.esta_activo:
        raise HTTPException(401, "Credenciales inválidas", headers={"WWW-Authenticate": "Bearer"})
    return {
        "access_token": create_access_token({"sub": user.email, "ver": user.token_version}),
        "token_type": "bearer",
    }


@router.get("/me", response_model=UsuarioOut)
def me(user: Usuario = Depends(get_current_user)):
    return user


@router.get("/usuarios", response_model=list[UsuarioOut])
def employees(user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.rol != "dueno":
        raise HTTPException(403, "Solo el dueño administra empleados")
    return db.query(Usuario).filter_by(colmado_id=user.colmado_id).order_by(Usuario.id).all()


@router.post("/usuarios", response_model=UsuarioOut, status_code=201)
def employee(data: Employee, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.rol != "dueno":
        raise HTTPException(403, "Solo el dueño administra empleados")
    if db.query(Usuario).filter_by(email=str(data.email).lower()).first():
        raise HTTPException(409, "Correo ya registrado")
    obj = Usuario(
        nombre=data.nombre,
        email=str(data.email).lower(),
        hashed_password=hash_password(data.password),
        rol=data.rol,
        colmado_id=user.colmado_id,
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.patch("/usuarios/{id}/estado", response_model=UsuarioOut)
def employee_status(
    id: int, activo: bool, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)
):
    if user.rol != "dueno":
        raise HTTPException(403, "Solo el dueño administra empleados")
    obj = db.query(Usuario).filter_by(id=id, colmado_id=user.colmado_id).first()
    if not obj:
        raise HTTPException(404, "Usuario no encontrado")
    if obj.rol == "dueno":
        raise HTTPException(409, "No puedes desactivar al dueño")
    obj.esta_activo = activo
    db.commit()
    db.refresh(obj)
    return obj


def _utc(value: datetime) -> datetime:
    # SQLite devuelve fechas sin zona; siempre se guardan en UTC.
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _close_codes(user_id: int, db: Session, now: datetime) -> None:
    db.query(CodigoAcceso).filter(CodigoAcceso.usuario_id == user_id, CodigoAcceso.usado.is_(None)).update(
        {CodigoAcceso.usado: now}, synchronize_session=False
    )


def issue_reset_code(user: Usuario, db: Session) -> dict:
    """Anula los códigos pendientes de la persona y crea uno nuevo. Hace commit."""
    now = datetime.now(UTC)
    _close_codes(user.id, db, now)
    code = new_reset_code()
    expira = now + timedelta(minutes=CODE_MINUTES)
    db.add(CodigoAcceso(usuario_id=user.id, codigo_hash=hash_reset_code(code), creado=now, expira=expira))
    db.commit()
    return {"codigo": code, "expira": expira}


@router.post("/usuarios/{id}/codigo", response_model=CodigoOut)
def employee_reset_code(id: int, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.rol != "dueno":
        raise HTTPException(403, "Solo el dueño administra empleados")
    obj = db.query(Usuario).filter_by(id=id, colmado_id=user.colmado_id).first()
    if not obj:
        raise HTTPException(404, "Usuario no encontrado")
    if obj.rol == "dueno":
        raise HTTPException(409, "El dueño recupera su acceso desde el equipo donde corre SysCol")
    if not obj.esta_activo:
        raise HTTPException(409, "Activa la cuenta antes de restablecer la contraseña")
    return issue_reset_code(obj, db)


@router.post("/restablecer")
def reset_password(data: ResetPassword, db: Session = Depends(get_db)):
    """Misma respuesta si el correo no existe, el código es incorrecto, venció o ya se usó."""
    invalid = HTTPException(400, "Código inválido o vencido")
    now = datetime.now(UTC)
    given = hash_reset_code(data.codigo)
    user = db.query(Usuario).filter_by(email=str(data.email).lower()).first()
    code = None
    if user and user.esta_activo:
        code = (
            db.query(CodigoAcceso)
            .filter(CodigoAcceso.usuario_id == user.id, CodigoAcceso.usado.is_(None))
            .order_by(CodigoAcceso.id.desc())
            .with_for_update()
            .first()
        )
    if not code or _utc(code.expira) <= now or code.intentos >= CODE_ATTEMPTS:
        raise invalid
    if not hmac.compare_digest(code.codigo_hash, given):
        code.intentos += 1
        if code.intentos >= CODE_ATTEMPTS:
            code.usado = now
        db.commit()
        raise invalid
    user.hashed_password = hash_password(data.password)
    user.token_version += 1
    _close_codes(user.id, db, now)
    db.commit()
    return {"detail": "Contraseña actualizada. Entra con la nueva."}
