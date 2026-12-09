"""anulaciones, devoluciones y cambios de ventas

Revision ID: b8d14f2e6a31
Revises: a7e3c91d4b20
Create Date: 2026-12-09 12:00:00

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "b8d14f2e6a31"
down_revision: Union[str, Sequence[str], None] = "a7e3c91d4b20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("ventas", sa.Column("anulada", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_table(
        "devoluciones",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("colmado_id", sa.Integer(), nullable=False),
        sa.Column("id_venta", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("referencia", sa.String(length=80), nullable=False),
        sa.Column("tipo", sa.String(length=20), nullable=False),
        sa.Column("motivo", sa.String(length=200), nullable=False),
        sa.Column("fecha", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("total", sa.Numeric(14, 2), nullable=False),
        sa.Column("impuesto", sa.Numeric(14, 2), nullable=False),
        sa.Column("reembolso", sa.Numeric(14, 2), nullable=False),
        sa.Column("id_venta_nueva", sa.Integer(), nullable=True),
        sa.Column("danado", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.ForeignKeyConstraint(["colmado_id"], ["colmados.id"]),
        sa.ForeignKeyConstraint(["id_venta_nueva"], ["ventas.id"]),
        sa.ForeignKeyConstraint(["id_venta"], ["ventas.id"]),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("colmado_id", "referencia"),
    )
    op.create_index(op.f("ix_devoluciones_colmado_id"), "devoluciones", ["colmado_id"])
    op.create_index(op.f("ix_devoluciones_id_venta"), "devoluciones", ["id_venta"])
    op.create_index(op.f("ix_devoluciones_fecha"), "devoluciones", ["fecha"])
    op.create_table(
        "detalle_devolucion",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("id_devolucion", sa.Integer(), nullable=False),
        sa.Column("id_detalle", sa.Integer(), nullable=False),
        sa.Column("id_producto", sa.Integer(), nullable=False),
        sa.Column("nombre", sa.String(length=160), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.Column("subtotal", sa.Numeric(14, 2), nullable=False),
        sa.Column("tasa_itbis", sa.Integer(), nullable=True),
        sa.Column("itbis", sa.Numeric(14, 2), nullable=False),
        sa.ForeignKeyConstraint(["id_devolucion"], ["devoluciones.id"]),
        sa.ForeignKeyConstraint(["id_detalle"], ["detalle_venta.id"]),
        sa.ForeignKeyConstraint(["id_producto"], ["productos.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_detalle_devolucion_id_devolucion"), "detalle_devolucion", ["id_devolucion"])


def downgrade() -> None:
    op.drop_index(op.f("ix_detalle_devolucion_id_devolucion"), table_name="detalle_devolucion")
    op.drop_table("detalle_devolucion")
    op.drop_index(op.f("ix_devoluciones_fecha"), table_name="devoluciones")
    op.drop_index(op.f("ix_devoluciones_id_venta"), table_name="devoluciones")
    op.drop_index(op.f("ix_devoluciones_colmado_id"), table_name="devoluciones")
    op.drop_table("devoluciones")
    op.drop_column("ventas", "anulada")
