from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth,
    avatars,
    comments,
    discovery,
    favorites,
    health,
    notifications,
    onboarding,
    password_auth,
    password_set,
    profile,
    profiles,
    stories,
    story_requests,
    subscriptions,
    tags,
    thanks,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(tags.router)
# аватарки: раздача статики и загрузка
api_router.include_router(avatars.router)
api_router.include_router(auth.router)
# собственный вход по почте и паролю
api_router.include_router(password_auth.router)
# установка и смена пароля в профиле
api_router.include_router(password_set.router)
api_router.include_router(onboarding.router)
api_router.include_router(profile.router)
# discovery должен стоять раньше stories: иначе /stories/daily съестся как slug
api_router.include_router(discovery.router)
api_router.include_router(stories.router)
# /stories/{slug}/comments — два сегмента, с /stories/{slug} не конфликтует
api_router.include_router(comments.router)
api_router.include_router(favorites.router)
# «спасибо» за историю: свои пути, с /stories/{slug} и /profile не конфликтуют
api_router.include_router(thanks.router)
# заявки на героинь официальных историй
api_router.include_router(story_requests.router)
api_router.include_router(subscriptions.router)
api_router.include_router(notifications.router)
api_router.include_router(profiles.router)
