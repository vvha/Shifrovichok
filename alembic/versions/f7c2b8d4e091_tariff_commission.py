"""комиссия платёжной системы в тарифе

Revision ID: f7c2b8d4e091
Revises: d9a4f1c7b385
"""
from alembic import op
import sqlalchemy as sa

revision = "f7c2b8d4e091"
down_revision = "d9a4f1c7b385"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tariffs", sa.Column("commission", sa.Float(), nullable=False, server_default="0"))


def downgrade() -> None:
    op.drop_column("tariffs", "commission")
