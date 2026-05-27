from __future__ import annotations

import io
import os
import re
from pathlib import Path
from typing import Any


def read_document(file_path: str, max_chars: int = 50000) -> str:
    path = Path(file_path)
    if not path.exists():
        return f"File not found: {file_path}"
    ext = path.suffix.lower()

    try:
        if ext == ".pdf":
            return _read_pdf(path, max_chars)
        elif ext in (".docx", ".doc"):
            return _read_docx(path, max_chars)
        elif ext in (".xlsx", ".xls"):
            return _read_xlsx(path, max_chars)
        elif ext == ".csv":
            return _read_csv(path, max_chars)
        elif ext == ".json":
            return _read_json(path, max_chars)
        elif ext == ".xml":
            return _read_text(path, max_chars)
        elif ext in (".md", ".txt", ".py", ".js", ".ts", ".html", ".css", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".sql", ".sh", ".bat", ".ps1", ".rb", ".go", ".rs", ".java", ".cpp", ".c", ".h", ".hpp"):
            return _read_text(path, max_chars)
        elif ext in (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"):
            return f"[Image file: {path.name}] To analyze this image, use the analyze_image tool."
        else:
            return f"Unsupported file type: {ext}"
    except Exception as e:
        return f"Error reading {file_path}: {e}"


def _read_pdf(path: Path, max_chars: int) -> str:
    try:
        import PyPDF2
        text_parts = []
        with open(path, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                text = page.extract_text() or ""
                text_parts.append(text)
                if sum(len(t) for t in text_parts) > max_chars:
                    break
        full = "\n".join(text_parts)
        return _truncate(full, max_chars)
    except ImportError:
        try:
            import pdfminer.high_level
            text = pdfminer.high_level.extract_text(str(path))
            return _truncate(text, max_chars)
        except ImportError:
            return "PDF reading requires PyPDF2 or pdfminer. Install with: pip install PyPDF2"


def _read_docx(path: Path, max_chars: int) -> str:
    try:
        from docx import Document
        doc = Document(str(path))
        text = "\n".join(p.text for p in doc.paragraphs)
        return _truncate(text, max_chars)
    except ImportError:
        return "DOCX reading requires python-docx. Install with: pip install python-docx"


def _read_xlsx(path: Path, max_chars: int) -> str:
    try:
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        parts = []
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            parts.append(f"--- Sheet: {sheet_name} ---")
            for row in ws.iter_row(values_only=True):
                parts.append("\t".join(str(c) if c is not None else "" for c in row))
                if sum(len(p) for p in parts) > max_chars:
                    break
            if sum(len(p) for p in parts) > max_chars:
                break
        wb.close()
        return _truncate("\n".join(parts), max_chars)
    except ImportError:
        return "XLSX reading requires openpyxl. Install with: pip install openpyxl"


def _read_csv(path: Path, max_chars: int) -> str:
    import csv
    parts = []
    with open(path, newline="", encoding="utf-8", errors="ignore") as f:
        reader = csv.reader(f)
        for i, row in enumerate(reader):
            parts.append(",".join(row))
            if sum(len(p) for p in parts) > max_chars:
                break
    return _truncate("\n".join(parts), max_chars)


def _read_json(path: Path, max_chars: int) -> str:
    import json as json_module
    data = json_module.loads(path.read_text(encoding="utf-8"))
    formatted = json_module.dumps(data, indent=2, default=str)
    return _truncate(formatted, max_chars)


def _read_text(path: Path, max_chars: int) -> str:
    text = path.read_text(encoding="utf-8", errors="ignore")
    return _truncate(text, max_chars)


def _truncate(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + f"\n\n... [truncated at {max_chars} characters]"


def analyze_image_with_llm(image_path: str, prompt: str = "Describe this image in detail.", backend_type: str = "openai") -> str:
    try:
        from jarvis_ai.vision import take_screenshot, encode_image, VisionAgent
        path = Path(image_path)
        if not path.exists():
            return f"Image not found: {image_path}"

        image_bytes = path.read_bytes()
        va = VisionAgent(backend_type=backend_type)
        result = va.describe_screen(image_bytes, prompt=prompt)
        return result
    except ImportError:
        return "Image analysis requires vision dependencies (pyautogui, openai)."
    except Exception as e:
        return f"Image analysis error: {e}"
