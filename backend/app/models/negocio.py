from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    false,
    func,
    true,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


class Colmado(Base):
    __tablename__ = "colmados"
    id = Column(Integer, primary_key=True)
    nombre = Column(String(120), nullable=False)
    # Datos fiscales para la facturación electrónica (e-CF).
    rnc = Column(String(11), nullable=True)
    razon_social = Column(String(160), nullable=True)
    direccion = Column(String(200), nullable=True)
    pasos_fe = Column(String(400), nullable=False, server_default="", default="")


class Categoria(Base):
    __tablename__ = "categorias"
    __table_args__ = (UniqueConstraint("colmado_id", "nombre"),)
    id = Column(Integer, primary_key=True)
    colmado_id = Column(Integer, ForeignKey("colmados.id"), nullable=False, index=True)
    nombre = Column(String(120), nullable=False)


class Producto(Base):
    __tablename__ = "productos"
    __table_args__ = (
        UniqueConstraint("colmado_id", "codigo_barras"),
        CheckConstraint("stock >= 0 AND precio_venta >= 0 AND precio_compra >= 0"),
    )
    id = Column(Integer, primary_key=True)
    colmado_id = Column(Integer, ForeignKey("colmados.id"), nullable=False, index=True)
    id_categoria = Column(Integer, ForeignKey("categorias.id"), nullable=False)
    nombre = Column(String(160), nullable=False)
    codigo_barras = Column(String(80), nullable=True)
    precio_compra = Column(Numeric(14, 2), nullable=False)
    precio_venta = Column(Numeric(14, 2), nullable=False)
    stock = Column(Integer, nullable=False, default=0)
    stock_minimo = Column(Integer, nullable=False, default=5)
    activo = Column(Boolean, nullable=False, default=True)
    # ITBIS incluido en el precio final: 18, 16 o 0 (exento).
    tasa_itbis = Column(Integer, nullable=False, server_default="18", default=18)


class Movimiento(Base):
    __tablename__ = "movimientos"
    id = Column(Integer, primary_key=True)
    colmado_id = Column(Integer, ForeignKey("colmados.id"), nullable=False, index=True)
    producto_id = Column(Integer, ForeignKey("productos.id"), nullable=False)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    cantidad = Column(Integer, nullable=False)
    motivo = Column(String(200), nullable=False)
    fecha = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Proveedor(Base):
    __tablename__ = "proveedores"
    id = Column(Integer, primary_key=True)
    colmado_id = Column(Integer, ForeignKey("colmados.id"), nullable=False, index=True)
    nombre = Column(String(160), nullable=False)
    telefono = Column(String(20), nullable=True)
    rnc = Column(String(11), nullable=True)
    activo = Column(Boolean, nullable=False, default=True, server_default=true())


