"""tariffs name

Revision ID: a7c3e9f12d48
Revises: d32172d64ae0
Create Date: 2026-12-19 19:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a7c3e9f12d48'
down_revision: Union[str, Sequence[str], None] = 'd32172d64ae0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


PLAN_NAMES = {
    "DAYS_1": "1 день",
    "DAYS_2": "2 дня",
    "DAYS_3": "3 дня",
    "WEEKS_1": "1 неделя",
    "WEEKS_2": "2 недели",
    "WEEKS_3": "3 недели",
    "MONTH_1": "1 месяц",
    "MONTH_3": "3 месяца",
    "MONTH_6": "6 месяцев",
}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {c["name"] for c in inspector.get_columns("tariffs")}

    if "name" not in columns:
        op.add_column("tariffs", sa.Column("name", sa.String(), nullable=True))

    for plan, name in PLAN_NAMES.items():
        bind.execute(
            sa.text("UPDATE tariffs SET name = :name WHERE plan = :plan AND name IS NULL"),
            {"name": name, "plan": plan},
        )
    bind.execute(sa.text("UPDATE tariffs SET name = plan WHERE name IS NULL"))

    op.alter_column("tariffs", "name", existing_type=sa.String(), nullable=False)

    uniques = {tuple(u["column_names"]) for u in inspector.get_unique_constraints("tariffs")}
    if ("name",) not in uniques:
        op.create_unique_constraint("uq_tariffs_name", "tariffs", ["name"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    uniques = {u["name"] for u in inspector.get_unique_constraints("tariffs")}
    if "uq_tariffs_name" in uniques:
        op.drop_constraint("uq_tariffs_name", "tariffs", type_="unique")

    columns = {c["name"] for c in inspector.get_columns("tariffs")}
    if "name" in columns:
        op.drop_column("tariffs", "name")