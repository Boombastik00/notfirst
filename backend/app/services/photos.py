"""фотографии комментариев и историй: валидация, сохранение, раздача"""

import secrets
from io import BytesIO
from pathlib import Path

from fastapi import HTTPException, UploadFile
from PIL import Image

from app.core.config import get_settings

MAX_PHOTO_BYTES = 5 * 1024 * 1024  # 5 МБ
ALLOWED_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


def _photo_dir() -> Path:
    return Path(get_settings().avatar_dir).parent / "photos"


async def save_photo(file: UploadFile) -> str:
    """валидация + сжатие + сохранение; возвращает url фото"""
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=400, detail="поддерживаются только jpg, png и webp")

    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="пустой файл")
    if len(data) > MAX_PHOTO_BYTES:
        raise HTTPException(status_code=400, detail="файл больше 5 МБ")

    # двойная проверка: mime-заголовок и реальное декодирование
    try:
        image = Image.open(BytesIO(data))
        image.verify()
        image = Image.open(BytesIO(data))
        image = image.convert("RGB") if image.mode != "RGB" else image
    except Exception as exc:
        raise HTTPException(status_code=400, detail="это не изображение") from exc

    name = f"{secrets.token_hex(16)}.jpg"
    target_dir = _photo_dir()
    target_dir.mkdir(parents=True, exist_ok=True)

    try:
        # ограничиваем размеры: фото в комментарии не обязано быть гигантским
        image.thumbnail((1200, 1200))
        image.save(target_dir / name, "JPEG", quality=85)
    except Exception as exc:
        raise HTTPException(status_code=400, detail="не удалось обработать изображение") from exc

    return f"/api/v1/uploads/photos/{name}"


def delete_photo_file(url: str) -> None:
    """убираем файл с диска по url (молча: файла может уже не быть)"""
    try:
        name = url.rsplit("/", 1)[-1]
        # имя только из безопасных символов
        if not name or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-._" for c in name):
            return
        target = _photo_dir() / name
        if _photo_dir() in target.parents or target.parent == _photo_dir():
            target.unlink(missing_ok=True)
    except Exception:  # noqa: BLE001, S110 — очистка файла не должна ломать запрос
        pass
