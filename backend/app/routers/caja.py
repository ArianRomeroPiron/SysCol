from datetime import UTC, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.dependencies import get_current_user
from app.models import Abono, Colmado, Devolucion, MovimientoCaja, Turno, Usuario, Venta
from app.routers.negocio import open_shift, owned
from app.schemas.negocio import CashMove, CloseShift, OpenShift

router = APIRouter(prefix="/caja", tags=["Caja"])

METHODS = ("efectivo", "tarjeta", "transferencia", "fiao")


def is_manager(user):
    return user.rol in ("dueno", "admin")


def summary(db, shift):
    """Totales del turno a partir de lo que quedó registrado en él (un turno cerrado ya no recibe nada)."""
    names = dict(
        db.execute(select(Usuario.id, Usuario.nombre).where(Usuario.colmado_id == shift.colmado_id)).all()
    )
    sales = db.execute(
        select(Venta.id, Venta.usuario_id, Venta.metodo_pago, Venta.total).where(Venta.turno_id == shift.id)
    ).all()
    payments = db.execute(select(Abono.metodo_pago, Abono.monto).where(Abono.turno_id == shift.id)).all()
    refunds = db.execute(
        select(Devolucion.tipo, Devolucion.reembolso, Devolucion.id_venta_nueva).where(
            Devolucion.turno_id == shift.id, Devolucion.tipo != "reemplazo"
        )
    ).all()
    moves = db.scalars(
        select(MovimientoCaja).where(MovimientoCaja.turno_id == shift.id).order_by(MovimientoCaja.id)
    )
    zero = Decimal("0.00")
    ventas = dict.fromkeys(METHODS, zero)
    people = {}
    by_id = {}
    for sid, uid, method, total in sales:
        ventas[method] += total
        by_id[sid] = (method, total)
        row = people.setdefault(uid, {"nombre": names.get(uid, "?"), "ventas": 0, "total": zero})
        row["ventas"] += 1
        row["total"] += total
    abonos = dict.fromkeys(METHODS[:3], zero)
    for method, amount in payments:
        abonos[method] += amount
    cash_back = zero
    for tipo, refunded, new_id in refunds:
        # En un cambio pagado con tarjeta o transferencia lo devuelto se descuenta de ese cobro, no sale de la gaveta.
        if tipo == "cambio" and new_id in by_id and by_id[new_id][0] in ("tarjeta", "transferencia"):
            offset = min(refunded, by_id[new_id][1])
            ventas[by_id[new_id][0]] -= offset
            refunded -= offset
        cash_back += refunded
    moves = [
        {
            "fecha": m.fecha,
            "tipo": m.tipo,
            "monto": m.monto,
            "motivo": m.motivo,
            "usuario": names.get(m.usuario_id, "?"),
        }
        for m in moves
    ]
    entradas = sum((m["monto"] for m in moves if m["tipo"] == "entrada"), zero)
    salidas = sum((m["monto"] for m in moves if m["tipo"] == "salida"), zero)
    expected = shift.monto_inicial + ventas["efectivo"] + abonos["efectivo"] + entradas - salidas - cash_back
    return {
        "ventas": ventas,
        "cantidad_ventas": len(sales),
        "abonos": abonos,
        "devoluciones": cash_back,
        "cantidad_devoluciones": len(refunds),
        "entradas": entradas,
        "salidas": salidas,
        "efectivo_esperado": expected,
        "por_persona": list(people.values()),
        "movimientos": moves,
    }


def shift_out(db, shift, user):
    names = dict(
        db.execute(select(Usuario.id, Usuario.nombre).where(Usuario.colmado_id == shift.colmado_id)).all()
    )
    out = {
        "id": shift.id,
        "responsable": names.get(shift.usuario_id, "?"),
        "usuario_id": shift.usuario_id,
        "abierto": shift.abierto,
        "cerrado": shift.cerrado,
        "cerrado_por": names.get(shift.cerrado_por) if shift.cerrado_por else None,
        "monto_inicial": shift.monto_inicial,
        "efectivo_contado": shift.efectivo_contado,
        "diferencia": shift.diferencia,
        "nota": shift.nota,
    }
    data = summary(db, shift)
    if shift.cerrado is None and not is_manager(user):
        # Cierre ciego: quien cuenta no ve el efectivo esperado hasta cerrar.
        return out | {"movimientos": data["movimientos"]}
    if shift.cerrado is not None:
        data["efectivo_esperado"] = shift.efectivo_esperado
    return out | data


