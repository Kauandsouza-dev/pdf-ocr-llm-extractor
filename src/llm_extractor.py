"""Módulo de extração estruturada via Gemini API (Pydantic) e validação de campos."""

from datetime import datetime
import os
import re
from typing import Optional

from google import genai
from google.genai import types
from pydantic import BaseModel, Field


class ServiceReceipt(BaseModel):
    """Schema estruturado esperado para cada comprovante de prestação de serviço."""

    protocolo: Optional[str] = Field(
        default=None,
        description="Código identificador do protocolo do serviço (ex.: SRV-2026-0001).",
    )
    prestador: Optional[str] = Field(
        default=None,
        description="Nome da empresa prestadora do serviço.",
    )
    cliente: Optional[str] = Field(
        default=None,
        description="Nome da empresa ou pessoa cliente.",
    )
    data_emissao: Optional[str] = Field(
        default=None,
        description="Data de emissão no formato DD/MM/AAAA.",
    )
    categoria: Optional[str] = Field(
        default=None,
        description="Categoria do serviço prestado.",
    )
    valor: Optional[float] = Field(
        default=None,
        description="Valor total numérico em reais, sem símbolo de moeda (ex.: 1250.00).",
    )
    descricao: Optional[str] = Field(
        default=None,
        description="Descrição resumida do serviço executado.",
    )


REQUIRED_FIELDS = (
    "protocolo",
    "prestador",
    "cliente",
    "data_emissao",
    "categoria",
    "valor",
)

EXTRACTION_INSTRUCTIONS = (
    "Extraia os campos do comprovante de prestação de serviço.\n"
    "Regras:\n"
    "- Se um campo não existir no documento, retorne null (não invente valores).\n"
    "- Converta valores monetários brasileiros (ex.: R$ 1.250,50) para float (1250.50).\n"
    "- Mantenha a data de emissão no formato DD/MM/AAAA."
)


def validate_receipt(receipt: ServiceReceipt) -> list[str]:
    """Valida regras de negócio do registro extraído e retorna lista de divergências."""
    issues: list[str] = []

    for field_name in REQUIRED_FIELDS:
        value = getattr(receipt, field_name)
        if value is None or (isinstance(value, str) and not value.strip()):
            issues.append(f"Campo obrigatório ausente: '{field_name}'.")

    if receipt.valor is not None and receipt.valor <= 0:
        issues.append(f"Valor inválido ({receipt.valor}): deve ser maior que zero.")

    if receipt.data_emissao:
        try:
            datetime.strptime(receipt.data_emissao.strip(), "%d/%m/%Y")
        except ValueError:
            issues.append(
                f"Data de emissão fora do padrão DD/MM/AAAA: '{receipt.data_emissao}'."
            )

    return issues


def extract_with_gemini(
    raw_text: str = "",
    images_b64: Optional[list[str]] = None,
    model: Optional[str] = None,
) -> ServiceReceipt:
    """Envia texto e/ou imagens do PDF ao Gemini exigindo saída no schema Pydantic."""
    model_name = model or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    client = genai.Client(http_options=types.HttpOptions(timeout=30000))

    if images_b64:
        prompt_text = EXTRACTION_INSTRUCTIONS
        if raw_text:
            prompt_text += f"\n\nTEXTO COMPLEMENTAR:\n{raw_text}"
        interaction_input: str | list[dict] = [{"type": "text", "text": prompt_text}]
        for image_b64 in images_b64:
            interaction_input.append(
                {
                    "type": "image",
                    "data": image_b64,
                    "mime_type": "image/png",
                }
            )
    else:
        interaction_input = f"{EXTRACTION_INSTRUCTIONS}\n\nTEXTO DO DOCUMENTO:\n{raw_text}"

    interaction = client.interactions.create(
        model=model_name,
        input=interaction_input,
        store=False,
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": ServiceReceipt.model_json_schema(),
        },
    )

    if not interaction.output_text:
        raise RuntimeError("A API do Gemini retornou resposta vazia.")

    return ServiceReceipt.model_validate_json(interaction.output_text)


def _parse_brl_currency(raw_value: str) -> Optional[float]:
    """Converte string monetária brasileira (ex.: 'R$ 1.250,50') em float."""
    cleaned = re.sub(r"[^\d,\.]", "", raw_value).strip()
    if not cleaned:
        return None
    if "," in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def extract_with_mock(raw_text: str) -> ServiceReceipt:
    """Extrator determinístico offline (--mock) para testes sem chave de API."""

    def find_field(label: str) -> Optional[str]:
        match = re.search(rf"^{label}:\s*(.+)$", raw_text, flags=re.IGNORECASE | re.MULTILINE)
        return match.group(1).strip() if match else None

    raw_valor = find_field("Valor Total")
    return ServiceReceipt(
        protocolo=find_field("Protocolo"),
        prestador=find_field("Prestador"),
        cliente=find_field("Cliente"),
        data_emissao=find_field("Data de Emissao"),
        categoria=find_field("Categoria"),
        valor=_parse_brl_currency(raw_valor) if raw_valor else None,
        descricao=find_field("Descricao"),
    )