class Compra(Base):
    __tablename__ = "compras"
    __table_args__ = (UniqueConstraint("colmado_id", "referencia"),)
    id = Column(Integer, primary_key=True)
    colmado_id = Column(Integer, ForeignKey("colmados.id"), nullable=False, index=True)
    id_proveedor = Column(Integer, ForeignKey("proveedores.id"), nullable=False, index=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    referencia = Column(String(80), nullable=False)
    factura = Column(String(60), nullable=True)
    nota = Column(String(300), nullable=True)
    fecha = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    total = Column(Numeric(14, 2), nullable=False)
    detalles = relationship("DetalleCompra", lazy="selectin", order_by="DetalleCompra.id")


class DetalleCompra(Base):
    __tablename__ = "detalle_compra"
    id = Column(Integer, primary_key=True)
    id_compra = Column(Integer, ForeignKey("compras.id"), nullable=False, index=True)
    id_producto = Column(Integer, ForeignKey("productos.id"), nullable=False)
    nombre = Column(String(160), nullable=False)
    cantidad = Column(Integer, nullable=False)
    costo_unitario = Column(Numeric(14, 2), nullable=False)
    subtotal = Column(Numeric(14, 2), nullable=False)


class Cliente(Base):
    __tablename__ = "clientes"
    id = Column(Integer, primary_key=True)
    colmado_id = Column(Integer, ForeignKey("colmados.id"), nullable=False, index=True)
    nombre = Column(String(160), nullable=False)
    telefono = Column(String(20), nullable=False)
    limite_credito = Column(Numeric(14, 2), nullable=False, default=0)
    saldo = Column(Numeric(14, 2), nullable=False, default=0)
    consentimiento_whatsapp = Column(Boolean, nullable=False, default=False)
    # RNC (9 dígitos) o cédula (11) para facturas con crédito fiscal.
    rnc = Column(String(11), nullable=True)
    razon_social = Column(String(160), nullable=True)
    # Cuándo se borraron sus datos personales a pedido del cliente; nulo si no.
    anonimizado = Column(DateTime(timezone=True), nullable=True)
    __table_args__ = (CheckConstraint("saldo >= 0 AND limite_credito >= 0"),)


class Venta(Base):
    __tablename__ = "ventas"
    __table_args__ = (UniqueConstraint("colmado_id", "referencia"),)
    id = Column(Integer, primary_key=True)
    colmado_id = Column(Integer, ForeignKey("colmados.id"), nullable=False, index=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    id_cliente = Column(Integer, ForeignKey("clientes.id"), nullable=True)
    referencia = Column(String(80), nullable=False)
    fecha = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), index=True)
    subtotal = Column(Numeric(14, 2), nullable=False)
    impuesto = Column(Numeric(14, 2), nullable=False, default=0)
    total = Column(Numeric(14, 2), nullable=False)
    metodo_pago = Column(String(20), nullable=False)
    anulada = Column(Boolean, nullable=False, server_default=false(), default=False)
    # Nulo en ventas anteriores a la caja por turnos.
    turno_id = Column(Integer, ForeignKey("turnos.id"), nullable=True, index=True)
    # Copia de los datos fiscales del cliente al vender: se conservan aunque se anonimice.
    rnc_cliente = Column(String(11), nullable=True)
    razon_social_cliente = Column(String(160), nullable=True)
    detalles = relationship("DetalleVenta", cascade="all, delete-orphan", lazy="selectin")
    devoluciones = relationship(
        "Devolucion", lazy="selectin", order_by="Devolucion.id", foreign_keys="Devolucion.id_venta"
    )


class DetalleVenta(Base):
    __tablename__ = "detalle_venta"
    id = Column(Integer, primary_key=True)
    id_venta = Column(Integer, ForeignKey("ventas.id"), nullable=False)
    id_producto = Column(Integer, ForeignKey("productos.id"), nullable=False)
    nombre = Column(String(160), nullable=False)
    cantidad = Column(Integer, nullable=False)
    precio_venta = Column(Numeric(14, 2), nullable=False)
    subtotal = Column(Numeric(14, 2), nullable=False)
    # Nulos en ventas anteriores al registro del ITBIS.
    tasa_itbis = Column(Integer, nullable=True)
    itbis = Column(Numeric(14, 2), nullable=True)


class Devolucion(Base):
    """Anulación o devolución parcial: la venta original no se modifica, se registra este movimiento."""

    __tablename__ = "devoluciones"
    __table_args__ = (UniqueConstraint("colmado_id", "referencia"),)
    id = Column(Integer, primary_key=True)
    colmado_id = Column(Integer, ForeignKey("colmados.id"), nullable=False, index=True)
    id_venta = Column(Integer, ForeignKey("ventas.id"), nullable=False, index=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    referencia = Column(String(80), nullable=False)
    tipo = Column(String(20), nullable=False)  # anulacion | devolucion | cambio | reemplazo
    motivo = Column(String(200), nullable=False)
    fecha = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), index=True)
    total = Column(Numeric(14, 2), nullable=False)
    impuesto = Column(Numeric(14, 2), nullable=False)
    # Parte del total que no se descontó de un fiao y hay que devolver al cliente.
    reembolso = Column(Numeric(14, 2), nullable=False)
    # En un cambio, la venta con lo que el cliente se llevó.
    id_venta_nueva = Column(Integer, ForeignKey("ventas.id"), nullable=True)
    # Lo devuelto estaba dañado y no volvió al inventario.
    danado = Column(Boolean, nullable=False, server_default=false(), default=False)
    turno_id = Column(Integer, ForeignKey("turnos.id"), nullable=True, index=True)
    detalles = relationship("DetalleDevolucion", cascade="all, delete-orphan", lazy="selectin")


