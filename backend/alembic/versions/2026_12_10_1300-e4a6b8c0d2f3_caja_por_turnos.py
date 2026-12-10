"""caja por turnos: turnos, movimientos de caja y método de pago de abonos

Revision ID: e4a6b8c0d2f3
Revises: d3f5a7c9e1b2
Create Date: 2026-12-10 13:00:00

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "e4a6b8c0d2f3"
down_revision: Union[str, Sequence[str], None] = "d3f5a7c9e1b2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "turnos",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("colmado_id", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column(
            "abierto",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column("monto_inicial", sa.Numeric(14, 2), nullable=False),
        sa.Column("cerrado", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cerrado_por", sa.Integer(), nullable=True),
        sa.Column("efectivo_esperado", sa.Numeric(14, 2), nullable=True),
        sa.Column("efectivo_contado", sa.Numeric(14, 2), nullable=True),
        sa.Column("diferencia", sa.Numeric(14, 2), nullable=True),
        sa.Column("nota", sa.String(length=300), nullable=True),
        sa.ForeignKeyConstraint(["colmado_id"], ["colmados.id"]),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"]),
        sa.ForeignKeyConstraint(["cerrado_por"], ["usuarios.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_turnos_colmado_id"), "turnos", ["colmado_id"])
    op.create_table(
        "movimientos_caja",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("colmado_id", sa.Integer(), nullable=False),
        sa.Column("turno_id", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("referencia", sa.String(length=80), nullable=False),
        sa.Column("tipo", sa.String(length=10), nullable=False),
        sa.Column("monto", sa.Numeric(14, 2), nullable=False),
        sa.Column("motivo", sa.String(length=200), nullable=False),
        sa.Column(
            "fecha", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False
        ),
        sa.ForeignKeyConstraint(["colmado_id"], ["colmados.id"]),
        sa.ForeignKeyConstraint(["turno_id"], ["turnos.id"]),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("colmado_id", "referencia"),
    )
    op.create_index(op.f("ix_movimientos_caja_colmado_id"), "movimientos_caja", ["colmado_id"])
    op.create_index(op.f("ix_movimientos_caja_turno_id"), "movimientos_caja", ["turno_id"])
    for table in ("ventas", "abonos", "devoluciones"):
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column("turno_id", sa.Integer(), nullable=True))
            batch.create_foreign_key(f"fk_{table}_turno_id_turnos", "turnos", ["turno_id"], ["id"])
            batch.create_index(f"ix_{table}_turno_id", ["turno_id"])
    op.add_column(
        "abonos", sa.Column("metodo_pago", sa.String(length=20), nullable=False, server_default="efectivo")
    )


def downgrade() -> None:
    op.drop_column("abonos", "metodo_pago")
    for table in ("devoluciones", "abonos", "ventas"):
        with op.batch_alter_table(table) as batch:
            batch.drop_index(f"ix_{table}_turno_id")
            batch.drop_constraint(f"fk_{table}_turno_id_turnos", type_="foreignkey")
            batch.drop_column("turno_id")
    op.drop_index(op.f("ix_movimientos_caja_turno_id"), table_name="movimientos_caja")
    op.drop_index(op.f("ix_movimientos_caja_colmado_id"), table_name="movimientos_caja")
    op.drop_table("movimientos_caja")
    op.drop_index(op.f("ix_turnos_colmado_id"), table_name="turnos")
    op.drop_table("turnos")
