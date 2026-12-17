import csv
import io
from collections import Counter
from datetime import UTC, date, datetime, time, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.dependencies import get_current_user
from app.models import (
    Abono,
    Categoria,
    Cliente,
    Colmado,
    DetalleDevolucion,
    DetalleVenta,
    Deuda,
    Devolucion,
    Movimiento,
    Producto,
    Turno,
    Usuario,
    Venta,
)
from app.schemas.negocio import (
    PASOS_FE,
    Category,
    Customer,
    Exchange,
    Fiscal,
    Payment,
    Product,
    Return,
    Sale,
    Stock,
    Void,
)

router = APIRouter(tags=["Negocio"])


def manager(user):
    if user.rol not in ("dueno", "admin"):
        raise HTTPException(403, "Se requiere permiso de administrador")


def owned(db, cls, id, user, lock=False):
    query = select(cls).where(cls.id == id, cls.colmado_id == user.colmado_id)
    obj = db.scalar(query.with_for_update() if lock else query)
    if obj is None:
        raise HTTPException(404, "Registro no encontrado")
    return obj


def open_shift(db, user, required=True):
    """Turno abierto del colmado, bloqueado hasta el commit para que nadie lo cierre a mitad de un cobro."""
    shift = db.scalar(
        select(Turno).where(Turno.colmado_id == user.colmado_id, Turno.cerrado.is_(None)).with_for_update()
    )
    if shift is None and required:
        raise HTTPException(409, "Abre la caja antes de cobrar o devolver dinero")
    return shift


_ACCENTS = {
    "á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ü": "u", "ñ": "n",
    "Á": "a", "É": "e", "Í": "i", "Ó": "o", "Ú": "u", "Ü": "u", "Ñ": "n",
}  # fmt: skip


def _fold_text(text: str) -> str:
    text = text.strip().lower()
    return "".join(_ACCENTS.get(c, c) for c in text)


def _fold(column):
    """Minúsculas y sin tildes en SQL, para que «cafe» encuentre «Café»."""
    expr = func.lower(column)
    for accented, plain in _ACCENTS.items():
        expr = func.replace(expr, accented, plain)
    return expr


def _contains(q: str) -> str:
    escaped = _fold_text(q).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return "%" + escaped + "%"


CENT = Decimal("0.01")
# Días de negocio en hora de República Dominicana.
DR = timezone(timedelta(hours=-4))
LIMITE_FACTURADOR_GRATUITO = 150


def included_itbis(amount: Decimal, rate: int) -> Decimal:
    """ITBIS contenido en un precio final que ya lo incluye."""
    if not rate:
        return Decimal("0.00")
    return (amount * rate / (100 + rate)).quantize(CENT, rounding=ROUND_HALF_UP)


def period(desde: date, hasta: date):
    if hasta == date.max or hasta < desde or (hasta - desde).days > 366:
        raise HTTPException(422, "Selecciona un período de hasta 366 días")
    start = datetime.combine(desde, time.min, DR).astimezone(UTC)
    end = datetime.combine(hasta + timedelta(days=1), time.min, DR).astimezone(UTC)
    return start, end


