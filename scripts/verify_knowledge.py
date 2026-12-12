"""Verifica que la base de conocimiento curada sea literal respecto del PDF oficial.

Uso: .venv/bin/python scripts/verify_knowledge.py [ruta_del_pdf]

Requiere pypdf (requirements-dev.txt). Comprueba el SHA-256 del PDF y que cada línea
de cada fragmento aparezca en el texto extraído de las páginas declaradas.
"""

import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE_BASE = ROOT / "app" / "modules" / "guidance" / "data" / "knowledge_base.json"


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"-\s+", "-", text)
    return re.sub(r"\s+", " ", text).strip()


def segments(chunk_text: str) -> list[str]:
    lines = (line.removeprefix("- ").strip() for line in chunk_text.splitlines())
    return [normalize(line) for line in lines if line]


def verify(pdf_path: Path) -> list[str]:
    from pypdf import PdfReader

    base = json.loads(KNOWLEDGE_BASE.read_text(encoding="utf-8"))
    errors: list[str] = []
    for document_id, document in base["documents"].items():
        digest = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
        if digest != document["local_sha256"]:
            errors.append(f"{document_id}: SHA-256 distinto ({digest})")
    reader = PdfReader(pdf_path)
    pages = {index + 1: normalize(page.extract_text() or "") for index, page in enumerate(reader.pages)}
    for chunk in base["chunks"]:
        text = " ".join(pages[number] for number in chunk["pages"])
        for segment in segments(chunk["text"]):
            if segment not in text:
                errors.append(f"{chunk['id']}: no aparece en p{chunk['pages']}: {segment[:80]}")
    return errors


def main() -> int:
    pdf_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "knowledge" / "7497.pdf"
    errors = verify(pdf_path)
    for error in errors:
        print(error)
    print("OK" if not errors else f"{len(errors)} diferencias")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
