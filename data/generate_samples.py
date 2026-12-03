"""Gera PDFs sintéticos de comprovantes de serviço para testes locais.

Todos os dados são 100% fictícios (Empresa Exemplo Ltda).
Inclui propositalmente:
- 3 comprovantes completos (texto nativo)
- 1 comprovante com campo ausente (sem valor) para testar o log de divergências
- 1 comprovante salvo como imagem dentro do PDF para testar o fallback de OCR
"""

from io import BytesIO
from pathlib import Path
from fpdf import FPDF
from PIL import Image, ImageDraw, ImageFont

OUTPUT_DIR = Path(__file__).parent / "sample_pdfs"

# Dados 100% fictícios para geração dos comprovantes
SAMPLE_DOCUMENTS = [
    {
        "filename": "comprovante_001.pdf",
        "protocolo": "SRV-2026-0001",
        "prestador": "Empresa Exemplo Ltda",
        "cliente": "Comercio Ficticio Alpha ME",
        "data_emissao": "10/11/2026",
        "categoria": "Manutencao Preventiva",
        "valor": "R$ 1.250,00",
        "descricao": "Manutencao preventiva em servidores locais e rotina de backup.",
        "as_image": False,
    },
    {
        "filename": "comprovante_002.pdf",
        "protocolo": "SRV-2026-0002",
        "prestador": "Empresa Exemplo Ltda",
        "cliente": "Consultoria Beta Simulacao SA",
        "data_emissao": "14/11/2026",
        "categoria": "Consultoria em Automacao",
        "valor": "R$ 3.400,50",
        "descricao": "Mapeamento de processos e integracao de planilhas operacionais.",
        "as_image": False,
    },
    {
        "filename": "comprovante_003.pdf",
        "protocolo": "SRV-2026-0003",
        "prestador": "Empresa Exemplo Ltda",
        "cliente": "Logistica Gama Teste Ltda",
        "data_emissao": "18/11/2026",
        "categoria": "Suporte Tecnico",
        "valor": "R$ 890,00",
        "descricao": "Atendimento remoto para configuracao de impressoras e rede.",
        "as_image": False,
    },
    {
        # Caso de erro proposital: campo 'valor' ausente (None)
        "filename": "comprovante_004_incompleto.pdf",
        "protocolo": "SRV-2026-0004",
        "prestador": "Empresa Exemplo Ltda",
        "cliente": "Industria Delta Exemplo SA",
        "data_emissao": "22/11/2026",
        "categoria": "Treinamento",
        "valor": None,
        "descricao": "Workshop interno de boas praticas em documentacao digital.",
        "as_image": False,
    },
    {
        # Caso de OCR proposital: PDF gerado a partir de uma imagem (sem texto selecionavel)
        "filename": "comprovante_005_escaneado.pdf",
        "protocolo": "SRV-2026-0005",
        "prestador": "Empresa Exemplo Ltda",
        "cliente": "Servicos Epsilon Mock Ltda",
        "data_emissao": "25/11/2026",
        "categoria": "Auditoria de Dados",
        "valor": "R$ 2.150,00",
        "descricao": "Conferencia de registros sinteticos e validacao de relatorios.",
        "as_image": True,
    },
]


def format_document_lines(doc: dict) -> list[str]:
    """Monta as linhas de texto que aparecerão no comprovante."""
    lines = [
        "COMPROVANTE DE PRESTACAO DE SERVICO",
        f"Prestador: {doc['prestador']}",
        "-" * 55,
        f"Protocolo: {doc['protocolo']}",
        f"Cliente: {doc['cliente']}",
        f"Data de Emissao: {doc['data_emissao']}",
        f"Categoria: {doc['categoria']}",
    ]
    if doc["valor"] is not None:
        lines.append(f"Valor Total: {doc['valor']}")
    lines.append(f"Descricao: {doc['descricao']}")
    return lines


def create_text_pdf(doc: dict, output_path: Path) -> None:
    """Cria um PDF pesquisável (texto nativo) usando fpdf2."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)

    for index, line in enumerate(format_document_lines(doc)):
        if index == 0:
            pdf.set_font("Helvetica", style="B", size=14)
        else:
            pdf.set_font("Helvetica", style="", size=12)
        pdf.multi_cell(pdf.epw, 8, line, new_x="LMARGIN", new_y="NEXT")

    pdf.output(str(output_path))


def create_scanned_pdf(doc: dict, output_path: Path) -> None:
    """Renderiza o texto em uma imagem PNG e embute a imagem em um PDF (simula scan)."""
    img = Image.new("RGB", (900, 500), color="white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=20)

    y = 40
    for line in format_document_lines(doc):
        draw.text((40, y), line, fill="black", font=font)
        y += 38

    buffer = BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)

    pdf = FPDF()
    pdf.add_page()
    pdf.image(buffer, x=10, y=10, w=190)
    pdf.output(str(output_path))


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for doc in SAMPLE_DOCUMENTS:
        target = OUTPUT_DIR / doc["filename"]
        if doc["as_image"]:
            create_scanned_pdf(doc, target)
        else:
            create_text_pdf(doc, target)
        print(f"Gerado: {target}")


if __name__ == "__main__":
    main()
