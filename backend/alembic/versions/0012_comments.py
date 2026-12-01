"""comments

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-01

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # комментарии с одним уровнем ответов, постмодерация удалением на месте
    op.create_table(
        "comments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("story_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("parent_id", sa.Uuid(), nullable=True),
        sa.Column("text", sa.String(length=2000), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["id"], ["comments.id"], name=op.f("fk_comments_id_comments")),
        sa.ForeignKeyConstraint(["story_id"], ["stories.id"], ondelete="CASCADE", name=op.f("fk_comments_story_id_stories")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE", name=op.f("fk_comments_user_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_comments")),
    )
    op.create_index(op.f("ix_comments_story_id"), "comments", ["story_id"])
    op.create_index(op.f("ix_comments_user_id"), "comments", ["user_id"])
    # soft delete: ответы сохраняют контекст, текст очищается


def downgrade() -> None:
    op.drop_index(op.f("ix_comments_user_id"), table_name="comments")
    op.drop_index(op.f("ix_comments_story_id"), table_name="comments")
    op.drop_table("comments")
