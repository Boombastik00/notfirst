"""story requests

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-06

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # заявки пользовательниц на героинь для официальных историй:
    # писательницы их видят и берут в работу
    op.create_table(
        "story_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("heroine_name", sa.String(length=200), nullable=False),
        sa.Column("profession_tag_id", sa.Integer(), nullable=True),
        sa.Column("age_tag_id", sa.Integer(), nullable=True),
        sa.Column("country_tag_id", sa.Integer(), nullable=True),
        sa.Column("obstacle_tag_id", sa.Integer(), nullable=True),
        sa.Column("note", sa.String(length=1000), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="open", nullable=False),
        sa.Column("story_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["country_tag_id"], ["tags.id"], name=op.f("fk_story_requests_country_tag_id_tags")),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="CASCADE", name=op.f("fk_story_requests_created_by_users")),
        sa.ForeignKeyConstraint(["obstacle_tag_id"], ["tags.id"], name=op.f("fk_story_requests_obstacle_tag_id_tags")),
        sa.ForeignKeyConstraint(["profession_tag_id"], ["tags.id"], name=op.f("fk_story_requests_profession_tag_id_tags")),
        sa.ForeignKeyConstraint(["age_tag_id"], ["tags.id"], name=op.f("fk_story_requests_age_tag_id_tags")),
        sa.ForeignKeyConstraint(["story_id"], ["stories.id"], ondelete="SET NULL", name=op.f("fk_story_requests_story_id_stories")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_story_requests")),
    )
    op.create_index(op.f("ix_story_requests_status"), "story_requests", ["status"])


def downgrade() -> None:
    op.drop_index(op.f("ix_story_requests_status"), table_name="story_requests")
    op.drop_table("story_requests")
