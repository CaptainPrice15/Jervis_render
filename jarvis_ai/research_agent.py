from __future__ import annotations

import json
import re
import urllib.parse
from typing import Any

from jarvis_ai.self_learning import _search_duckduckgo, _http_get, _html_to_text


async def deep_research(query: str, max_sources: int = 8, tool_executor: Any = None) -> str:
    search_results = _search_duckduckgo(query, max_results=max_sources)
    if not search_results:
        return f"I could not find any results for '{query}'."

    source_summaries = []
    for i, result in enumerate(search_results[:max_sources]):
        url = result.url or ""
        title = result.title or "Untitled"
        snippet = result.snippet or ""

        excerpt = ""
        if url:
            try:
                html = _http_get(url, timeout=8, max_bytes=200_000)
                if html:
                    text = _html_to_text(html)
                    excerpt = _extract_relevant(text, query, max_chars=800)
            except Exception:
                pass

        source_summaries.append(
            f"Source {i+1}: {title}\nURL: {url}\n"
            f"Snippet: {snippet[:300]}\n"
            f"{'Excerpt: ' + excerpt[:600] if excerpt else ''}"
        )

    context = "\n\n---\n\n".join(source_summaries)

    synthesis_prompt = f"""Based on the following research sources, provide a comprehensive answer to the query.

Query: {query}

Sources:
{context}

Provide:
1. A concise summary of findings
2. Key takeaways organized by theme
3. Any conflicting viewpoints or uncertainties
4. Practical implications if applicable

Be thorough but clear. Cite sources by number where relevant."""

    if tool_executor:
        try:
            result = await tool_executor("generate_text", json.dumps({"prompt": synthesis_prompt}))
            result_text = result
        except Exception:
            result_text = _simple_synthesize(query, source_summaries)
    else:
        result_text = _simple_synthesize(query, source_summaries)

    sources_section = "\n\nSources:\n" + "\n".join(
        f"[{i+1}] {s.title}: {s.url}" for i, s in enumerate(search_results[:max_sources]) if s.url
    )
    return result_text + sources_section


def _extract_relevant(text: str, query: str, max_chars: int = 800) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    query_terms = set(query.lower().split())
    if not query_terms:
        return text[:max_chars]

    sentences = re.split(r"(?<=[.!?])\s+", text)
    scored = []
    for s in sentences:
        lower = s.lower()
        score = sum(1 for t in query_terms if t in lower)
        if score > 0 and len(s) > 30:
            scored.append((score, s))

    scored.sort(key=lambda x: x[0], reverse=True)
    top = scored[:5]
    return " ".join(s for _, s in top)[:max_chars] if top else text[:max_chars]


def _simple_synthesize(query: str, source_summaries: list[str]) -> str:
    lines = [f"Research Results: {query}", ""]
    for s in source_summaries:
        lines.append(s)
        lines.append("")
    return "\n".join(lines)
