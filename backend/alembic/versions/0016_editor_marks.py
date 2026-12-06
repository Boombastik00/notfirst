"""editor marks

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-06

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # цепочка редактуры: история проходит через руки редакторки
    # до модераторши, редакторка правит текст и оставляет заметку
    op.add_column(
        "stories",
        sa.Column("edited_by", sa.Uuid(), nullable=True),
    )
    op.add_column(
        "stories",
        sa.Column("editor_note", sa.String(length=1000), nullable=True),
    )
    op.create_foreign_key(
        op.f("fk_stories_edited_by_users"),
        "stories",
        "users",
        ["edited_by"],
        ["id"],
        ondelete="SET NULL",
    )
    # editing — черновик у редакторки, pending остаётся для модераторши
    op.execute("ALTER TYPE publication_status ADD VALUE IF NOT EXISTS 'editing'")


def downgrade() -> None:
    op.drop_constraint(op.f("fk_stories_edited_by_users"), "stories", type_="foreignkey")
    op.drop_column("stories", "editor_note")
    op.drop_column("stories", "edited_by")
    # значение enum не удаляем дешево в postgres — безопасно остаётся
