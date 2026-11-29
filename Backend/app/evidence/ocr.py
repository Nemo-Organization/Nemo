"""Bounded in-memory Vietnamese OCR extraction with adaptive dark-mode retry and safe fallback.

OCR output is always treated as untrusted user data (never promoted to system instructions).
Failures, timeouts, missing binaries/languages, or unreadable images gracefully fall back to
multimodal vision-only analysis without failing the customer request.
"""

from __future__ import annotations

import io
import subprocess
import time
import unicodedata
from dataclasses import dataclass
from typing import Literal, Protocol

from PIL import Image, ImageOps, ImageStat

from app.evidence.validation import MAX_IMAGE_PIXELS
from app.settings import Settings

MAX_OCR_DIMENSION = 2_400
UPSCALE_THRESHOLD = 1_600
MAX_OCR_CHARS = 12_000
MIN_READABLE_CHARS = 10
DARK_MODE_LUMA_THRESHOLD = 115.0
SPARSE_SIGNAL_THRESHOLD = 15

OcrStatus = Literal[
    "SUCCEEDED",
    "DISABLED",
    "SKIPPED",
    "FALLBACK_UNAVAILABLE",
    "FALLBACK_TIMEOUT",
    "FALLBACK_EMPTY",
    "FALLBACK_ERROR",
]


@dataclass(frozen=True, slots=True)
class OcrResult:
    text: str | None
    status: OcrStatus
    elapsed_seconds: float = 0.0


class OcrExtractor(Protocol):
    def extract(self, image_bytes: bytes, *, remaining_seconds: float) -> OcrResult: ...


def _readable_char_count(text: str) -> int:
    return sum(1 for ch in text if ch.isalnum())


def _normalize_ocr_output(raw: str) -> str:
    cleaned = " ".join(unicodedata.normalize("NFC", raw).split())
    return cleaned[:MAX_OCR_CHARS]


def _prepare_grayscale(image_bytes: bytes) -> tuple[Image.Image, float]:
    """Decode safely within the 16M pixel cap, convert to grayscale, and bound dimensions."""
    prev_max = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    try:
        with Image.open(io.BytesIO(image_bytes)) as raw:
            raw.load()
            width, height = raw.size
            if width <= 0 or height <= 0 or (width * height) > MAX_IMAGE_PIXELS:
                raise ValueError("Image dimensions exceed permitted bounds.")
            gray = ImageOps.grayscale(raw)
            mean_luma = float(ImageStat.Stat(gray).mean[0])
            longest = max(width, height)
            if longest < UPSCALE_THRESHOLD:
                scale = min(2.0, MAX_OCR_DIMENSION / longest)
                new_size = (max(1, int(round(width * scale))), max(1, int(round(height * scale))))
                gray = gray.resize(new_size, Image.Resampling.LANCZOS)
            elif longest > MAX_OCR_DIMENSION:
                scale = MAX_OCR_DIMENSION / longest
                new_size = (max(1, int(round(width * scale))), max(1, int(round(height * scale))))
                gray = gray.resize(new_size, Image.Resampling.LANCZOS)
            return gray, mean_luma
    finally:
        Image.MAX_IMAGE_PIXELS = prev_max


def _encode_png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class DisabledOcrExtractor:
    """No-op OCR adapter used when `AI_OCR_ENABLED=false`."""

    def extract(self, image_bytes: bytes, *, remaining_seconds: float) -> OcrResult:
        return OcrResult(text=None, status="DISABLED", elapsed_seconds=0.0)


class TesseractOcrExtractor:
    """In-memory Tesseract CLI adapter (`stdin -> stdout`, no temporary files on disk)."""

    def __init__(
        self,
        *,
        lang: str = "vie",
        timeout_seconds: float = 3.0,
        tessdata_dir: str | None = None,
        binary: str = "tesseract",
    ) -> None:
        self._lang = lang
        self._timeout_seconds = timeout_seconds
        self._tessdata_dir = tessdata_dir
        self._binary = binary

    def _run_tesseract(self, png_bytes: bytes, *, timeout: float) -> str:
        cmd = [self._binary, "stdin", "stdout"]
        if self._tessdata_dir:
            cmd.extend(["--tessdata-dir", self._tessdata_dir])
        cmd.extend(["-l", self._lang, "--psm", "6"])
        proc = subprocess.run(
            cmd,
            input=png_bytes,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=max(0.05, timeout),
            check=True,
        )
        return _normalize_ocr_output(proc.stdout.decode("utf-8", errors="ignore"))

    def extract(self, image_bytes: bytes, *, remaining_seconds: float) -> OcrResult:
        started = time.monotonic()
        budget = min(self._timeout_seconds, remaining_seconds)
        if budget <= 0.1:
            return OcrResult(text=None, status="FALLBACK_TIMEOUT", elapsed_seconds=0.0)

        try:
            gray, mean_luma = _prepare_grayscale(image_bytes)
        except Exception:
            return OcrResult(
                text=None, status="FALLBACK_ERROR", elapsed_seconds=time.monotonic() - started
            )

        try:
            primary_text = self._run_tesseract(
                _encode_png(gray), timeout=max(0.05, budget - (time.monotonic() - started))
            )
            best_text = primary_text
            best_score = _readable_char_count(primary_text)

            # Adaptive second pass ONLY for pure dark-mode screenshots where pass 1 yielded
            # sparse text; mixed dark-background / light-bubble screenshots succeed on pass 1
            # without risking inversion damage.
            time_left = budget - (time.monotonic() - started)
            if (
                best_score < SPARSE_SIGNAL_THRESHOLD
                and mean_luma < DARK_MODE_LUMA_THRESHOLD
                and time_left >= 0.8
            ):
                inverted_text = self._run_tesseract(
                    _encode_png(ImageOps.invert(gray)), timeout=time_left
                )
                if _readable_char_count(inverted_text) > best_score:
                    best_text = inverted_text
                    best_score = _readable_char_count(inverted_text)
        except FileNotFoundError:
            return OcrResult(
                text=None,
                status="FALLBACK_UNAVAILABLE",
                elapsed_seconds=time.monotonic() - started,
            )
        except subprocess.TimeoutExpired:
            return OcrResult(
                text=None,
                status="FALLBACK_TIMEOUT",
                elapsed_seconds=time.monotonic() - started,
            )
        except subprocess.CalledProcessError:
            return OcrResult(
                text=None,
                status="FALLBACK_UNAVAILABLE",
                elapsed_seconds=time.monotonic() - started,
            )
        except Exception:
            return OcrResult(
                text=None,
                status="FALLBACK_ERROR",
                elapsed_seconds=time.monotonic() - started,
            )

        elapsed = time.monotonic() - started
        if best_score < MIN_READABLE_CHARS:
            return OcrResult(text=None, status="FALLBACK_EMPTY", elapsed_seconds=elapsed)
        return OcrResult(text=best_text, status="SUCCEEDED", elapsed_seconds=elapsed)


def build_ocr_extractor(settings: Settings) -> OcrExtractor:
    if not settings.ai_ocr_enabled:
        return DisabledOcrExtractor()
    return TesseractOcrExtractor(
        lang=settings.ai_ocr_lang,
        timeout_seconds=settings.ai_ocr_timeout_seconds,
        tessdata_dir=settings.ai_ocr_tessdata_dir,
    )