@router.get("/actual")
def current(user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    shift = db.scalar(select(Turno).where(Turno.colmado_id == user.colmado_id, Turno.cerrado.is_(None)))
    return shift_out(db, shift, user) if shift else None


@router.post("/abrir", status_code=201)
def open_cash(data: OpenShift, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    # Bloquea el colmado para que dos personas no abran la caja al mismo tiempo.
    db.scalar(select(Colmado).where(Colmado.id == user.colmado_id).with_for_update())
    shift = open_shift(db, user, required=False)
    if shift:
        name = db.scalar(select(Usuario.nombre).where(Usuario.id == shift.usuario_id))
        raise HTTPException(409, f"La caja ya está abierta por {name}")
    shift = Turno(
        colmado_id=user.colmado_id,
        usuario_id=user.id,
        monto_inicial=data.monto_inicial,
        abierto=datetime.now(UTC),
    )
    db.add(shift)
    db.commit()
    db.refresh(shift)
    return shift_out(db, shift, user)


@router.post("/movimientos", status_code=201)
def cash_move(data: CashMove, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    ref = str(data.referencia)
    existing = db.scalar(
        select(MovimientoCaja).where(
            MovimientoCaja.colmado_id == user.colmado_id, MovimientoCaja.referencia == ref
        )
    )
    if existing:
        if (existing.tipo, existing.monto, existing.motivo) != (data.tipo, data.monto, data.motivo):
            raise HTTPException(409, "Referencia utilizada para otro movimiento")
        return existing
    shift = open_shift(db, user)
    obj = MovimientoCaja(
        colmado_id=user.colmado_id,
        turno_id=shift.id,
        usuario_id=user.id,
        referencia=ref,
        tipo=data.tipo,
        monto=data.monto,
        motivo=data.motivo,
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.post("/turnos/{id}/cerrar")
def close_cash(
    id: int, data: CloseShift, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)
):
    shift = owned(db, Turno, id, user, lock=True)
    if shift.cerrado is not None:
        raise HTTPException(409, "Este turno ya está cerrado y no se puede modificar")
    if shift.usuario_id != user.id and not is_manager(user):
        raise HTTPException(403, "Solo quien abrió la caja o un administrador puede cerrarla")
    expected = summary(db, shift)["efectivo_esperado"]
    shift.efectivo_esperado = expected
    shift.efectivo_contado = data.efectivo_contado
    shift.diferencia = data.efectivo_contado - expected
    shift.nota = data.nota or None
    shift.cerrado = datetime.now(UTC)
    shift.cerrado_por = user.id
    db.commit()
    db.refresh(shift)
    return shift_out(db, shift, user)


@router.get("/turnos")
def shifts(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    user: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = select(Turno).where(Turno.colmado_id == user.colmado_id, Turno.cerrado.is_not(None))
    if not is_manager(user):
        query = query.where(Turno.usuario_id == user.id)
    names = dict(
        db.execute(select(Usuario.id, Usuario.nombre).where(Usuario.colmado_id == user.colmado_id)).all()
    )
    return [
        {
            "id": s.id,
            "responsable": names.get(s.usuario_id, "?"),
            "abierto": s.abierto,
            "cerrado": s.cerrado,
            "efectivo_esperado": s.efectivo_esperado,
            "efectivo_contado": s.efectivo_contado,
            "diferencia": s.diferencia,
        }
        for s in db.scalars(query.order_by(Turno.id.desc()).offset(offset).limit(limit))
    ]


@router.get("/turnos/{id}")
def shift_report(id: int, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    shift = owned(db, Turno, id, user)
    if shift.usuario_id != user.id and not is_manager(user):
        raise HTTPException(404, "Registro no encontrado")
    return shift_out(db, shift, user)
