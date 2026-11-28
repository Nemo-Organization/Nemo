"""Server-side validation of uploaded evidence images.

Validates byte size, declared MIME type, actual decoded format (PNG/JPEG/WebP only), and pixel
dimensions against decompression bombs before any storage write or model invocation.
"""

from __future__ import annotations

import hashlib
import zlib
from dataclasses import dataclass
from io import BytesIO

from PIL import Image, UnidentifiedImageError

from app.errors import ApplicationError

MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_IMAGE_PIXELS = 16_000_000
ALLOWED_MIME: dict[str, str] = {
    "image/png": "PNG",
    "image/jpeg": "JPEG",
    "image/webp": "WEBP",
}
FORMAT_TO_MIME: dict[str, str] = {fmt: mime for mime, fmt in ALLOWED_MIME.items()}
MIME_TO_EXT: dict[str, str] = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/webp": "webp",
}


@dataclass(frozen=True, slots=True)
class ValidatedImage:
    content: bytes
    mime: str
    width: int
    height: int
    sha256: str


def _invalid_image(message: str) -> ApplicationError:
    return ApplicationError(422, "VALIDATION_ERROR", message)


def validate_image_upload(
    content: bytes,
    declared_mime: str | None,
    *,
    max_bytes: int = MAX_IMAGE_BYTES,
    max_pixels: int = MAX_IMAGE_PIXELS,
) -> ValidatedImage:
    """Validate uploaded bytes and decode the full image payload safely."""
    if not content:
        raise _invalid_image("Uploaded image is empty.")
    if len(content) > max_bytes:
        raise _invalid_image("Uploaded image exceeds the maximum allowed size.")

    normalized_declared: str | None = None
    if declared_mime is not None and declared_mime.strip():
        normalized_declared = declared_mime.split(";", 1)[0].strip().lower()
        if normalized_declared not in ALLOWED_MIME:
            raise _invalid_image("Image must be PNG, JPEG or WebP.")

    try:
        with Image.open(BytesIO(content)) as probe:
            fmt = (probe.format or "").upper()
            width, height = probe.size
            if fmt not in FORMAT_TO_MIME:
                raise _invalid_image("Image must be PNG, JPEG or WebP.")
            if width <= 0 or height <= 0 or (width * height) > max_pixels:
                raise _invalid_image("Image dimensions are invalid or too large.")
            probe.verify()
        # Re-open and decode pixel data so truncated or corrupted payloads fail here.
        with Image.open(BytesIO(content)) as decoded:
            decoded.load()
    except ApplicationError:
        raise
    except (
        Image.DecompressionBombError,
        UnidentifiedImageError,
        OSError,
        ValueError,
        SyntaxError,
        EOFError,
        zlib.error,
        RuntimeError,
    ):
        raise _invalid_image("Uploaded file is not a valid PNG, JPEG or WebP image.") from None

    canonical_mime = FORMAT_TO_MIME[fmt]
    if normalized_declared is not None and normalized_declared != canonical_mime:
        raise _invalid_image("Image content does not match the declared media type.")

    return ValidatedImage(
        content=content,
        mime=canonical_mime,
        width=width,
        height=height,
        sha256=hashlib.sha256(content).hexdigest(),
    )
