"""Photo validation and structured extraction (serial stickers, error codes, receipts)."""
import os
import tempfile
from typing import Callable, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

MAX_IMAGE_BYTES = 5 * 1024 * 1024
MIN_CONFIDENCE = 0.6


class PhotoResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    kind: Literal["serial_sticker", "error_code_display", "receipt", "product_photo", "other"] = "other"
    visible_text: str = Field(default="", max_length=2000)
    serial: str = Field(default="", max_length=128)
    model: str = Field(default="", max_length=128)
    error_code: str = Field(default="", max_length=64)
    receipt_date: str = Field(default="", max_length=32)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


def check_image_type(data: bytes) -> str:
    """Validate image magic bytes (JPEG, PNG, WEBP only) and size <= 5 MB."""
    if not data or len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds 5 MB limit or is empty")
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"RIFF") and len(data) > 12 and data[8:12] == b"WEBP":
        return "image/webp"
    raise HTTPException(status_code=415, detail="Only JPEG, PNG, or WEBP images are allowed")


def analyze_photo(data: bytes, vision_fn: Callable[[str, str], dict] | None = None) -> dict:
    """Validate image, save to temporary file, run vision extractor, and always delete the temp file."""
    mime = check_image_type(data)
    fd, tmp_path = tempfile.mkstemp(prefix="img_", suffix=".bin")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        if vision_fn is None:
            raw = {"kind": "other", "confidence": 0.0}
        else:
            raw = vision_fn(tmp_path, mime)
        parsed = PhotoResult.model_validate(raw)
        result = parsed.model_dump()
        result["needs_resend"] = parsed.confidence < MIN_CONFIDENCE
        return result
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
