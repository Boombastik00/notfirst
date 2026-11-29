from datetime import datetime

from pydantic import BaseModel


class NotificationOut(BaseModel):
    id: int
    kind: str
    payload: dict | None = None
    created_at: datetime
    read_at: datetime | None = None


class NotificationsOut(BaseModel):
    items: list[NotificationOut]
    unread: int
