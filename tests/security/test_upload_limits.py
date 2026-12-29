"""Group 4: File upload type, signature, size, and PDF page limit enforcement."""
import io

from pypdf import PdfWriter

from app import config


def _make_pdf(pages: int) -> bytes:
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_upload_limits_and_magic_bytes(env, monkeypatch):
    client = env["client"]
    headers = {"X-API-Key": env["key_a"]}

    # Executable disguised as .pdf -> 415
    exe_bytes = b"MZ\x90\x00\x03\x00\x00\x00fake-executable"
    r_exe = client.post(
        "/kb/company-a",
        headers=headers,
        files={"file": ("manual.pdf", exe_bytes, "application/pdf")},
    )
    assert r_exe.status_code == 415

    # Wrong extension -> 415
    r_ext = client.post(
        "/kb/company-a",
        headers=headers,
        files={"file": ("script.py", b"print('hi')", "text/plain")},
    )
    assert r_ext.status_code == 415

    # Oversized upload -> 413
    monkeypatch.setattr(config, "MAX_UPLOAD_BYTES", 100)
    r_big = client.post(
        "/kb/company-a",
        headers=headers,
        files={"file": ("big.txt", b"a" * 200, "text/plain")},
    )
    assert r_big.status_code == 413
    monkeypatch.setattr(config, "MAX_UPLOAD_BYTES", 20 * 1024 * 1024)

    # PDF over page limit -> 400
    monkeypatch.setattr(config, "MAX_PDF_PAGES", 3)
    r_pages = client.post(
        "/kb/company-a",
        headers=headers,
        files={"file": ("long.pdf", _make_pdf(5), "application/pdf")},
    )
    assert r_pages.status_code == 400
    monkeypatch.setattr(config, "MAX_PDF_PAGES", 300)

    # Valid small PDF -> 200
    r_ok = client.post(
        "/kb/company-a",
        headers=headers,
        files={"file": ("valid.pdf", _make_pdf(2), "application/pdf")},
        data={"text": "Compressor warranty is 10 years."},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["chunks_added"] >= 1
