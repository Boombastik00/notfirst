import io

import pytest
from PIL import Image

pytestmark = pytest.mark.asyncio


async def _login(api_client, fake_google, sub, email):
    fake_google(sub=sub, email=email)
    resp = await api_client.get("/api/v1/auth/google/callback")
    assert resp.status_code == 302


def _jpg_bytes(color=(200, 30, 30)) -> bytes:
    img = Image.new("RGB", (300, 200), color)
    buf = io.BytesIO()
    img.save(buf, "JPEG")
    return buf.getvalue()


def _png_bytes() -> bytes:
    img = Image.new("RGB", (100, 100), (30, 200, 30))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


async def test_avatar_requires_auth(api_client):
    resp = await api_client.put("/api/v1/profile/avatar", files={"file": ("a.jpg", _jpg_bytes(), "image/jpeg")})
    assert resp.status_code == 401


async def test_avatar_upload_and_crop(api_client, fake_google):
    await _login(api_client, fake_google, "sub-ava-1", "ava1@example.com")

    # горизонтальная картинка 300x200 → квадрат 256x256
    resp = await api_client.put(
        "/api/v1/profile/avatar",
        files={"file": ("photo.jpg", _jpg_bytes(), "image/jpeg")},
    )
    assert resp.status_code == 200
    url = resp.json()["avatar_url"]
    assert url.startswith("/api/v1/uploads/avatars/")

    # профиль видит ссылку
    profile = (await api_client.get("/api/v1/profile")).json()
    assert profile["avatar_url"] == url

    # файл раздаётся и это действительно квадрат
    img_resp = await api_client.get(url)
    assert img_resp.status_code == 200
    assert img_resp.headers["content-type"].startswith("image/")
    served = Image.open(io.BytesIO(img_resp.content))
    assert served.size == (256, 256)

    # повторная загрузка заменяет: старый файл пропадает
    resp2 = await api_client.put(
        "/api/v1/profile/avatar",
        files={"file": ("photo2.png", _png_bytes(), "image/png")},
    )
    url2 = resp2.json()["avatar_url"]
    assert url2 != url
    assert (await api_client.get(url)).status_code == 404
    assert (await api_client.get(url2)).status_code == 200


async def test_avatar_rejects_not_image(api_client, fake_google):
    await _login(api_client, fake_google, "sub-ava-2", "ava2@example.com")

    # текст с честным mime-заголовком картинки
    resp = await api_client.put(
        "/api/v1/profile/avatar",
        files={"file": ("evil.jpg", b"#!/bin/sh\necho hacked", "image/jpeg")},
    )
    assert resp.status_code == 400

    # правильный mime не из списка
    resp = await api_client.put(
        "/api/v1/profile/avatar",
        files={"file": ("doc.pdf", b"%PDF-1.4", "application/pdf")},
    )
    assert resp.status_code == 400

    # путь наружу в имени не проходит: режет и валидация, и ханипот
    for bad in ("/api/v1/uploads/avatars/..%2F..%2Fetc%2Fpasswd", "/api/v1/uploads/avatars/../../etc/passwd"):
        code = (await api_client.get(bad)).status_code
        assert code in (403, 404, 422), f"{bad} прошёл с {code}"


async def test_avatar_delete(api_client, fake_google):
    await _login(api_client, fake_google, "sub-ava-3", "ava3@example.com")
    resp = await api_client.put(
        "/api/v1/profile/avatar",
        files={"file": ("a.jpg", _jpg_bytes(), "image/jpeg")},
    )
    url = resp.json()["avatar_url"]

    assert (await api_client.delete("/api/v1/profile/avatar")).status_code == 204
    profile = (await api_client.get("/api/v1/profile")).json()
    assert profile["avatar_url"] is None
    # файл стёрт
    assert (await api_client.get(url)).status_code == 404
    # повторное удаление безвредно
    assert (await api_client.delete("/api/v1/profile/avatar")).status_code == 204
