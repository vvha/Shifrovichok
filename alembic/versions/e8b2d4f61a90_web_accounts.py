"""web accounts: client_id как основной идентификатор

Revision ID: e8b2d4f61a90
Revises: c4e1a7b92f30

Только добавляет: id клиентов и все связи остаются прежними.
"""
from alembic import op
import sqlalchemy as sa

revision = "e8b2d4f61a90"
down_revision = "c4e1a7b92f30"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("clients", "tg_id", existing_type=sa.BigInteger(), nullable=True)
    op.add_column("clients", sa.Column("email", sa.String(), nullable=True))
    op.add_column("clients", sa.Column("panel_username", sa.String(), nullable=True))
    op.add_column("clients", sa.Column("trial_used_at", sa.DateTime(timezone=True), nullable=True))
    # В панели пользователи уже названы по tg_id - запоминаем это, там ничего не меняется
    op.execute("UPDATE clients SET panel_username = tg_id::text")
    # У кого уже есть подписка, тому пробный период повторно не положен
    op.execute("UPDATE clients SET trial_used_at = now() WHERE id IN (SELECT uid FROM vpn_subscriptions)")
    op.create_unique_constraint("uq_clients_email", "clients", ["email"])
    op.create_unique_constraint("uq_clients_panel_username", "clients", ["panel_username"])

    op.create_table(
        "web_sessions",
        sa.Column("token_hash", sa.String(), primary_key=True),
        sa.Column("client_id", sa.Integer(), sa.ForeignKey("clients.id", ondelete="CASCADE"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_web_sessions_client_id", "web_sessions", ["client_id"])
    op.create_table(
        "login_codes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("email", sa.String(), nullable=True),
        sa.Column("client_id", sa.Integer(), sa.ForeignKey("clients.id", ondelete="CASCADE"), nullable=True),
        sa.Column("code_hash", sa.String(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_login_codes_email", "login_codes", ["email"])
    op.create_index("ix_login_codes_code_hash", "login_codes", ["code_hash"])


def downgrade() -> None:
    op.drop_table("login_codes")
    op.drop_table("web_sessions")
    op.drop_constraint("uq_clients_panel_username", "clients", type_="unique")
    op.drop_constraint("uq_clients_email", "clients", type_="unique")
    op.drop_column("clients", "trial_used_at")
    op.drop_column("clients", "panel_username")
    op.drop_column("clients", "email")
    # Не выполнится, если уже есть клиенты без Telegram
    op.alter_column("clients", "tg_id", existing_type=sa.BigInteger(), nullable=False)
