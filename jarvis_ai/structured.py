from __future__ import annotations

import json
import re
from typing import Any


def extract_json(text: str) -> dict | list | None:
    text = text.strip()
    if text.startswith("```json"):
        text = text[7:]
        if text.endswith("```"):
            text = text[:-3]
    elif text.startswith("```"):
        text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
    text = text.strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    m = re.search(r"\{.*\}", text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group())
        except json.JSONDecodeError:
            pass

    m = re.search(r"\[.*\]", text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group())
        except json.JSONDecodeError:
            pass

    return None


def format_as_table(data: list[dict[str, Any]], max_rows: int = 20) -> str:
    if not data:
        return "No data."
    data = data[:max_rows]
    keys = list(data[0].keys())
    col_widths = {k: max(len(str(k)), max(len(str(r.get(k, ""))) for r in data)) for k in keys}

    header = " | ".join(k.ljust(col_widths[k]) for k in keys)
    sep = "-+-".join("-" * col_widths[k] for k in keys)
    rows = []
    for r in data:
        rows.append(" | ".join(str(r.get(k, "")).ljust(col_widths[k]) for k in keys))

    return "\n".join([header, sep] + rows)
