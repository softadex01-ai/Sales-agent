"""Safe file upload validation and text extraction."""
import io
import os
import re
import uuid
import zipfile

from fastapi import HTTPException, UploadFile
from pypdf import PdfReader

from . import config

ALLOWED_EXTENSIONS = {".pdf", ".txt", ".docx"}
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_EXECUTABLE_SIGS = (b"MZ", b"\x7fELF", b"#!/", b"\xca\xfe\xba\xbe")


def strip_control_chars(text: str) -> str:
    """Remove non-printable control characters while preserving whitespace."""
    return _CONTROL_CHARS_RE.sub("", text)


def _check_signature(ext: str, data: bytes) -> None:
    if not data:
        raise HTTPException(status_code=415, detail="Empty or unsupported file")
    for sig in _EXECUTABLE_SIGS:
        if data.startswith(sig):
            raise HTTPException(status_code=415, detail="Unsupported file type")
    if ext == ".pdf":
        if not data.startswith(b"%PDF"):
            raise HTTPException(status_code=415, detail="Invalid PDF signature")
    elif ext == ".docx":
        if not data.startswith(b"PK\x03\x04"):
            raise HTTPException(status_code=415, detail="Invalid DOCX signature")
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                if "word/document.xml" not in zf.namelist():
                    raise HTTPException(status_code=415, detail="Invalid DOCX archive")
        except zipfile.BadZipFile:
            raise HTTPException(status_code=415, detail="Corrupted DOCX file")
    elif ext == ".txt":
        if b"\x00" in data[:8192]:
            raise HTTPException(status_code=415, detail="Binary content not allowed in TXT")
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            raise HTTPException(status_code=415, detail="TXT file must be valid UTF-8")


def _extract_pdf(path: str) -> str:
    try:
        reader = PdfReader(path)
    except Exception:
        raise HTTPException(status_code=415, detail="Invalid or unreadable PDF file")
    if len(reader.pages) > config.MAX_PDF_PAGES:
        raise HTTPException(
            status_code=400,
            detail=f"PDF exceeds maximum page limit of {config.MAX_PDF_PAGES}",
        )
    parts = [(p.extract_text() or "") for p in reader.pages]
    return "\n".join(parts)


def _extract_docx(path: str) -> str:
    try:
        import docx
        document = docx.Document(path)
        return "\n".join(p.text for p in document.paragraphs)
    except Exception:
        raise HTTPException(status_code=415, detail="Invalid or unreadable DOCX file")


def validate_and_extract(file: UploadFile) -> tuple[str, str]:
    """Validate uploaded file, store temporarily under a random name, extract text, and clean up.

    Returns (extracted_text, random_stored_name).
    """
    filename = file.filename or ""
    _, ext = os.path.splitext(filename.lower())
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Unsupported file type")

    raw = file.file.read(config.MAX_UPLOAD_BYTES + 1)
    if len(raw) > config.MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Uploaded file exceeds size limit")

    _check_signature(ext, raw)

    os.makedirs(config.UPLOAD_DIR, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{ext}"
    stored_path = os.path.join(config.UPLOAD_DIR, stored_name)
    try:
        with open(stored_path, "wb") as out:
            out.write(raw)
        if ext == ".pdf":
            text = _extract_pdf(stored_path)
        elif ext == ".docx":
            text = _extract_docx(stored_path)
        else:
            text = raw.decode("utf-8")
    finally:
        if os.path.exists(stored_path):
            try:
                os.remove(stored_path)
            except OSError:
                pass

    text = strip_control_chars(text)
    if len(text) > config.MAX_TEXT_CHARS:
        raise HTTPException(
            status_code=400,
            detail=f"Extracted text exceeds maximum limit of {config.MAX_TEXT_CHARS} characters",
        )
    return text, stored_name
