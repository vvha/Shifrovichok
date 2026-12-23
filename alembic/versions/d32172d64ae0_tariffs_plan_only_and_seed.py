"""tariffs plan only and seed

Revision ID: d32172d64ae0
Revises: 0411d8b2c48a
Create Date: 2026-12-19 18:10:08.741881

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd32172d64ae0'
down_revision: Union[str, Sequence[str], None] = '0411d8b2c48a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


SEED = [
    {"plan": "MONTH_1", "price": 179.0},
    {"plan": "MONTH_3", "price": 499.0},
    {"plan": "MONTH_6", "price": 849.0},
]


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {c["name"] for c in inspector.get_columns("tariffs")}

    if "plan" not in columns:
        op.add_column("tariffs", sa.Column("plan", sa.String(), nullable=False))
    if "period" in columns:
        op.drop_column("tariffs", "period")
    if "tariff_name" in columns:
        op.drop_column("tariffs", "tariff_name")

    uniques = {tuple(u["column_names"]) for u in inspector.get_unique_constraints("tariffs")}
    if ("plan",) not in uniques:
        op.create_unique_constraint("uq_tariffs_plan", "tariffs", ["plan"])

    count = bind.execute(sa.text("SELECT COUNT(*) FROM tariffs")).scalar()
    if count == 0:
        op.bulk_insert(
            sa.table(
                "tariffs",
                sa.column("plan", sa.String),
                sa.column("price", sa.Float),
            ),
            SEED,
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {c["name"] for c in inspector.get_columns("tariffs")}

    op.execute(sa.text("DELETE FROM tariffs WHERE plan IN ('MONTH_1', 'MONTH_3', 'MONTH_6')"))

    if "tariff_name" not in columns:
        op.add_column("tariffs", sa.Column("tariff_name", sa.String(), nullable=True))
    if "period" not in columns:
        op.add_column("tariffs", sa.Column("period", sa.Integer(), nullable=True))

    uniques = {u["name"] for u in inspector.get_unique_constraints("tariffs")}
    if "uq_tariffs_plan" in uniques:
        op.drop_constraint("uq_tariffs_plan", "tariffs", type_="unique")
    if "plan" in columns:
        op.drop_column("tariffs", "plan")
