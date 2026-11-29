"""story profession becomes a multi tag

Revision ID: 0010
Revises: 0009
Create Date: 2026-11-29

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # профессии исторей переезжают в общие m2m-теги: историй может быть про несколько профессий
    op.execute(
        """
        INSERT INTO story_tags (story_id, tag_id)
        SELECT id, profession_tag_id FROM stories
        WHERE profession_tag_id IS NOT NULL
        ON CONFLICT DO NOTHING
        """
    )
    op.drop_index(op.f("ix_stories_profession_tag_id"), table_name="stories")
    op.drop_column("stories", "profession_tag_id")


def downgrade() -> None:
    op.add_column(
        "stories",
        sa.Column(
            "profession_tag_id",
            sa.Integer(),
            sa.ForeignKey("tags.id", ondelete="RESTRICT"),
            nullable=True,
        ),
    )
    op.create_index(op.f("ix_stories_profession_tag_id"), "stories", ["profession_tag_id"])
    # обратно берём первую профессию если она была
    op.execute(
        """
        UPDATE stories s
        SET profession_tag_id = st.tag_id
        FROM story_tags st
        JOIN tags t ON t.id = st.tag_id
        JOIN tag_groups tg ON tg.id = t.group_id
        WHERE st.story_id = s.id AND tg.code = 'professions'
        """
    )
    op.execute(
        """
        DELETE FROM story_tags st
        USING tags t, tag_groups tg
        WHERE st.tag_id = t.id AND t.group_id = tg.id AND tg.code = 'professions'
        """
    )
