"""
OCR & text extraction service.

Strategy:
- Images (.png/.jpg/.jpeg/.tiff/.bmp) -> Tesseract OCR directly.
- PDFs -> try native text extraction first (fast, exact, works for text-based PDFs).
  If that yields little/no text (i.e. it's a scanned/image-only PDF), fall back to
  rendering each page as an image and running Tesseract OCR on it.
"""

from pathlib import Path

import pytesseract
from PIL import Image
from pypdf import PdfReader
from pdf2image import convert_from_path

IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "tiff", "bmp", "gif"}

# Below this many characters of native-extracted text per page (on average),
# we assume the PDF is scanned and fall back to OCR.
MIN_CHARS_PER_PAGE_THRESHOLD = 20


def extract_text_from_image(file_path: str) -> str:
    """Run Tesseract OCR on a single image file."""
    image = Image.open(file_path)
    text = pytesseract.image_to_string(image)
    return text.strip()


def _extract_native_pdf_text(file_path: str) -> str:
    reader = PdfReader(file_path)
    pages_text = []
    for page in reader.pages:
        pages_text.append(page.extract_text() or "")
    return "\n\n".join(pages_text), len(reader.pages)


def _extract_pdf_via_ocr(file_path: str) -> str:
    images = convert_from_path(file_path)
    pages_text = []
    for img in images:
        pages_text.append(pytesseract.image_to_string(img))
    return "\n\n".join(pages_text)


def extract_text_from_pdf(file_path: str) -> str:
    """
    Extract text from a PDF, preferring native extraction and falling back to OCR
    for scanned/image-only PDFs.
    """
    native_text, num_pages = _extract_native_pdf_text(file_path)

    avg_chars_per_page = len(native_text.strip()) / max(num_pages, 1)
    if avg_chars_per_page < MIN_CHARS_PER_PAGE_THRESHOLD:
        # Likely a scanned PDF with little/no embedded text layer -> OCR it.
        ocr_text = _extract_pdf_via_ocr(file_path)
        return ocr_text.strip()

    return native_text.strip()


def extract_text(file_path: str) -> str:
    """Dispatch to the right extractor based on file extension."""
    ext = Path(file_path).suffix.lower().lstrip(".")

    if ext == "pdf":
        return extract_text_from_pdf(file_path)
    elif ext in IMAGE_EXTENSIONS:
        return extract_text_from_image(file_path)
    else:
        raise ValueError(
            f"Unsupported file type for OCR/extraction: .{ext}. "
            f"Supported: .pdf, {', '.join('.' + e for e in sorted(IMAGE_EXTENSIONS))}"
        )
