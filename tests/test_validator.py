"""Testes unitários para validação de registros, leitura de PDF e exportação."""

import json
from pathlib import Path

import pandas as pd

from src.exporter import export_divergence_log, export_to_excel
from src.llm_extractor import ServiceReceipt, extract_with_mock, validate_receipt
from src.main import resolve_pdf_files
from src.ocr_reader import extract_text_from_pdf


def test_validate_receipt_valid():
    receipt = ServiceReceipt(
        protocolo="SRV-2026-0001",
        prestador="Empresa Exemplo Ltda",
        cliente="Comercio Ficticio Alpha ME",
        data_emissao="10/11/2026",
        categoria="Manutencao Preventiva",
        valor=1250.00,
        descricao="Servico de manutencao preventiva.",
    )
    assert validate_receipt(receipt) == []


def test_validate_receipt_missing_valor():
    receipt = ServiceReceipt(
        protocolo="SRV-2026-0004",
        prestador="Empresa Exemplo Ltda",
        cliente="Industria Delta Exemplo SA",
        data_emissao="22/11/2026",
        categoria="Treinamento",
        valor=None,
    )
    issues = validate_receipt(receipt)
    assert any("valor" in issue for issue in issues)


def test_validate_receipt_invalid_valor_and_date():
    receipt = ServiceReceipt(
        protocolo="SRV-2026-0099",
        prestador="Empresa Exemplo Ltda",
        cliente="Cliente Teste",
        data_emissao="2026-11-22",
        categoria="Suporte",
        valor=-50.0,
    )
    issues = validate_receipt(receipt)
    assert len(issues) == 2
    assert any("maior que zero" in issue for issue in issues)
    assert any("DD/MM/AAAA" in issue for issue in issues)


def test_extract_with_mock_parses_brl_currency():
    sample_text = (
        "COMPROVANTE DE PRESTACAO DE SERVICO\n"
        "Prestador: Empresa Exemplo Ltda\n"
        "Protocolo: SRV-2026-0002\n"
        "Cliente: Consultoria Beta Simulacao SA\n"
        "Data de Emissao: 14/11/2026\n"
        "Categoria: Consultoria em Automacao\n"
        "Valor Total: R$ 3.400,50\n"
        "Descricao: Mapeamento de processos.\n"
    )
    receipt = extract_with_mock(sample_text)
    assert receipt.protocolo == "SRV-2026-0002"
    assert receipt.valor == 3400.50
    assert validate_receipt(receipt) == []


def test_extract_text_from_native_sample_pdf():
    sample_pdf = Path("data/sample_pdfs/comprovante_001.pdf")
    result = extract_text_from_pdf(sample_pdf)
    assert result.method == "native"
    assert "SRV-2026-0001" in result.text
    assert result.page_count == 1


def test_scanned_pdf_triggers_ocr_or_vision_fallback():
    scanned_pdf = Path("data/sample_pdfs/comprovante_005_escaneado.pdf")
    result = extract_text_from_pdf(scanned_pdf)
    assert result.method in ("ocr", "vision")
    if result.method == "vision":
        assert len(result.page_images_b64) == 1
    else:
        assert "SRV-2026-0005" in result.text


def test_resolve_pdf_files_accepts_single_file_and_directory():
    single = resolve_pdf_files(Path("data/sample_pdfs/comprovante_001.pdf"))
    folder = resolve_pdf_files(Path("data/sample_pdfs"))
    assert len(single) == 1
    assert len(folder) >= 5


def test_exporters_create_excel_and_json(tmp_path: Path):
    excel_path = tmp_path / "relatorio.xlsx"
    log_path = tmp_path / "divergencias.json"

    records = [
        {
            "arquivo": "comprovante_001.pdf",
            "metodo_leitura": "native",
            "status": "VALIDO",
            "protocolo": "SRV-2026-0001",
            "prestador": "Empresa Exemplo Ltda",
            "cliente": "Alpha ME",
            "data_emissao": "10/11/2026",
            "categoria": "Suporte",
            "valor": 1250.0,
            "descricao": "Teste",
        }
    ]
    divergences = [
        {
            "arquivo": "comprovante_004_incompleto.pdf",
            "metodo_leitura": "native",
            "divergencias": ["Campo obrigatório ausente: 'valor'."],
        }
    ]

    export_to_excel(records, excel_path)
    export_divergence_log(divergences, log_path)

    assert excel_path.exists()
    df = pd.read_excel(excel_path)
    assert len(df) == 1
    assert df.loc[0, "protocolo"] == "SRV-2026-0001"

    assert log_path.exists()
    log_data = json.loads(log_path.read_text(encoding="utf-8"))
    assert log_data["total_divergencias"] == 1
