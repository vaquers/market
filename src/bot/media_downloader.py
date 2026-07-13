"""Download media from Telegram, normalize photos, store locally."""

import logging
from io import BytesIO
from pathlib import Path

from aiogram import Bot
from PIL import Image

from src.config import settings

logger = logging.getLogger(__name__)

SQUARE_SIZE = 1200


def _normalize_photo(raw_bytes: bytes) -> bytes:
    """Fit image into 1200x1200 white square, return WebP bytes."""
    img = Image.open(BytesIO(raw_bytes))
    img = img.convert("RGB")

    # Fit within square keeping aspect ratio
    img.thumbnail((SQUARE_SIZE, SQUARE_SIZE), Image.LANCZOS)

    # Paste centered on white canvas
    canvas = Image.new("RGB", (SQUARE_SIZE, SQUARE_SIZE), (255, 255, 255))
    x = (SQUARE_SIZE - img.width) // 2
    y = (SQUARE_SIZE - img.height) // 2
    canvas.paste(img, (x, y))

    out = BytesIO()
    canvas.save(out, format="WEBP", quality=85)
    return out.getvalue()


async def download_and_store(bot: Bot, file_id: str, device_id: str, order: int) -> str | None:
    """Download file from Telegram, normalize photos, store locally, return URL path."""
    try:
        file = await bot.get_file(file_id)
    except Exception as e:
        if "file is too big" in str(e).lower():
            logger.warning(f"File too big to download: {file_id}")
            return None
        logger.error(f"Failed to get file info: {e}")
        return None

    if not file.file_path:
        return None

    # Determine if photo or video
    orig_ext = Path(file.file_path).suffix.lower()
    is_video = orig_ext in (".mp4", ".mov", ".avi", ".mkv")

    # Local storage
    media_dir = Path(settings.local_media_path) / device_id
    media_dir.mkdir(parents=True, exist_ok=True)

    try:
        bio = BytesIO()
        await bot.download_file(file.file_path, destination=bio)
        raw = bio.getvalue()
    except Exception as e:
        logger.error(f"Failed to download file: {e}")
        return None

    if is_video:
        ext = orig_ext or ".mp4"
        local_path = media_dir / f"{order}{ext}"
        local_path.write_bytes(raw)
    else:
        # Normalize photo to 1200x1200 white square WebP
        try:
            normalized = _normalize_photo(raw)
            local_path = media_dir / f"{order}.webp"
            local_path.write_bytes(normalized)
        except Exception as e:
            logger.error(f"Failed to normalize image, saving raw: {e}")
            local_path = media_dir / f"{order}{orig_ext or '.jpg'}"
            local_path.write_bytes(raw)

    return f"/media/{device_id}/{local_path.name}"
