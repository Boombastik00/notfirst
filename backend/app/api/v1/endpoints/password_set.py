from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.db import get_db
from app.models import AuthIdentity, User
from app.rate_limit import limiter
from app.services import auth as auth_service
from app.services import password_auth

router = APIRouter(prefix="/auth", tags=["auth"])


class SetPasswordIn(BaseModel):
    # установка пароля google-аккаунту или смена существующего
    new_password: str = Field(max_length=128)
    current_password: str | None = Field(default=None, max_length=128)


@router.get("/password/status")
async def password_status(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    # есть ли у аккаунта пароль (для интерфейса профиля)
    identities = (
        await db.execute(select(AuthIdentity).where(AuthIdentity.user_id == user.id))
    ).scalars().all()
    local = next((i for i in identities if i.provider == password_auth.LOCAL_PROVIDER), None)
    return {
        "has_password": local is not None and local.password_hash is not None,
        "has_google": any(i.provider == auth_service.GOOGLE_PROVIDER for i in identities),
        "email": local.email if local else (identities[0].email if identities else None),
    }


@router.put("/password", status_code=204)
@limiter.limit("10/hour")
async def set_password(
    request: Request,
    body: SetPasswordIn,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    password_auth._validate_password(body.new_password)

    identities = (
        await db.execute(select(AuthIdentity).where(AuthIdentity.user_id == user.id))
    ).scalars().all()
    local = next((i for i in identities if i.provider == password_auth.LOCAL_PROVIDER), None)

    if local is not None and local.password_hash is not None:
        # смена существующего пароля: требуем текущий
        if not body.current_password:
            raise HTTPException(status_code=400, detail="укажите текущий пароль")
        from argon2.exceptions import VerifyMismatchError

        try:
            password_auth._hasher.verify(local.password_hash, body.current_password)
        except VerifyMismatchError:
            raise HTTPException(status_code=401, detail="текущий пароль неверен") from None
        local.password_hash = password_auth._hasher.hash(body.new_password)
        db.add(local)
    else:
        # установка пароля google-аккаунту: создаём local-identity с email от google
        google = next(
            (i for i in identities if i.provider == auth_service.GOOGLE_PROVIDER), None
        )
        email = (google.email if google else None) or (local.email if local else None)
        if not email:
            raise HTTPException(
                status_code=400, detail="не удалось определить адрес почты аккаунта"
            )
        if local is None:
            db.add(
                AuthIdentity(
                    user_id=user.id,
                    provider=password_auth.LOCAL_PROVIDER,
                    provider_sub=email.strip().lower(),
                    email=email.strip().lower(),
                    password_hash=password_auth._hasher.hash(body.new_password),
                )
            )
        else:
            local.password_hash = password_auth._hasher.hash(body.new_password)
            db.add(local)

    await db.commit()
    return Response(status_code=204)
