from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import STAFF_ROLES, get_current_user
from app.core.db import get_db
from app.models import User
from app.rate_limit import limiter
from app.schemas.comment import CommentCreateIn, CommentListOut, CommentOut
from app.services import comments as comments_service

router = APIRouter(tags=["comments"])


@router.get("/stories/{slug}/comments", response_model=CommentListOut)
async def story_comments(
    slug: Annotated[str, Path(max_length=120)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CommentListOut:
    # чтение открыто всем, опубликованные истории только
    data = await comments_service.list_comments(db, slug)
    return CommentListOut(**data)


@router.post("/stories/{slug}/comments", response_model=CommentOut, status_code=201)
@limiter.limit("10/hour")
async def add_comment(
    request: Request,
    slug: Annotated[str, Path(max_length=120)],
    body: CommentCreateIn,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CommentOut:
    # постмодерация: комментарий виден сразу, модерация удаляет на месте
    data = await comments_service.add_comment(db, user.id, slug, body.text, body.parent_id)
    await db.commit()
    return CommentOut(**data)


@router.delete("/comments/{comment_id}", status_code=204)
@limiter.limit("60/minute")
async def remove_comment(
    request: Request,
    comment_id: Annotated[UUID, Path()],
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    # своя или staff: мягкое удаление
    await comments_service.delete_comment(db, user.id, comment_id, user.role in STAFF_ROLES)
    await db.commit()
    return Response(status_code=204)
