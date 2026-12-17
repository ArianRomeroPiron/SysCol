from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.dependencies import get_current_user
from app.models import Compra, DetalleCompra, Movimiento, Producto, Proveedor, Usuario
from app.routers.negocio import manager, owned
from app.schemas.negocio import Purchase, Supplier

router = APIRouter(tags=["Compras"])


def purchase_out(db, purchase):
    supplier = db.get(Proveedor, purchase.id_proveedor)
    return {
        "id": purchase.id,
        "referencia": purchase.referencia,
        "id_proveedor": purchase.id_proveedor,
        "proveedor": supplier.nombre,
        "factura": purchase.factura,
        "nota": purchase.nota,
        "fecha": purchase.fecha,
        "total": purchase.total,
        "usuario": db.get(Usuario, purchase.usuario_id).nombre,
        "detalles": purchase.detalles,
    }


@router.get("/proveedores")
def suppliers(user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    manager(user)
    return db.scalars(
        select(Proveedor).where(Proveedor.colmado_id == user.colmado_id).order_by(Proveedor.nombre)
    ).all()


@router.post("/proveedores", status_code=201)
def create_supplier(data: Supplier, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    manager(user)
    obj = Proveedor(colmado_id=user.colmado_id, **data.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.put("/proveedores/{id}")
def update_supplier(
    id: int, data: Supplier, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)
):
    manager(user)
    obj = owned(db, Proveedor, id, user)
    for key, value in data.model_dump().items():
        setattr(obj, key, value)
    db.commit()
    db.refresh(obj)
    return obj


@router.get("/compras")
def purchases(
    id_proveedor: int | None = Query(None, gt=0),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    user: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    manager(user)
    query = select(Compra).where(Compra.colmado_id == user.colmado_id)
    if id_proveedor:
        query = query.where(Compra.id_proveedor == id_proveedor)
    rows = db.scalars(query.order_by(Compra.id.desc()).offset(offset).limit(limit)).all()
    return [purchase_out(db, c) for c in rows]


@router.get("/compras/{id}")
def purchase(id: int, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    manager(user)
    return purchase_out(db, owned(db, Compra, id, user))


@router.post("/compras", status_code=201)
def create_purchase(data: Purchase, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    """Suma existencias y deja como costo del producto el de esta compra; el precio de venta no cambia."""
    manager(user)
    ref = str(data.referencia)
    existing = db.scalar(select(Compra).where(Compra.colmado_id == user.colmado_id, Compra.referencia == ref))
    if existing:
        if existing.id_proveedor != data.id_proveedor:
            raise HTTPException(409, "Referencia utilizada para otra compra")
        return purchase_out(db, existing)
    ids = [x.id_producto for x in data.detalles]
    if len(ids) != len(set(ids)):
        raise HTTPException(422, "Agrupa las cantidades del mismo producto")
    supplier = owned(db, Proveedor, data.id_proveedor, user)
    if not supplier.activo:
        raise HTTPException(409, "El proveedor está desactivado")
    obj = Compra(
        colmado_id=user.colmado_id,
        id_proveedor=supplier.id,
        usuario_id=user.id,
        referencia=ref,
        factura=data.factura,
        nota=data.nota,
        total=Decimal(0),
    )
    db.add(obj)
    db.flush()
    total = Decimal(0)
    motivo = f"Compra #{obj.id} · {supplier.nombre}"[:200]
    for item in sorted(data.detalles, key=lambda x: x.id_producto):
        product = owned(db, Producto, item.id_producto, user, lock=True)
        if not product.activo:
            raise HTTPException(409, f"{product.nombre} está desactivado")
        subtotal = (item.costo_unitario * item.cantidad).quantize(Decimal("0.01"))
        total += subtotal
        db.execute(
            update(Producto)
            .where(Producto.id == product.id)
            .values(stock=Producto.stock + item.cantidad, precio_compra=item.costo_unitario)
        )
        db.add(
            DetalleCompra(
                id_compra=obj.id,
                id_producto=product.id,
                nombre=product.nombre,
                cantidad=item.cantidad,
                costo_unitario=item.costo_unitario,
                subtotal=subtotal,
            )
        )
        db.add(
            Movimiento(
                colmado_id=user.colmado_id,
                producto_id=product.id,
                usuario_id=user.id,
                cantidad=item.cantidad,
                motivo=motivo,
            )
        )
    obj.total = total
    db.commit()
    db.refresh(obj)
    return purchase_out(db, obj)
