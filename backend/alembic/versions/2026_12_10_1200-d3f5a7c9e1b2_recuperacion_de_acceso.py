"""recuperación de acceso: códigos de un solo uso y versión de sesión

Revision ID: d3f5a7c9e1b2
Revises: b8d14f2e6a31
Create Date: 2026-12-10 12:00:00

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "d3f5a7c9e1b2"
down_revision: Union[str, Sequence[str], None] = "b8d14f2e6a31"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("usuarios", sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"))
    op.create_table(
        "codigos_acceso",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("codigo_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "creado",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column("expira", sa.DateTime(timezone=True), nullable=False),
        sa.Column("usado", sa.DateTime(timezone=True), nullable=True),
        sa.Column("intentos", sa.Integer(), nullable=False, server_default="0"),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_codigos_acceso_usuario_id"), "codigos_acceso", ["usuario_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_codigos_acceso_usuario_id"), table_name="codigos_acceso")
    op.drop_table("codigos_acceso")
    op.drop_column("usuarios", "token_version")
