# pdf-ocr-llm-extractor

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Gemini API](https://img.shields.io/badge/Gemini%20API-Structured%20Output-4285F4?logo=google&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?logo=pydantic&logoColor=white)
[![CI](https://github.com/Kauandsouza-dev/pdf-ocr-llm-extractor/actions/workflows/ci.yml/badge.svg)](https://github.com/Kauandsouza-dev/pdf-ocr-llm-extractor/actions/workflows/ci.yml)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)

> Pipeline em Python para leitura em lote de PDFs (nativos e escaneados via OCR), extração estruturada com Gemini API + Pydantic e exportação consolidada em Excel com log de divergências.

## 🎯 Problema & Solução
Equipes operacionais perdem horas abrindo PDFs variados (muitas vezes digitalizados como imagem) para copiar campos manualmente para planilhas, o que gera retrabalho e erros humanos.

Este projeto automatiza o processo em lote (ou para um único arquivo PDF):
1. **PDF pesquisável (texto nativo):** extrai o texto diretamente via `PyMuPDF`.
2. **PDF escaneado (imagem):** tenta OCR local com `Tesseract`; se o Tesseract não estiver instalado na máquina, aciona automaticamente o **fallback multimodal (Gemini Vision)** — funcionando de primeira sem depender de instalações externas.
3. **Extração & Auditoria:** força saída JSON tipada com **Pydantic**, valida regras de negócio e exporta uma planilha `.xlsx` consolidada + um relatório `.json` de divergências.

> **Nota de Confidencialidade:** Todos os PDFs de exemplo são **100% sintéticos**, gerados localmente pelo script `data/generate_samples.py` com dados fictícios (*Empresa Exemplo Ltda*).

## 🏗️ Arquitetura

```mermaid
flowchart LR
    A["PDFs Sintéticos (Lote)"] --> B["Extrator de Texto (PyMuPDF / OCR)"]
    B --> C["Gemini API (Structured Output / Pydantic)"]
    C --> D["Validador de Regras"]
    D --> E["Planilha Consolidada (.xlsx)"]
    D --> F["Log de Divergências (.json)"]
```

## 🛠️ Tecnologias Utilizadas
- **Python 3.11+**
- **Leitura de PDF & OCR:** `pymupdf` (`fitz`), `pytesseract`, `Pillow`
- **IA & Validação:** `google-genai` (Gemini API — `gemini-3.5-flash-lite`), `pydantic`
- **Exportação:** `pandas`, `openpyxl`
- **Geração de Dados Sintéticos & Testes:** `fpdf2`, `pytest`, `python-dotenv`

## 📂 Estrutura do Projeto

```text
pdf-ocr-llm-extractor/
├── data/
│   ├── sample_pdfs/         # PDFs fictícios gerados para teste
│   └── generate_samples.py  # Script gerador dos comprovantes sintéticos
├── src/
│   ├── ocr_reader.py        # Extrai texto nativo (PyMuPDF) com fallback para OCR
│   ├── llm_extractor.py     # Schema Pydantic, chamada Gemini API e validador
│   ├── exporter.py          # Gera .xlsx formatado e log de divergências .json
│   └── main.py              # CLI principal (python -m src.main)
├── tests/
│   └── test_validator.py    # Testes unitários com pytest
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## 🚀 Como Usar

```bash
git clone https://github.com/Kauandsouza-dev/pdf-ocr-llm-extractor.git
cd pdf-ocr-llm-extractor
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

1. **Configure sua chave da Gemini API** (gratuita no [Google AI Studio](https://aistudio.google.com/apikey)):
```bash
copy .env.example .env
# Abra o arquivo .env e cole sua GEMINI_API_KEY
```

2. **Extraia dados dos seus próprios PDFs** (uma pasta inteira ou um único arquivo):
```bash
# Processar todos os PDFs de uma pasta
python -m src.main --input caminho/para/seus_pdfs --output output/relatorio.xlsx

# Ou processar um único arquivo PDF
python -m src.main --input caminho/para/seu_documento.pdf --output output/relatorio.xlsx
```

3. **Quer testar rápido antes de usar seus arquivos?** O repositório já inclui 5 PDFs fictícios prontos em `data/sample_pdfs/`:
```bash
# Testar com a API do Gemini nos arquivos de exemplo
python -m src.main --input data/sample_pdfs --output output/relatorio.xlsx

# Ou testar 100% offline (sem chave de API)
python -m src.main --input data/sample_pdfs --output output/relatorio.xlsx --mock
```

4. **Executar os testes automatizados:**
```bash
pytest -v
```

> **OCR local opcional:** PDFs escaneados já funcionam automaticamente via **Gemini Vision** sem instalar nada extra. Caso prefira OCR 100% local antes de enviar à LLM, basta instalar o [Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki) no `PATH` — o pipeline detecta e prioriza automaticamente.
>
> **Regenerar os arquivos de demonstração (opcional):** os PDFs em `data/sample_pdfs/` são 100% fictícios e podem ser recriados a qualquer momento com `python data/generate_samples.py`.

## 📸 Demonstração

### 1. Execução em lote no terminal
![Demonstração de execução no terminal](assets/demo-terminal.png)

### 2. Planilha Excel consolidada (`relatorio.xlsx`)
![Preview da planilha Excel gerada](assets/demo-excel.png)

Exemplo de saída no terminal:

```text
Iniciando processamento de 5 PDF(s) | Extrator: Gemini (gemini-3.5-flash-lite)

[OK] comprovante_001.pdf (native) -> SRV-2026-0001 | R$ 1250.00
[OK] comprovante_002.pdf (native) -> SRV-2026-0002 | R$ 3400.50
[OK] comprovante_003.pdf (native) -> SRV-2026-0003 | R$ 890.00
[DIVERGENTE] comprovante_004_incompleto.pdf (native) -> Campo obrigatório ausente: 'valor'.
[OK] comprovante_005_escaneado.pdf (vision) -> SRV-2026-0005 | R$ 2150.00

Resumo da execução:
  - Processados com sucesso: 4
  - Com divergências/erros : 1
  - Planilha salva em      : output\relatorio.xlsx
  - Log de auditoria em    : output\divergencias.json
```
