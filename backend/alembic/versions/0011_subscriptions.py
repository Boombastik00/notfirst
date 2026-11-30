"""subscriptions and stories author index

Revision ID: 0011
Revises: 0010
Create Date: 2026-11-30

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # подписки на авторок: кто на кого, счётчики никому не показываем
    op.create_table(
        "subscriptions",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("author_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE", name=op.f("fk_subscriptions_user_id_users")),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], ondelete="CASCADE", name=op.f("fk_subscriptions_author_id_users")),
        sa.PrimaryKeyConstraint("user_id", "author_id", name=op.f("pk_subscriptions")),
        sa.UniqueConstraint("user_id", "author_id", name=op.f("uq_subscriptions_user_id_author_id")),
    )
    op.create_index(op.f("ix_subscriptions_author_id"), "subscriptions", ["author_id"])

    # лента подписок ищет истории по авторке: нужен индекс
    op.create_index(op.f("ix_stories_created_by"), "stories", ["created_by"])


def downgrade() -> None:
    op.drop_index(op.f("ix_stories_created_by"), table_name="stories")
    op.drop_index(op.f("ix_subscriptions_author_id"), table_name="subscriptions")
    op.drop_table("subscriptions")
