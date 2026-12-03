"""Bounded image normalization; new uploads persist in the database.

Legacy disk files can still be served/backfilled. New uploads do not depend on
Render's ephemeral filesystem. EXIF/GPS metadata is stripped on upload.
"""
from __future__ import annotations

import io
import struct
import uuid
import warnings
from pathlib import Path

from fastapi import UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import get_settings
from app.core.errors import AppError

MAX_PIXELS = 20_000_000
MAX_DIMENSION = 2400
TYPES = {"JPEG": ("jpg", "image/jpeg"), "PNG": ("png", "image/png"), "WEBP": ("webp", "image/webp")}


def normalize_image(data: bytes) -> tuple[bytes, str, str]:
    """Decode the complete image, constrain dimensions, strip metadata, re-encode."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as source:
                if source.format not in TYPES:
                    raise AppError(415, "unsupported_media_type", "Only JPEG, PNG or WebP images are allowed")
                if source.width * source.height > MAX_PIXELS:
                    raise AppError(413, "payload_too_large", "Images must be 20 megapixels or smaller")
                fmt = source.format
                source.verify()
            with Image.open(io.BytesIO(data)) as source:
                source.load()
                oriented = ImageOps.exif_transpose(source)
                mode = "RGBA" if fmt != "JPEG" and ("A" in oriented.getbands() or "transparency" in oriented.info) else "RGB"
                clean = Image.new(mode, oriented.size)
                clean.paste(oriented.convert(mode))
                clean.thumbnail((MAX_DIMENSION, MAX_DIMENSION))
                output = io.BytesIO()
                options = {"quality": 85} if fmt in {"JPEG", "WEBP"} else {"optimize": True}
                clean.save(output, format=fmt, **options)
                ext, ctype = TYPES[fmt]
                return output.getvalue(), ext, ctype
    except AppError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise AppError(413, "payload_too_large", "Image dimensions are too large") from None
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, EOFError, struct.error):
        raise AppError(415, "unsupported_media_type", "The file is not a complete, supported image") from None


async def prepare_property_image(property_id: uuid.UUID, upload: UploadFile) -> tuple[str, str, bytes]:
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = await upload.read(limit + 1)
    if len(data) > limit:
        raise AppError(413, "payload_too_large", f"Images must be {get_settings().max_upload_mb} MB or smaller")
    if not data:
        raise AppError(422, "validation_error", "The uploaded file is empty")
    from starlette.concurrency import run_in_threadpool
    data, ext, ctype = await run_in_threadpool(normalize_image, data)
    if len(data) > limit:
        raise AppError(413, "payload_too_large", "The processed image exceeds the size limit")
    return f"properties/{property_id}/{uuid.uuid4().hex}.{ext}", ctype, data


def legacy_path(rel_path: str) -> Path | None:
    root = (Path(get_settings().storage_dir) / "properties").resolve()
    candidate = (Path(get_settings().storage_dir) / rel_path).resolve()
    if root not in candidate.parents:
        return None
    return candidate if candidate.is_file() else None


def delete_file(rel_path: str) -> None:
    path = legacy_path(rel_path)
    if path:
        path.unlink(missing_ok=True)
