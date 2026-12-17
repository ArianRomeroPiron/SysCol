"""proveedores y registro de compras

Revision ID: f5b7c9d1e3a4
Revises: e4a6b8c0d2f3
Create Date: 2026-12-17 12:00:00

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "f5b7c9d1e3a4"
down_revision: Union[str, Sequence[str], None] = "e4a6b8c0d2f3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "proveedores",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("colmado_id", sa.Integer(), nullable=False),
        sa.Column("nombre", sa.String(length=160), nullable=False),
        sa.Column("telefono", sa.String(length=20), nullable=True),
        sa.Column("rnc", sa.String(length=11), nullable=True),
        sa.Column("activo", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.ForeignKeyConstraint(["colmado_id"], ["colmados.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_proveedores_colmado_id", "proveedores", ["colmado_id"])
    op.create_table(
        "compras",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("colmado_id", sa.Integer(), nullable=False),
        sa.Column("id_proveedor", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("referencia", sa.String(length=80), nullable=False),
        sa.Column("factura", sa.String(length=60), nullable=True),
        sa.Column("nota", sa.String(length=300), nullable=True),
        sa.Column(
            "fecha",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column("total", sa.Numeric(14, 2), nullable=False),
        sa.ForeignKeyConstraint(["colmado_id"], ["colmados.id"]),
        sa.ForeignKeyConstraint(["id_proveedor"], ["proveedores.id"]),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("colmado_id", "referencia"),
    )
    op.create_index("ix_compras_colmado_id", "compras", ["colmado_id"])
    op.create_index("ix_compras_id_proveedor", "compras", ["id_proveedor"])
    op.create_table(
        "detalle_compra",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("id_compra", sa.Integer(), nullable=False),
        sa.Column("id_producto", sa.Integer(), nullable=False),
        sa.Column("nombre", sa.String(length=160), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.Column("costo_unitario", sa.Numeric(14, 2), nullable=False),
        sa.Column("subtotal", sa.Numeric(14, 2), nullable=False),
        sa.ForeignKeyConstraint(["id_compra"], ["compras.id"]),
        sa.ForeignKeyConstraint(["id_producto"], ["productos.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_detalle_compra_id_compra", "detalle_compra", ["id_compra"])


def downgrade() -> None:
    op.drop_index("ix_detalle_compra_id_compra", table_name="detalle_compra")
    op.drop_table("detalle_compra")
    op.drop_index("ix_compras_id_proveedor", table_name="compras")
    op.drop_index("ix_compras_colmado_id", table_name="compras")
    op.drop_table("compras")
    op.drop_index("ix_proveedores_colmado_id", table_name="proveedores")
    op.drop_table("proveedores")
