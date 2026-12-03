"""Módulo de leitura de PDFs com detecção automática de fallback para OCR.

Tenta primeiro extrair texto nativo via PyMuPDF (mais rápido e preciso).
Quando a página não possui texto selecionável (ex.: PDF escaneado), renderiza
a página como imagem e aplica OCR via Tesseract (pytesseract).
"""

from dataclasses import dataclass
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
    method: str  # "native", "ocr", "hybrid" ou "ocr_unavailable"
    page_count: int
    warning: Optional[str] = None


def _ocr_page(page: pymupdf.Page, dpi: int = 300, lang: str = "por+eng") -> str:
    """Converte uma página do PDF em imagem e executa OCR com Tesseract."""
    pixmap = page.get_pixmap(dpi=dpi)
    mode = "RGBA" if pixmap.alpha else "RGB"
    image = Image.frombytes(mode, (pixmap.width, pixmap.height), pixmap.samples)
    try:
        return pytesseract.image_to_string(image, lang=lang).strip()
    except pytesseract.TesseractError:
        # Fallback para idioma padrão (eng) caso o pacote 'por' não esteja instalado
        return pytesseract.image_to_string(image).strip()


def extract_text_from_pdf(
    pdf_path: Path,
    min_native_chars: int = 20,
    ocr_lang: str = "por+eng",
) -> PDFReadResult:
    """Extrai o texto de um PDF, acionando OCR automaticamente quando necessário."""
    pdf_path = Path(pdf_path)
    extracted_pages: list[str] = []
    used_native = False
    used_ocr = False
    warning: Optional[str] = None

    with pymupdf.open(pdf_path) as document:
        page_count = len(document)

        for page in document:
            native_text = page.get_text("text").strip()

            if len(native_text) >= min_native_chars:
                extracted_pages.append(native_text)
                used_native = True
            else:
                try:
                    ocr_text = _ocr_page(page, lang=ocr_lang)
                    extracted_pages.append(ocr_text)
                    used_ocr = True
                except pytesseract.TesseractNotFoundError:
                    warning = (
                        "PDF parece escaneado, mas o binário do Tesseract OCR não foi "
                        "encontrado no PATH do sistema."
                    )

    if used_native and used_ocr:
        method = "hybrid"
    elif used_ocr:
        method = "ocr"
    elif used_native:
        method = "native"
    else:
        method = "ocr_unavailable"

    full_text = "\n\n".join(part for part in extracted_pages if part).strip()
    return PDFReadResult(
        filename=pdf_path.name,
        text=full_text,
        method=method,
        page_count=page_count,
        warning=warning,
    )
