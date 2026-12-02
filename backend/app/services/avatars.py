import secrets
from io import BytesIO
from pathlib import Path

from fastapi import HTTPException, UploadFile
from PIL import Image

from app.core.config import get_settings

# аватарки живут на диске (в докере — том), отдаются статикой
MAX_AVATAR_BYTES = 5 * 1024 * 1024  # 5 МБ
ALLOWED_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


def _avatar_dir() -> Path:
    # читаем при каждом вызове: настройки могут быть переопределены в тестах
    return Path(get_settings().avatar_dir)


async def save_avatar(user_id: str, file: UploadFile) -> str:
    # защита от подмены: проверяем и заголовок, и реальное содержимое
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail="поддерживаются только jpg, png и webp",
        )

    data = await file.read()
    if len(data) > MAX_AVATAR_BYTES:
        raise HTTPException(status_code=400, detail="файл больше 5 МБ")
    if not data:
        raise HTTPException(status_code=400, detail="пустой файл")

    # декодируем как изображение: скрипт или текст с чужим mime отпадут здесь
    try:
        image = Image.open(BytesIO(data))
        image.verify()
    except Exception as exc:
        raise HTTPException(status_code=400, detail="это не изображение") from exc

    # пересжимаем в квадрат 256x256: и кружок красив, и вес мал
    try:
        image = Image.open(BytesIO(data))
        image = image.convert("RGB") if image.mode != "RGB" else image
        side = min(image.size)
        left = (image.width - side) // 2
        top = (image.height - side) // 2
        square = image.crop((left, top, left + side, top + side)).resize((256, 256))
        name = f"{user_id}-{secrets.token_hex(8)}.jpg"
        target_dir = _avatar_dir()
        target_dir.mkdir(parents=True, exist_ok=True)
        square.save(target_dir / name, "JPEG", quality=85)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail="не удалось обработать изображение") from exc

    # старые аватарки этой пользовательницы подчищаем
    for old in target_dir.glob(f"{user_id}-*.jpg"):
        if old.name != name:
            old.unlink(missing_ok=True)

    return f"/api/v1/uploads/avatars/{name}"