class DetalleDevolucion(Base):
    __tablename__ = "detalle_devolucion"
    id = Column(Integer, primary_key=True)
    id_devolucion = Column(Integer, ForeignKey("devoluciones.id"), nullable=False, index=True)
    id_detalle = Column(Integer, ForeignKey("detalle_venta.id"), nullable=False)
    id_producto = Column(Integer, ForeignKey("productos.id"), nullable=False)
    nombre = Column(String(160), nullable=False)
    cantidad = Column(Integer, nullable=False)
    subtotal = Column(Numeric(14, 2), nullable=False)
    tasa_itbis = Column(Integer, nullable=True)
    itbis = Column(Numeric(14, 2), nullable=False)


class Deuda(Base):
    __tablename__ = "deudas"
    id = Column(Integer, primary_key=True)
    colmado_id = Column(Integer, ForeignKey("colmados.id"), nullable=False, index=True)
    id_cliente = Column(Integer, ForeignKey("clientes.id"), nullable=False)
    id_venta = Column(Integer, ForeignKey("ventas.id"), nullable=False, unique=True)
    monto_total = Column(Numeric(14, 2), nullable=False)
    saldo_pendiente = Column(Numeric(14, 2), nullable=False)
    fecha = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    __table_args__ = (CheckConstraint("saldo_pendiente >= 0 AND saldo_pendiente <= monto_total"),)


class Abono(Base):
    __tablename__ = "abonos"
    __table_args__ = (UniqueConstraint("colmado_id", "referencia"),)
    id = Column(Integer, primary_key=True)
    colmado_id = Column(Integer, ForeignKey("colmados.id"), nullable=False, index=True)
    id_deuda = Column(Integer, ForeignKey("deudas.id"), nullable=False)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    monto = Column(Numeric(14, 2), nullable=False)
    referencia = Column(String(80), nullable=False)
    fecha = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    metodo_pago = Column(String(20), nullable=False, server_default="efectivo", default="efectivo")
    turno_id = Column(Integer, ForeignKey("turnos.id"), nullable=True, index=True)


class Turno(Base):
    """Turno de la caja del colmado: solo uno abierto a la vez. Cerrado no se modifica."""

    __tablename__ = "turnos"
    id = Column(Integer, primary_key=True)
    colmado_id = Column(Integer, ForeignKey("colmados.id"), nullable=False, index=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)  # responsable
    abierto = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    monto_inicial = Column(Numeric(14, 2), nullable=False)
    cerrado = Column(DateTime(timezone=True), nullable=True)
    cerrado_por = Column(Integer, ForeignKey("usuarios.id"), nullable=True)
    efectivo_esperado = Column(Numeric(14, 2), nullable=True)
    efectivo_contado = Column(Numeric(14, 2), nullable=True)
    diferencia = Column(Numeric(14, 2), nullable=True)
    nota = Column(String(300), nullable=True)


class MovimientoCaja(Base):
    """Entrada o salida de efectivo que no es una venta (cambio, pago a un suplidor, delivery)."""

    __tablename__ = "movimientos_caja"
    __table_args__ = (UniqueConstraint("colmado_id", "referencia"),)
    id = Column(Integer, primary_key=True)
    colmado_id = Column(Integer, ForeignKey("colmados.id"), nullable=False, index=True)
    turno_id = Column(Integer, ForeignKey("turnos.id"), nullable=False, index=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    referencia = Column(String(80), nullable=False)
    tipo = Column(String(10), nullable=False)  # entrada | salida
    monto = Column(Numeric(14, 2), nullable=False)
    motivo = Column(String(200), nullable=False)
    fecha = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Aviso(Base):
    __tablename__ = "avisos"
    __table_args__ = (UniqueConstraint("cliente_id", "dia"),)
    id = Column(Integer, primary_key=True)
    colmado_id = Column(Integer, ForeignKey("colmados.id"), nullable=False, index=True)
    cliente_id = Column(Integer, ForeignKey("clientes.id"), nullable=False)
    dia = Column(String(10), nullable=False)
    estado = Column(String(20), nullable=False)
    proveedor_id = Column(String(80), nullable=True)
