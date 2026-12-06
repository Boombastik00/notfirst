from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Path, Request, Response, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import STAFF_ROLES, get_current_user
from app.core.db import get_db
from app.models import User
from app.rate_limit import limiter
from app.schemas.comment import CommentListOut, CommentOut
from app.services import comments as comments_service
from app.services import photos as photos_service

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
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    text: Annotated[str, Form(max_length=2000)] = "",
    parent_id: Annotated[UUID | None, Form()] = None,
    photo: Annotated[UploadFile | None, File()] = None,
) -> CommentOut:
    # постмодерация: комментарий виден сразу, модерация удаляет на месте
    photo_url = None
    if photo is not None and photo.filename:
        photo_url = await photos_service.save_photo(photo)
    try:
        data = await comments_service.add_comment(
            db, user.id, slug, text, parent_id, photo_url
        )
    except Exception:
        # комментарий не создался: фото не должно оставаться сиротой
        if photo_url:
            photos_service.delete_photo_file(photo_url)
        raise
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
