"""photos for comments and stories

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-06

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # маленькие фото в комментариях: одна на комментарий
    op.add_column("comments", sa.Column("photo_url", sa.String(500), nullable=True))
    # фото исторей: до трёх, порядок важен
    op.create_table(
        "story_photos",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("story_id", sa.Uuid(), nullable=False),
        sa.Column("photo_url", sa.String(500), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_story_photos"),
        sa.ForeignKeyConstraint(
            ["story_id"],
            ["stories.id"],
            name="fk_story_photos_story_id_stories",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_story_photos_story_id", "story_photos", ["story_id"])


def downgrade() -> None:
    op.drop_index("ix_story_photos_story_id", table_name="story_photos")
    op.drop_table("story_photos")
    op.drop_column("comments", "photo_url")