def page(db, cls, user, offset, limit):
    return db.scalars(
        select(cls)
        .where(cls.colmado_id == user.colmado_id)
        .order_by(cls.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()


@router.get("/categorias")
def categories(
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
    user: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return page(db, Categoria, user, offset, limit)


@router.post("/categorias", status_code=201)
def category(data: Category, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    manager(user)
    obj = Categoria(colmado_id=user.colmado_id, **data.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.get("/productos")
def products(
    q: str = Query("", max_length=160),
    bajo_stock: bool = False,
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
    user: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = select(Producto).where(Producto.colmado_id == user.colmado_id)
    if q.strip():
        pattern = _contains(q)
        query = query.where(
            _fold(Producto.nombre).like(pattern, escape="\\")
            | func.lower(Producto.codigo_barras).like(pattern, escape="\\")
        )
    if bajo_stock:
        query = query.where(Producto.stock <= Producto.stock_minimo, Producto.activo.is_(True))
    return db.scalars(query.order_by(Producto.nombre, Producto.id).offset(offset).limit(limit)).all()


@router.post("/productos", status_code=201)
def product(data: Product, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    manager(user)
    owned(db, Categoria, data.id_categoria, user)
    obj = Producto(colmado_id=user.colmado_id, **data.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.put("/productos/{id}")
def edit_product(
    id: int, data: Product, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)
):
    manager(user)
    owned(db, Categoria, data.id_categoria, user)
    obj = owned(db, Producto, id, user, lock=True)
    for key, value in data.model_dump().items():
        setattr(obj, key, value)
    db.commit()
    db.refresh(obj)
    return obj


@router.post("/productos/{id}/stock")
def stock(id: int, data: Stock, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    manager(user)
    owned(db, Producto, id, user)
    changed = db.execute(
        update(Producto)
        .where(Producto.id == id, Producto.colmado_id == user.colmado_id, Producto.stock + data.cantidad >= 0)
        .values(stock=Producto.stock + data.cantidad)
    )
    if changed.rowcount != 1:
        raise HTTPException(409, "El ajuste deja stock negativo")
    db.add(
        Movimiento(
            colmado_id=user.colmado_id,
            producto_id=id,
            usuario_id=user.id,
            cantidad=data.cantidad,
            motivo=data.motivo,
        )
    )
    db.commit()
    return owned(db, Producto, id, user)


@router.get("/movimientos")
def movements(
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
    user: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    manager(user)
    return page(db, Movimiento, user, offset, limit)


@router.get("/clientes")
def customers(
    q: str = Query("", max_length=160),
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
    user: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = select(Cliente).where(Cliente.colmado_id == user.colmado_id)
    if q.strip():
        pattern = _contains(q)
        query = query.where(
            _fold(Cliente.nombre).like(pattern, escape="\\")
            | Cliente.telefono.like(pattern, escape="\\")
        )
    return db.scalars(query.order_by(Cliente.nombre, Cliente.id).offset(offset).limit(limit)).all()


@router.post("/clientes", status_code=201)
def customer(data: Customer, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    obj = Cliente(colmado_id=user.colmado_id, **data.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.put("/clientes/{id}")
def edit_customer(
    id: int, data: Customer, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)
):
    manager(user)
    obj = owned(db, Cliente, id, user, lock=True)
    if obj.anonimizado:
        raise HTTPException(409, "El cliente fue anonimizado y no se puede editar")
    if data.limite_credito < obj.saldo:
        raise HTTPException(409, "El límite no puede ser menor que la deuda actual")
    for key, value in data.model_dump().items():
        setattr(obj, key, value)
    db.commit()
    db.refresh(obj)
    return obj


@router.post("/clientes/{id}/anonimizar")
def anonymize_customer(id: int, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    """Borra los datos personales del cliente sin tocar sus ventas, fiao ni abonos. No se puede deshacer."""
    manager(user)
    obj = owned(db, Cliente, id, user, lock=True)
    if obj.anonimizado:
        return obj
    if obj.saldo > 0:
        raise HTTPException(409, "El cliente debe fiao: cobra o salda la deuda antes de anonimizarlo")
    obj.nombre = f"Cliente anonimizado #{obj.id}"
    obj.telefono = ""
    obj.rnc = None
    obj.razon_social = None
    obj.consentimiento_whatsapp = False
    obj.limite_credito = Decimal(0)
    obj.anonimizado = datetime.now(UTC)
    db.commit()
    db.refresh(obj)
    return obj


def sale_out(obj):
    columns = {c.name: getattr(obj, c.name) for c in Venta.__table__.columns}
    return {**columns, "detalles": obj.detalles, "devoluciones": obj.devoluciones}


@router.post("/ventas", status_code=201)
def sale(data: Sale, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    obj = create_sale(data, user, db)
    db.commit()
    db.refresh(obj)
    return sale_out(obj)


def create_sale(data, user, db):
    """Registra la venta sin confirmar la transacción, para poder combinarla con un cambio."""
    ref = str(data.referencia)
    existing = db.scalar(select(Venta).where(Venta.colmado_id == user.colmado_id, Venta.referencia == ref))
    if existing:
        expected = sorted((x.id_producto, x.cantidad) for x in data.detalles)
        actual = sorted((x.id_producto, x.cantidad) for x in existing.detalles)
        if (
            expected != actual
            or data.id_cliente != existing.id_cliente
            or data.metodo_pago != existing.metodo_pago
        ):
            raise HTTPException(409, "Referencia utilizada para otra venta")
        return existing
    ids = [x.id_producto for x in data.detalles]
    if len(ids) != len(set(ids)):
        raise HTTPException(422, "Agrupa las cantidades del mismo producto")
    shift = open_shift(db, user)
    client = owned(db, Cliente, data.id_cliente, user, lock=True) if data.id_cliente else None
    if data.metodo_pago == "fiao" and not client:
        raise HTTPException(422, "El fiao requiere un cliente")
    if client and client.anonimizado:
        raise HTTPException(409, "El cliente fue anonimizado: vende sin cliente")
    details = []
    total = Decimal(0)
    tax = Decimal(0)
    for item in sorted(data.detalles, key=lambda x: x.id_producto):
        product = owned(db, Producto, item.id_producto, user, lock=True)
        if not product.activo:
            raise HTTPException(409, "Producto inactivo")
        changed = db.execute(
            update(Producto)
            .where(Producto.id == product.id, Producto.stock >= item.cantidad, Producto.activo.is_(True))
            .values(stock=Producto.stock - item.cantidad)
        )
        if changed.rowcount != 1:
            raise HTTPException(409, f"Stock insuficiente: {product.nombre}")
        subtotal = product.precio_venta * item.cantidad
        itbis = included_itbis(subtotal, product.tasa_itbis)
        total += subtotal
        tax += itbis
        details.append(
            DetalleVenta(
                id_producto=product.id,
                nombre=product.nombre,
                cantidad=item.cantidad,
                precio_venta=product.precio_venta,
                subtotal=subtotal,
                tasa_itbis=product.tasa_itbis,
                itbis=itbis,
            )
        )
        db.add(
            Movimiento(
                colmado_id=user.colmado_id,
                producto_id=product.id,
                usuario_id=user.id,
                cantidad=-item.cantidad,
                motivo="Venta " + ref,
            )
        )
    if total > Decimal("999999999999.99"):
        raise HTTPException(422, "Total fuera del límite permitido")
    if data.metodo_pago == "fiao":
        changed = db.execute(
            update(Cliente)
            .where(Cliente.id == client.id, Cliente.saldo + total <= Cliente.limite_credito)
            .values(saldo=Cliente.saldo + total)
        )
        if changed.rowcount != 1:
            raise HTTPException(409, "La venta supera el límite de crédito")
    obj = Venta(
        colmado_id=user.colmado_id,
        usuario_id=user.id,
        id_cliente=data.id_cliente,
        referencia=ref,
        subtotal=total - tax,
        impuesto=tax,
        total=total,
        metodo_pago=data.metodo_pago,
        detalles=details,
        turno_id=shift.id,
        rnc_cliente=client.rnc if client else None,
        razon_social_cliente=client.razon_social if client else None,
    )
    db.add(obj)
    db.flush()
    if data.metodo_pago == "fiao":
        db.add(
            Deuda(
                colmado_id=user.colmado_id,
                id_cliente=client.id,
                id_venta=obj.id,
                monto_total=total,
                saldo_pendiente=total,
            )
        )
    return obj


@router.get("/ventas")
def sales(
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
    user: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return [sale_out(x) for x in page(db, Venta, user, offset, limit)]


@router.get("/ventas/exportar")
def export_sales(
    desde: date, hasta: date, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)
):
    """CSV con una fila por producto vendido, listo para el proveedor de e-CF o el contador."""
    manager(user)
    start, end = period(desde, hasta)
    sales = db.scalars(
        select(Venta)
        .where(Venta.colmado_id == user.colmado_id, Venta.fecha >= start, Venta.fecha < end)
        .order_by(Venta.fecha, Venta.id)
    ).all()
    returns = db.scalars(
        select(Devolucion)
        .where(
            Devolucion.colmado_id == user.colmado_id,
            Devolucion.fecha >= start,
            Devolucion.fecha < end,
            Devolucion.tipo != "reemplazo",
        )
        .order_by(Devolucion.fecha, Devolucion.id)
    ).all()
    sold = {x.id: x for x in sales}
    missing = {r.id_venta for r in returns} - set(sold)
    if missing:
        sold.update({x.id: x for x in db.scalars(select(Venta).where(Venta.id.in_(missing)))})
    ids = {x.id_cliente for x in sold.values() if x.id_cliente}
    clients = {c.id: c for c in db.scalars(select(Cliente).where(Cliente.id.in_(ids)))} if ids else {}
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(
        [
            "venta", "fecha", "hora", "metodo_pago", "cliente", "rnc_cedula_cliente",
            "razon_social_cliente", "producto", "cantidad", "precio_unitario",
            "tasa_itbis", "base_imponible", "itbis", "total_linea", "tipo", "motivo",
        ]
    )  # fmt: skip
    # Devoluciones y anulaciones salen como filas negativas en la fecha en que se hicieron.
    events = [(x.fecha, 0, x.id, x, x, 1) for x in sales] + [
        (r.fecha, 1, r.id, r, sold[r.id_venta], -1) for r in returns
    ]
    for when, _, _, event, sale, sign in sorted(events, key=lambda e: e[:3]):
        local = when.replace(tzinfo=when.tzinfo or UTC).astimezone(DR)
        client = clients.get(sale.id_cliente)
        tipo, motivo = ("venta", "") if sign == 1 else (event.tipo, event.motivo)
        for d in event.detalles:
            itbis = d.itbis if d.itbis is not None else Decimal("0.00")
            unit = d.precio_venta if sign == 1 else d.subtotal / d.cantidad
            writer.writerow(
                [
                    sale.id, local.strftime("%Y-%m-%d"), local.strftime("%H:%M"), sale.metodo_pago,
                    client.nombre if client else "", sale.rnc_cliente or "",
                    sale.razon_social_cliente or "", d.nombre, sign * d.cantidad,
                    f"{unit:.2f}", "" if d.tasa_itbis is None else d.tasa_itbis,
                    f"{sign * (d.subtotal - itbis):.2f}", f"{sign * itbis:.2f}", f"{sign * d.subtotal:.2f}",
                    tipo, motivo,
                ]
            )  # fmt: skip
    name = f"syscol-ventas-{desde}-{hasta}.csv"
    return Response(
        "\ufeff" + out.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@router.get("/ventas/{id}")
def get_sale(id: int, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    return sale_out(owned(db, Venta, id, user))


def refund(id, data, tipo, user, db):
    obj = register_refund(id, data, tipo, user, db)
    db.commit()
    db.refresh(obj)
    return obj


def register_refund(id, data, tipo, user, db):
    """Anula, devuelve, cambia o reemplaza parte de una venta (sin commit): stock, fiao e ITBIS.

    Un reemplazo entrega otra unidad igual sin cobrar: la venta no cambia y la unidad sale como merma.
    """
    manager(user)
    damaged = tipo == "reemplazo" or getattr(data, "danado", False)
    ref = str(data.referencia)
    wanted = sorted((x.id_producto, x.cantidad) for x in data.detalles) if tipo != "anulacion" else None
    existing = db.scalar(
        select(Devolucion).where(Devolucion.colmado_id == user.colmado_id, Devolucion.referencia == ref)
    )
    if existing:
        same = sorted((x.id_producto, x.cantidad) for x in existing.detalles)
        if existing.id_venta != id or existing.tipo != tipo or (wanted is not None and wanted != same):
            raise HTTPException(409, "Referencia utilizada para otra devolución")
        return existing
    if wanted is not None and len({x[0] for x in wanted}) != len(wanted):
        raise HTTPException(422, "Agrupa las cantidades del mismo producto")
    # Un reemplazo no mueve dinero: se registra aunque la caja esté cerrada.
    shift = open_shift(db, user, required=tipo != "reemplazo")
    sale = owned(db, Venta, id, user, lock=True)
    if sale.anulada:
        raise HTTPException(409, "La venta ya está anulada")
    qty, tax_back = Counter(), Counter()
    for r in sale.devoluciones:
        if r.tipo == "reemplazo":  # el cliente sigue teniendo esas unidades
            continue
        for x in r.detalles:
            qty[x.id_detalle] += x.cantidad
            tax_back[x.id_detalle] += x.itbis
    lines = {d.id_producto: d for d in sale.detalles}
    if wanted is None:
        items = [(d, d.cantidad - qty[d.id]) for d in sale.detalles if d.cantidad > qty[d.id]]
    else:
        items = []
        for pid, amount in wanted:
            d = lines.get(pid)
            if d is None:
                raise HTTPException(422, "El producto no está en esta venta")
            left = d.cantidad - qty[d.id]
            if amount > left:
                raise HTTPException(409, f"No puedes devolver más de lo vendido: {d.nombre} (quedan {left})")
            items.append((d, amount))
    client = owned(db, Cliente, sale.id_cliente, user, lock=True) if sale.metodo_pago == "fiao" else None
    label = {
        "anulacion": "Anulación",
        "devolucion": "Devolución",
        "cambio": "Cambio",
        "reemplazo": "Reemplazo por defecto",
    }[tipo]
    details = []
    total = tax = Decimal(0)
    for d, amount in sorted(items, key=lambda x: x[0].id_producto):
        # Lo dañado no vuelve al inventario; en un reemplazo además sale una unidad buena.
        change = -amount if tipo == "reemplazo" else 0 if damaged else amount
        if change:
            changed = db.execute(
                update(Producto)
                .where(Producto.id == d.id_producto, Producto.stock + change >= 0)
                .values(stock=Producto.stock + change)
            )
            if changed.rowcount != 1:
                raise HTTPException(409, f"Stock insuficiente: {d.nombre}")
            db.add(
                Movimiento(
                    colmado_id=user.colmado_id,
                    producto_id=d.id_producto,
                    usuario_id=user.id,
                    cantidad=change,
                    motivo=f"{label} venta {sale.referencia}: {data.motivo}"[:200],
                )
            )
        subtotal = Decimal(0) if tipo == "reemplazo" else d.precio_venta * amount
        # Al devolver todo lo que queda se usa el ITBIS restante exacto, sin diferencias de redondeo.
        if tipo == "reemplazo":
            itbis = Decimal(0)
        elif amount == d.cantidad - qty[d.id]:
            itbis = (d.itbis or Decimal(0)) - tax_back[d.id]
        else:
            itbis = included_itbis(subtotal, d.tasa_itbis or 0)
        total += subtotal
        tax += itbis
        details.append(
            DetalleDevolucion(
                id_detalle=d.id,
                id_producto=d.id_producto,
                nombre=d.nombre,
                cantidad=amount,
                subtotal=subtotal,
                tasa_itbis=d.tasa_itbis,
                itbis=itbis,
            )
        )
    refunded = total
    if client:
        debt = db.scalar(select(Deuda).where(Deuda.id_venta == sale.id).with_for_update())
        applied = min(total, debt.saldo_pendiente)
        if applied:
            db.execute(
                update(Deuda).where(Deuda.id == debt.id).values(saldo_pendiente=Deuda.saldo_pendiente - applied)
            )
            db.execute(update(Cliente).where(Cliente.id == client.id).values(saldo=Cliente.saldo - applied))
        refunded = total - applied
    obj = Devolucion(
        colmado_id=user.colmado_id,
        id_venta=sale.id,
        usuario_id=user.id,
        referencia=ref,
        tipo=tipo,
        motivo=data.motivo,
        total=total,
        impuesto=tax,
        reembolso=refunded,
        danado=damaged,
        detalles=details,
        turno_id=shift.id if shift else None,
    )
    db.add(obj)
    if tipo == "anulacion":
        sale.anulada = True
    return obj


@router.post("/ventas/{id}/devoluciones", status_code=201)
def return_items(id: int, data: Return, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    return refund(id, data, "devolucion", user, db)


@router.post("/ventas/{id}/reemplazo", status_code=201)
def replace_items(id: int, data: Return, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    return refund(id, data, "reemplazo", user, db)


@router.post("/ventas/{id}/anular", status_code=201)
def void_sale(id: int, data: Void, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    return refund(id, data, "anulacion", user, db)


@router.post("/ventas/{id}/cambio", status_code=201)
def exchange(id: int, data: Exchange, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    """Devuelve unos productos y vende otros en una sola transacción; si algo falla no se guarda nada."""
    back = register_refund(
        id,
        Return(referencia=data.referencia, motivo=data.motivo, detalles=data.devolver, danado=data.danado),
        "cambio",
        user,
        db,
    )
    original = owned(db, Venta, id, user)
    client = db.get(Cliente, original.id_cliente) if original.id_cliente else None
    new = create_sale(
        Sale(
            referencia=data.referencia,
            # Lo que se lleve un cliente anonimizado queda como venta sin cliente.
            id_cliente=None if client is None or client.anonimizado else client.id,
            metodo_pago=data.metodo_pago,
            detalles=data.llevar,
        ),
        user,
        db,
    )
    db.flush()
    back.id_venta_nueva = new.id
    db.commit()
    db.refresh(back)
    db.refresh(new)
    # Lo devuelto en efectivo compensa lo que se cobra; si la venta nueva es fiao, va a la cuenta.
    net = (Decimal(0) if new.metodo_pago == "fiao" else new.total) - back.reembolso
    return {
        "devolucion": back,
        "venta": sale_out(new),
        "cobrar": max(net, Decimal(0)),
        "devolver": max(-net, Decimal(0)),
    }


@router.get("/deudas")
def debts(
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
    user: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return page(db, Deuda, user, offset, limit)


@router.post("/deudas/{id}/abonos", status_code=201)
def pay(id: int, data: Payment, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    existing = db.scalar(
        select(Abono).where(Abono.colmado_id == user.colmado_id, Abono.referencia == str(data.referencia))
    )
    if existing:
        if existing.id_deuda != id or existing.monto != data.monto or existing.metodo_pago != data.metodo_pago:
            raise HTTPException(409, "Referencia utilizada para otro abono")
        return existing
    shift = open_shift(db, user)
    debt = owned(db, Deuda, id, user)
    client = owned(db, Cliente, debt.id_cliente, user, lock=True)
    debt = owned(db, Deuda, id, user, lock=True)
    changed = db.execute(
        update(Deuda)
        .where(Deuda.id == id, Deuda.saldo_pendiente >= data.monto)
        .values(saldo_pendiente=Deuda.saldo_pendiente - data.monto)
    )
    if changed.rowcount != 1:
        raise HTTPException(409, "El abono supera el saldo pendiente")
    db.execute(update(Cliente).where(Cliente.id == client.id).values(saldo=Cliente.saldo - data.monto))
    obj = Abono(
        colmado_id=user.colmado_id,
        id_deuda=id,
        monto=data.monto,
        referencia=str(data.referencia),
        usuario_id=user.id,
        metodo_pago=data.metodo_pago,
        turno_id=shift.id,
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.get("/abonos")
def payments(
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
    user: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return page(db, Abono, user, offset, limit)


@router.get("/reportes")
def reports(
    desde: date, hasta: date, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)
):
    manager(user)
    start, end = period(desde, hasta)
    conditions = (Venta.colmado_id == user.colmado_id, Venta.fecha >= start, Venta.fecha < end)
    # Las devoluciones cuentan en el día en que se hicieron, como una nota de crédito.
    returns = (Devolucion.colmado_id == user.colmado_id, Devolucion.fecha >= start, Devolucion.fecha < end)
    count = db.scalar(select(func.count(Venta.id)).where(*conditions, Venta.anulada.is_(False)))
    total, itbis = db.execute(
        select(func.coalesce(func.sum(Venta.total), 0), func.coalesce(func.sum(Venta.impuesto), 0)).where(
            *conditions
        )
    ).one()
    back, back_itbis = db.execute(
        select(func.coalesce(func.sum(Devolucion.total), 0), func.coalesce(func.sum(Devolucion.impuesto), 0)).where(
            *returns
        )
    ).one()
    net = {}
    sold = db.execute(
        select(
            DetalleVenta.id_producto,
            DetalleVenta.nombre,
            func.sum(DetalleVenta.cantidad),
            func.sum(DetalleVenta.subtotal),
        )
        .join(Venta, Venta.id == DetalleVenta.id_venta)
        .where(*conditions)
        .group_by(DetalleVenta.id_producto, DetalleVenta.nombre)
    ).all()
    for pid, name, qty, amount in sold:
        row = net.setdefault(pid, {"nombre": name, "cantidad": 0, "total": Decimal(0)})
        row["cantidad"] += qty
        row["total"] += Decimal(amount)
    given_back = db.execute(
        select(
            DetalleDevolucion.id_producto,
            DetalleDevolucion.nombre,
            func.sum(DetalleDevolucion.cantidad),
            func.sum(DetalleDevolucion.subtotal),
        )
        .join(Devolucion, Devolucion.id == DetalleDevolucion.id_devolucion)
        .where(*returns, Devolucion.tipo != "reemplazo")
        .group_by(DetalleDevolucion.id_producto, DetalleDevolucion.nombre)
    ).all()
    for pid, name, qty, amount in given_back:
        row = net.setdefault(pid, {"nombre": name, "cantidad": 0, "total": Decimal(0)})
        row["cantidad"] -= qty
        row["total"] -= Decimal(amount)
    top = sorted((x for x in net.values() if x["cantidad"] > 0), key=lambda x: -x["cantidad"])[:20]
    pending = db.scalar(
        select(func.coalesce(func.sum(Cliente.saldo), 0)).where(Cliente.colmado_id == user.colmado_id)
    )
    return {
        "ventas": count,
        "total": Decimal(total) - Decimal(back),
        "itbis": Decimal(itbis) - Decimal(back_itbis),
        "devoluciones": back,
        "deuda_pendiente": pending,
        "productos": top,
    }


def colmado_out(store):
    pasos = [x for x in (store.pasos_fe or "").split(",") if x in PASOS_FE]
    return {
        "id": store.id,
        "nombre": store.nombre,
        "rnc": store.rnc,
        "razon_social": store.razon_social,
        "direccion": store.direccion,
        "pasos_fe": pasos,
    }


@router.get("/colmado")
def get_store(user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    return colmado_out(db.get(Colmado, user.colmado_id))


@router.put("/colmado")
def edit_store(data: Fiscal, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    manager(user)
    store = db.get(Colmado, user.colmado_id)
    store.rnc = data.rnc
    store.razon_social = data.razon_social
    store.direccion = data.direccion
    store.pasos_fe = ",".join(x for x in PASOS_FE if x in data.pasos_fe)
    db.commit()
    db.refresh(store)
    return colmado_out(store)


@router.get("/fiscal/resumen")
def fiscal_summary(user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    """Volumen de facturas e ITBIS para decidir cómo emitir los e-CF."""
    manager(user)
    today = datetime.now(DR).date()
    start, end = period(today - timedelta(days=29), today)
    month_start, _ = period(today.replace(day=1), today)
    mine = (Venta.colmado_id == user.colmado_id, Venta.anulada.is_(False))
    last_30 = db.scalar(select(func.count(Venta.id)).where(*mine, Venta.fecha >= start, Venta.fecha < end))
    rows = db.execute(
        select(
            DetalleVenta.tasa_itbis,
            func.coalesce(func.sum(DetalleVenta.subtotal), 0),
            func.coalesce(func.sum(DetalleVenta.itbis), 0),
        )
        .join(Venta, Venta.id == DetalleVenta.id_venta)
        .where(Venta.colmado_id == user.colmado_id, Venta.fecha >= month_start, Venta.fecha < end)
        .group_by(DetalleVenta.tasa_itbis)
    ).all()
    back = db.execute(
        select(
            DetalleDevolucion.tasa_itbis,
            func.coalesce(func.sum(DetalleDevolucion.subtotal), 0),
            func.coalesce(func.sum(DetalleDevolucion.itbis), 0),
        )
        .join(Devolucion, Devolucion.id == DetalleDevolucion.id_devolucion)
        .where(Devolucion.colmado_id == user.colmado_id, Devolucion.fecha >= month_start, Devolucion.fecha < end)
        .group_by(DetalleDevolucion.tasa_itbis)
    ).all()
    by_rate = {}
    for sign, group in ((1, rows), (-1, back)):
        for rate, amount, itbis in group:
            acc = by_rate.setdefault(rate, [Decimal(0), Decimal(0)])
            acc[0] += sign * Decimal(amount)
            acc[1] += sign * Decimal(itbis)
    rows = sorted(
        ((r, t, i) for r, (t, i) in by_rate.items() if t or i), key=lambda x: (x[0] is None, -(x[0] or 0))
    )
    with_rnc = db.scalar(
        select(func.count(Venta.id))
        .where(*mine, Venta.fecha >= start, Venta.fecha < end, Venta.rnc_cliente.is_not(None))
    )
    return {
        "ventas_30_dias": last_30,
        "limite_facturador_gratuito": LIMITE_FACTURADOR_GRATUITO,
        "recomendacion": "facturador_gratuito" if last_30 <= LIMITE_FACTURADOR_GRATUITO else "proveedor",
        "ventas_con_rnc_30_dias": with_rnc,
        "mes": {
            "desde": today.replace(day=1).isoformat(),
            "por_tasa": [
                {"tasa": rate, "total": total, "base": total - tax, "itbis": tax}
                for rate, total, tax in rows
            ],
            "itbis": sum((tax for _, _, tax in rows), Decimal("0.00")),
        },
    }


@router.get("/whatsapp/{id}")
def reminder(id: int, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    client = owned(db, Cliente, id, user)
    if not client.consentimiento_whatsapp:
        raise HTTPException(409, "El cliente no ha autorizado recordatorios")
    if client.saldo <= 0:
        raise HTTPException(409, "El cliente no tiene saldo pendiente")
    message = f"Hola {client.nombre}, te recordamos tu saldo pendiente de RD$ {client.saldo:.2f}. Gracias."
    return {
        "modo": "manual",
        "mensaje": message,
        "url": "https://wa.me/" + client.telefono.lstrip("+") + "?text=" + quote(message),
    }


@router.get("/avisos")
def notices(
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
    user: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.models import Aviso

    manager(user)
    return page(db, Aviso, user, offset, limit)
