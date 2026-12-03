"""Módulo de exportação dos dados extraídos (.xlsx) e do log de divergências (.json)."""

from datetime import datetime, timezone
import json
from pathlib import Path

import pandas as pd


COLUMNS_ORDER = [
    "arquivo",
    "metodo_leitura",
    "status",
    "protocolo",
    "prestador",
    "cliente",
    "data_emissao",
    "categoria",
    "valor",
    "descricao",
]


def export_to_excel(records: list[dict], output_path: Path) -> Path:
    """Salva os registros consolidados em uma planilha Excel com colunas autoajustadas."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    df = pd.DataFrame(records)
    if df.empty:
        df = pd.DataFrame(columns=COLUMNS_ORDER)
    else:
        ordered = [col for col in COLUMNS_ORDER if col in df.columns]
        extra = [col for col in df.columns if col not in ordered]
        df = df[ordered + extra]

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Comprovantes")
        worksheet = writer.sheets["Comprovantes"]

        for column_cells in worksheet.columns:
            max_len = max(
                len(str(cell.value)) if cell.value is not None else 0
                for cell in column_cells
            )
            column_letter = column_cells[0].column_letter
            worksheet.column_dimensions[column_letter].width = min(max_len + 4, 55)

    return output_path


def export_divergence_log(divergences: list[dict], output_path: Path) -> Path:
    """Salva o relatório de divergências e erros de processamento em JSON."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "gerado_em": datetime.now(timezone.utc).isoformat(),
        "total_divergencias": len(divergences),
        "itens": divergences,
    }
    output_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return output_path
