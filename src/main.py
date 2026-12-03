"""CLI principal do pipeline de extração em lote de PDFs (OCR/Vision + LLM + Excel)."""

import argparse
import os
from pathlib import Path
import sys

from dotenv import load_dotenv

from src.exporter import export_divergence_log, export_to_excel
from src.llm_extractor import extract_with_gemini, extract_with_mock, validate_receipt
from src.ocr_reader import extract_text_from_pdf


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Extrai dados estruturados de PDFs em lote usando OCR/Vision + Gemini API.",
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("data/sample_pdfs"),
        help="Pasta com arquivos PDF ou caminho para um único arquivo .pdf.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("output/relatorio.xlsx"),
        help="Caminho do arquivo Excel (.xlsx) de saída.",
    )
    parser.add_argument(
        "--log",
        type=Path,
        default=Path("output/divergencias.json"),
        help="Caminho do arquivo JSON com log de inconsistências.",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Modelo Gemini a utilizar (padrão: GEMINI_MODEL ou gemini-3.5-flash-lite).",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Executa extrator offline de demonstração sem chamar a API do Gemini.",
    )
    return parser


def resolve_pdf_files(input_path: Path) -> list[Path]:
    """Resolve uma pasta ou um único arquivo PDF em uma lista ordenada de PDFs."""
    if input_path.is_file():
        return [input_path] if input_path.suffix.lower() == ".pdf" else []
    return sorted(input_path.glob("*.pdf"))


def process_batch(
    input_path: Path,
    output_excel: Path,
    output_log: Path,
    model: str | None = None,
    use_mock: bool = False,
) -> tuple[list[dict], list[dict]]:
    """Processa PDFs (pasta ou arquivo único) e exporta Excel + JSON de divergências."""
    pdf_files = resolve_pdf_files(input_path)
    if not pdf_files:
        print(f"[AVISO] Nenhum arquivo PDF encontrado em: {input_path}")
        return [], []

    records: list[dict] = []
    divergences: list[dict] = []
    mode_label = (
        "MOCK (offline)"
        if use_mock
        else f"Gemini ({model or os.getenv('GEMINI_MODEL', 'gemini-3.5-flash-lite')})"
    )
    print(f"Iniciando processamento de {len(pdf_files)} PDF(s) | Extrator: {mode_label}\n")

    for pdf_path in pdf_files:
        read_result = extract_text_from_pdf(pdf_path)

        has_text = bool(read_result.text)
        has_images = bool(read_result.page_images_b64)

        if not has_text and (use_mock or not has_images):
            reason = (
                "PDF escaneado requer Gemini Vision (rode sem --mock) ou Tesseract OCR instalado."
                if use_mock and has_images
                else (read_result.warning or "Nenhum texto extraído do documento.")
            )
            print(f"[ERRO] {pdf_path.name} ({read_result.method}) -> {reason}")
            divergences.append(
                {
                    "arquivo": pdf_path.name,
                    "metodo_leitura": read_result.method,
                    "divergencias": [reason],
                }
            )
            continue

        try:
            receipt = (
                extract_with_mock(read_result.text)
                if use_mock
                else extract_with_gemini(
                    raw_text=read_result.text,
                    images_b64=read_result.page_images_b64 or None,
                    model=model,
                )
            )
        except Exception as exc:
            error_msg = f"Falha na extração estruturada: {exc}"
            print(f"[ERRO] {pdf_path.name} -> {error_msg}")
            divergences.append(
                {
                    "arquivo": pdf_path.name,
                    "metodo_leitura": read_result.method,
                    "divergencias": [error_msg],
                }
            )
            continue

        issues = validate_receipt(receipt)
        status = "VALIDO" if not issues else "DIVERGENTE"

        row = {
            "arquivo": pdf_path.name,
            "metodo_leitura": read_result.method,
            "status": status,
            **receipt.model_dump(),
        }
        records.append(row)

        if issues:
            print(f"[DIVERGENTE] {pdf_path.name} ({read_result.method}) -> {'; '.join(issues)}")
            divergences.append(
                {
                    "arquivo": pdf_path.name,
                    "metodo_leitura": read_result.method,
                    "dados_extraidos": receipt.model_dump(),
                    "divergencias": issues,
                }
            )
        else:
            print(
                f"[OK] {pdf_path.name} ({read_result.method}) -> "
                f"{receipt.protocolo} | R$ {receipt.valor:.2f}"
            )

    try:
        export_to_excel(records, output_excel)
    except PermissionError:
        print(
            f"\n[ERRO] Não foi possível salvar '{output_excel}'. "
            "Feche o arquivo se ele estiver aberto no Excel e tente novamente.",
            file=sys.stderr,
        )
        return records, divergences

    export_divergence_log(divergences, output_log)

    print("\nResumo da execução:")
    print(f"  - Processados com sucesso: {sum(1 for r in records if r['status'] == 'VALIDO')}")
    print(f"  - Com divergências/erros : {len(divergences)}")
    print(f"  - Planilha salva em      : {output_excel}")
    print(f"  - Log de auditoria em    : {output_log}")
    return records, divergences


def main() -> int:
    load_dotenv()
    args = build_arg_parser().parse_args()

    if not args.input.exists():
        print(f"[ERRO] Caminho de entrada não encontrado: {args.input}", file=sys.stderr)
        return 1

    if not args.mock:
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key or api_key == "your_api_key_here":
            print(
                "[ERRO] GEMINI_API_KEY não configurada.\n"
                "  1. Copie .env.example para .env e adicione sua chave do Google AI Studio.\n"
                "  2. Ou execute com --mock para testar o fluxo offline.",
                file=sys.stderr,
            )
            return 1

    process_batch(
        input_path=args.input,
        output_excel=args.output,
        output_log=args.log,
        model=args.model,
        use_mock=args.mock,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
