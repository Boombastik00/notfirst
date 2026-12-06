from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Request, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.db import get_db
from app.models import User
from app.models.user import UserProfile
from app.rate_limit import limiter
from app.services import avatars as avatars_service

router = APIRouter(tags=["avatars"])


def _avatar_dir() -> Path:
    # путь из настроек: в тестах переопределён
    return Path(get_settings().avatar_dir)


@router.put("/profile/avatar")
@limiter.limit("10/hour")
async def upload_avatar(
    request: Request,
    file: Annotated[UploadFile, File()],
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    # сохраняем картинку, кладём ссылку в профиль
    url = await avatars_service.save_avatar(str(user.id), file)
    profile = await db.get(UserProfile, user.id)
    if profile is None:
        profile = UserProfile(user_id=user.id)
        db.add(profile)
    profile.avatar_url = url
    await db.commit()
    return {"avatar_url": url}


@router.delete("/profile/avatar", status_code=204)
@limiter.limit("10/hour")
async def delete_avatar(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> Response:
    profile = await db.get(UserProfile, user.id)
    if profile is not None and profile.avatar_url:
        # стираем файл только если он наш локальный
        name = profile.avatar_url.rsplit("/", 1)[-1]
        target = _avatar_dir() / name
        if _avatar_dir() in target.parents and target.exists():
            target.unlink()
        profile.avatar_url = None
        await db.commit()
    return Response(status_code=204)


@router.get("/uploads/avatars/{name}", response_model=None)
async def get_avatar(name: str) -> FileResponse | Response:
    # имя только из безопасного алфавита: никаких путей наружу
    if not all(c.isalnum() or c in "-._" for c in name):
        return Response(status_code=404)
    avatar_dir = _avatar_dir()
    target = avatar_dir / name
    if avatar_dir not in target.parents or not target.is_file():
        return Response(status_code=404)
    # аватарки публичны: имена непредсказуемы, перебора нет
    return FileResponse(target, media_type="image/jpeg")


@router.get("/uploads/photos/{name}", response_model=None)
async def get_photo(name: str) -> FileResponse | Response:
    # раздача фото комментариев и историй, имя из безопасного алфавита
    if not all(c.isalnum() or c in "-._" for c in name):
        return Response(status_code=404)
    photo_dir = Path(get_settings().avatar_dir).parent / "photos"
    target = photo_dir / name
    if photo_dir not in target.parents or not target.is_file():
        return Response(status_code=404)
    return FileResponse(target, media_type="image/jpeg")
