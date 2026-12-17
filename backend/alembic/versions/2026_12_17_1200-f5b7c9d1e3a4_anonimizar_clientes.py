"""anonimizar clientes: marca en clientes y copia de datos fiscales en ventas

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
    op.add_column("clientes", sa.Column("anonimizado", sa.DateTime(timezone=True), nullable=True))
    op.add_column("ventas", sa.Column("rnc_cliente", sa.String(length=11), nullable=True))
    op.add_column("ventas", sa.Column("razon_social_cliente", sa.String(length=160), nullable=True))
    # Las ventas ya hechas toman los datos fiscales que el cliente tiene hoy.
    op.execute(
        "UPDATE ventas SET "
        "rnc_cliente = (SELECT rnc FROM clientes WHERE clientes.id = ventas.id_cliente), "
        "razon_social_cliente = (SELECT razon_social FROM clientes WHERE clientes.id = ventas.id_cliente) "
        "WHERE id_cliente IS NOT NULL"
    )


def downgrade() -> None:
    op.drop_column("ventas", "razon_social_cliente")
    op.drop_column("ventas", "rnc_cliente")
    op.drop_column("clientes", "anonimizado")
