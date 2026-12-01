"""story thanks

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-02

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # приватное «спасибо»: кто поблагодарил какую историю
    # счётчики никому кроме самой авторки не показываются
    op.create_table(
        "story_thanks",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("story_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["story_id"], ["stories.id"], ondelete="CASCADE", name=op.f("fk_story_thanks_story_id_stories")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE", name=op.f("fk_story_thanks_user_id_users")),
        sa.PrimaryKeyConstraint("user_id", "story_id", name=op.f("pk_story_thanks")),
    )
    op.create_index(op.f("ix_story_thanks_story_id"), "story_thanks", ["story_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_story_thanks_story_id"), table_name="story_thanks")
    op.drop_table("story_thanks")
