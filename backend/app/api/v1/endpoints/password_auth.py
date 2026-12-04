from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.security import SESSION_COOKIE, session_cookie_params
from app.rate_limit import limiter
from app.services import auth as auth_service
from app.services import consents as consents_service
from app.services import password_auth

router = APIRouter(prefix="/auth", tags=["auth"])

# версии документов, которые подтверждает новая пользовательница
REQUIRED_CONSENT_VERSION = "2026-12-04"


class RegisterIn(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=128)
    display_name: str | None = Field(default=None, max_length=100)
    # подтверждения: без всех трёх регистрация невозможна
    accept_terms: bool
    accept_pd: bool
    accept_age: bool


class LoginIn(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=128)


@router.post("/register", status_code=201)
@limiter.limit("5/hour")
async def register(
    request: Request,
    body: RegisterIn,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    # вход по почте и паролю: наша собственная система авторизации
    if not (body.accept_terms and body.accept_pd and body.accept_age):
        raise HTTPException(
            status_code=400,
            detail="нужно принять все условия для регистрации",
        )

    user = await password_auth.register(db, body.email, body.password, body.display_name)

    # фиксируем принятые документы в журнале согласий
    await consents_service.record(db, user.id, consents_service.KIND_TERMS, REQUIRED_CONSENT_VERSION)
    await consents_service.record(db, user.id, consents_service.KIND_PD, REQUIRED_CONSENT_VERSION)

    token = await auth_service.create_session(db, user.id, request.headers.get("user-agent"))
    await db.commit()

    # без онбординги сразу на анкету, как у входа через google
    response = Response(status_code=201)
    response.set_cookie(SESSION_COOKIE, token, **session_cookie_params())
    return response


@router.post("/login", status_code=204)
@limiter.limit("10/minute")
async def login(
    request: Request,
    body: LoginIn,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    user = await password_auth.login(db, body.email, body.password)

    token = await auth_service.create_session(db, user.id, request.headers.get("user-agent"))
    await db.commit()

    response = Response(status_code=204)
    response.set_cookie(SESSION_COOKIE, token, **session_cookie_params())
    return response
