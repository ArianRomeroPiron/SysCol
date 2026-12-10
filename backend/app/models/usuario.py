from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, func

from app.core.database import Base


class Usuario(Base):
    __tablename__ = "usuarios"

    id = Column(Integer, primary_key=True, index=True)
    colmado_id = Column(Integer, ForeignKey("colmados.id"), nullable=False, index=True)
    nombre = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    rol = Column(String, default="cajero")  # Puede ser: "admin", "cajero", "dueno"
    esta_activo = Column(Boolean, default=True)
    # Sube al cambiar la contraseña: los tokens con una versión anterior dejan de valer.
    token_version = Column(Integer, nullable=False, server_default="0", default=0)


class CodigoAcceso(Base):
    """Código de un solo uso para poner una contraseña nueva. Solo se guarda su HMAC."""

    __tablename__ = "codigos_acceso"

    id = Column(Integer, primary_key=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False, index=True)
    codigo_hash = Column(String(64), nullable=False)
    creado = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    expira = Column(DateTime(timezone=True), nullable=False)
    usado = Column(DateTime(timezone=True), nullable=True)
    intentos = Column(Integer, nullable=False, server_default="0", default=0)
