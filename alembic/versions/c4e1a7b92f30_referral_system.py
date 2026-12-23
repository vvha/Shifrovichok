"""referral system

Revision ID: c4e1a7b92f30
Revises: a7c3e9f12d48
Create Date: 2026-12-23 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c4e1a7b92f30'
down_revision: Union[str, Sequence[str], None] = 'a7c3e9f12d48'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("clients", sa.Column("referrer_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_clients_referrer_id", "clients", "clients", ["referrer_id"], ["id"], ondelete="SET NULL"
    )
    op.create_index("ix_clients_referrer_id", "clients", ["referrer_id"])

    op.create_table(
        "referral_rewards",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("referrer_id", sa.Integer(), nullable=False),
        sa.Column("referred_id", sa.Integer(), nullable=False),
        sa.Column("payment_id", sa.Integer(), nullable=False),
        sa.Column("days", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["referrer_id"], ["clients.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["referred_id"], ["clients.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["payment_id"], ["payments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("payment_id"),
    )
    op.create_index("ix_referral_rewards_referrer_id", "referral_rewards", ["referrer_id"])


def downgrade() -> None:
    op.drop_table("referral_rewards")
    op.drop_index("ix_clients_referrer_id", table_name="clients")
    op.drop_constraint("fk_clients_referrer_id", "clients", type_="foreignkey")
    op.drop_column("clients", "referrer_id")
