import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Notification(Base):
    # журнал событий для владелицы аккаунта: что случилось пока её не было
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(sa.BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    # вид события: story_published, story_rejected, badge_granted, story_favorited
    # и заделы на будущие фичи: new_subscriber, comment_reply, comment_liked
    kind: Mapped[str] = mapped_column(sa.String(30))
    payload: Mapped[dict | None] = mapped_column(postgresql.JSONB())
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now()
    )
    read_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), index=True)
