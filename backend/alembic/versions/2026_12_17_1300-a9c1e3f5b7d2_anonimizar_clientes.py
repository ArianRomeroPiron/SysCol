"""anonimizar clientes: marca en clientes y copia de datos fiscales en ventas

Revision ID: a9c1e3f5b7d2
Revises: f5b7c9d1e3a4
Create Date: 2026-12-17 13:00:00

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "a9c1e3f5b7d2"
down_revision: Union[str, Sequence[str], None] = "f5b7c9d1e3a4"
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
    with op.batch_alter_table("ventas") as batch:
        batch.drop_column("razon_social_cliente")
        batch.drop_column("rnc_cliente")
    with op.batch_alter_table("clientes") as batch:
        batch.drop_column("anonimizado")
