import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class StoryRequest(Base):
    # заявка пользовательницы на героиню официальной истории:
    # писательницы просматривают, берут в работу и указывают авторство идеи
    __tablename__ = "story_requests"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created_by: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    heroine_name: Mapped[str] = mapped_column(sa.String(200))
    profession_tag_id: Mapped[int | None] = mapped_column(
        sa.ForeignKey("tags.id"), nullable=True
    )
    age_tag_id: Mapped[int | None] = mapped_column(sa.ForeignKey("tags.id"), nullable=True)
    country_tag_id: Mapped[int | None] = mapped_column(
        sa.ForeignKey("tags.id"), nullable=True
    )
    # одно сомнение по желанию: то, из-за которого читательница может сомневаться
    obstacle_tag_id: Mapped[int | None] = mapped_column(
        sa.ForeignKey("tags.id"), nullable=True
    )
    note: Mapped[str | None] = mapped_column(sa.String(1000))
    # open — открыта, written — по ней написана история
    status: Mapped[str] = mapped_column(
        sa.String(20), server_default="open", index=True
    )
    # история, написанная по заявке: для связи авторств
    story_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("stories.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()
    )
