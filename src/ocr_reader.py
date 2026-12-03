"""Módulo de leitura de PDFs com detecção automática de fallback para OCR/Vision.

Ordem de extração por página:
1. Texto nativo via PyMuPDF (mais rápido e preciso).
2. OCR local via Tesseract (pytesseract), se instalado no sistema.
3. Fallback multimodal (renderiza páginas como PNG base64 para o Gemini Vision),
   garantindo funcionamento mesmo em ambientes sem Tesseract instalado.
"""

import base64
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from typing import Optional

import pymupdf
from PIL import Image
import pytesseract


@dataclass
class PDFReadResult:
    """Resultado consolidado da leitura de um arquivo PDF."""

    filename: str
    text: str
    method: str  # "native", "ocr", "vision", "hybrid" ou "empty"
    page_count: int
    page_images_b64: list[str] = field(default_factory=list)
    warning: Optional[str] = None


def _render_page_image(page: pymupdf.Page, dpi: int = 250) -> Image.Image:
    """Renderiza uma página do PDF como objeto PIL.Image."""
    pixmap = page.get_pixmap(dpi=dpi)
    mode = "RGBA" if pixmap.alpha else "RGB"
    return Image.frombytes(mode, (pixmap.width, pixmap.height), pixmap.samples)


def _image_to_base64_png(image: Image.Image) -> str:
    """Converte uma imagem PIL para string PNG em base64."""
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def _ocr_image(image: Image.Image, lang: str = "por+eng") -> str:
    """Executa OCR com Tesseract na imagem fornecida."""
    try:
        return pytesseract.image_to_string(image, lang=lang).strip()
    except pytesseract.TesseractError:
        return pytesseract.image_to_string(image).strip()


def extract_text_from_pdf(
    pdf_path: Path,
    min_native_chars: int = 20,
    ocr_lang: str = "por+eng",
) -> PDFReadResult:
    """Extrai texto de um PDF ou gera imagens base64 para fallback multimodal."""
    pdf_path = Path(pdf_path)
    extracted_pages: list[str] = []
    vision_images: list[str] = []
    used_native = False
    used_ocr = False
    used_vision = False
    warning: Optional[str] = None

    with pymupdf.open(pdf_path) as document:
        page_count = len(document)

        for page in document:
            native_text = page.get_text("text").strip()

            if len(native_text) >= min_native_chars:
                extracted_pages.append(native_text)
                used_native = True
            else:
                page_image = _render_page_image(page)
                try:
                    ocr_text = _ocr_image(page_image, lang=ocr_lang)
                    extracted_pages.append(ocr_text)
                    used_ocr = True
                except pytesseract.TesseractNotFoundError:
                    vision_images.append(_image_to_base64_png(page_image))
                    used_vision = True
                    warning = (
                        "Tesseract OCR não encontrado no PATH; usando fallback "
                        "multimodal (Gemini Vision)."
                    )

    methods_used = sum([used_native, used_ocr, used_vision])
    if methods_used > 1:
        method = "hybrid"
    elif used_vision:
        method = "vision"
    elif used_ocr:
        method = "ocr"
    elif used_native:
        method = "native"
    else:
        method = "empty"

    full_text = "\n\n".join(part for part in extracted_pages if part).strip()
    return PDFReadResult(
        filename=pdf_path.name,
        text=full_text,
        method=method,
        page_count=page_count,
        page_images_b64=vision_images,
        warning=warning,
    )
