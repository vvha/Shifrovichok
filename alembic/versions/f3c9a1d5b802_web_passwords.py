"""пароли личного кабинета

Revision ID: f3c9a1d5b802
Revises: e8b2d4f61a90
"""
from alembic import op
import sqlalchemy as sa

revision = "f3c9a1d5b802"
down_revision = "e8b2d4f61a90"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("clients", sa.Column("password_hash", sa.String(), nullable=True))
    op.add_column("clients", sa.Column("email_verified", sa.Boolean(), nullable=False, server_default="false"))
    op.add_column("clients", sa.Column("failed_logins", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("clients", sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("clients", "locked_until")
    op.drop_column("clients", "failed_logins")
    op.drop_column("clients", "email_verified")
    op.drop_column("clients", "password_hash")
