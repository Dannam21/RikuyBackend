"""Validación y saneamiento de imágenes, solo en memoria.

Se decodifica el Base64, se comprueba el formato real con Pillow, se aplica la orientación EXIF
y se reencoda a JPEG sin EXIF, ICC ni otros metadatos. Nada se escribe en disco.
"""

import base64
import binascii
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.errors import api_error

ALLOWED = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}
MAX_SIDE = 1600
MAX_PIXELS = 40_000_000


def decode(image_base64: str, max_bytes: int) -> bytes:
    if len(image_base64) > (max_bytes * 4) // 3 + 4:
        raise api_error(413, "image_too_large")
    try:
        data = base64.b64decode(image_base64, validate=True)
    except (binascii.Error, ValueError):
        raise api_error(415, "unsupported_media") from None
    if len(data) > max_bytes:
        raise api_error(413, "image_too_large")
    if not data:
        raise api_error(415, "unsupported_media")
    return data


def sanitize(data: bytes, mime_type: str) -> bytes:
    expected = ALLOWED.get(mime_type)
    if expected is None:
        raise api_error(415, "unsupported_media")
    try:
        with Image.open(BytesIO(data)) as probe:
            if probe.format != expected or probe.width * probe.height > MAX_PIXELS:
                raise api_error(415, "unsupported_media")
            probe.verify()
        with Image.open(BytesIO(data)) as image:
            image.load()
            upright = ImageOps.exif_transpose(image)
            clean = upright.convert("RGB")
            clean.thumbnail((MAX_SIDE, MAX_SIDE))
            output = BytesIO()
            clean.save(output, format="JPEG", quality=85, optimize=True)
            return output.getvalue()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError):
        raise api_error(415, "unsupported_media") from None
