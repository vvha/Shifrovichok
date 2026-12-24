"""ссылка подписки из панели

Revision ID: b7d2f9a4c6e1
Revises: f3c9a1d5b802
"""
from alembic import op
import sqlalchemy as sa

revision = "b7d2f9a4c6e1"
down_revision = "f3c9a1d5b802"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("vpn_subscriptions", sa.Column("sub_url", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("vpn_subscriptions", "sub_url")
