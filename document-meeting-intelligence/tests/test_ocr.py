import pytest

from app.services.ocr_service import extract_text


def test_extract_text_unsupported_extension_raises():
    with pytest.raises(ValueError):
        extract_text("some_file.xyz")


def test_extract_text_routes_by_extension(monkeypatch):
    calls = {}

    def fake_pdf_extract(path):
        calls["pdf"] = path
        return "pdf text"

    def fake_image_extract(path):
        calls["image"] = path
        return "image text"

    monkeypatch.setattr(
        "app.services.ocr_service.extract_text_from_pdf", fake_pdf_extract
    )
    monkeypatch.setattr(
        "app.services.ocr_service.extract_text_from_image", fake_image_extract
    )

    assert extract_text("document.pdf") == "pdf text"
    assert calls["pdf"] == "document.pdf"

    assert extract_text("scan.PNG") == "image text"
    assert calls["image"] == "scan.PNG"
