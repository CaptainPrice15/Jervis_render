from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import concurrent.futures
import html as html_module
import re
import urllib.parse
import urllib.request
import urllib.error
import time
from dataclasses import dataclass, field
from functools import lru_cache
from html.parser import HTMLParser
from typing import List, Optional

# Pre-compiled Regex Patterns and Constants for Performance
TOPIC_PREFIX_PATTERN = re.compile(
    r"^(?:please\s+)?(?:(?:self[-\s]?learn|teach yourself|learn(?: a)? new skill(?:s)?|"
    r"learn(?: how)? to|learn about|learn|study|research|add ability to|"
    r"gain ability to|gain the ability to)\s+)?(?:(?:a\s+)?new skill(?:s)?(?:\s+to)?\s+)?",
    re.IGNORECASE,
)
TOPIC_PREP_PATTERN = re.compile(r"^(?:to|about|for)\s+", re.IGNORECASE)
TOPIC_SUFFIX_PATTERN = re.compile(r"\s+(?:from|using|with)\s+(?:the\s+)?internet\b", re.IGNORECASE)
TOPIC_AUTO_PATTERN = re.compile(r"\s+(?:on its own|by yourself|autonomously)\b", re.IGNORECASE)
HOWTO_PATTERN = re.compile(r"^(?:how to|to)\s+", re.IGNORECASE)
HTML_TAGS_PATTERN = re.compile(r"(?is)<(script|style|noscript|header|footer|nav|aside).*?>.*?</\1>")
DDG_RESULT_PATTERN = re.compile(
    r'<a[^>]+class="[^"]*result__a[^"]*"[^>]+href="([^"]+)"[^>]*>(.*?)</a>',
    re.IGNORECASE | re.DOTALL,
)

ACTION_WORDS = (
    "build", "create", "write", "make", "use", "run", "automate", 
    "analyze", "summarize", "search", "debug", "scrape", "install", 
    "deploy", "generate", "convert",
)

STOPWORDS = {
    "a", "an", "and", "are", "for", "from", "how", "in", "is", 
    "learn", "of", "on", "skill", "the", "to", "using", "with",
}


@dataclass(slots=True)
@trace_class
class InternetSource:
    title: str
    url: str
    snippet: str = ""
    content_excerpt: str = ""


@dataclass(slots=True)
@trace_class
class LearnedSkill:
    topic: str
    description: str
    summary: str
    practice_prompt: str
    sources: list[InternetSource] = field(default_factory=list)
    error: str = ""
    validation_result: str = ""


@dataclass(slots=True)
@trace_class
class InternetResearch:
    topic: str
    summary: str
    sources: list[InternetSource] = field(default_factory=list)
    queries: list[str] = field(default_factory=list)
    error: str = ""


def learn_ability_from_internet(topic: str, max_sources: int = 5) -> LearnedSkill:
    cleaned_topic = clean_skill_topic(topic)
    description = skill_description(cleaned_topic)
    research = research_internet(cleaned_topic, max_sources=max_sources)

    skill = LearnedSkill(
        topic=cleaned_topic,
        description=description,
        summary=_build_skill_summary(description, research.sources, research.error),
        practice_prompt=_build_practice_prompt(description),
        sources=research.sources[:max_sources],
        error=research.error,
    )

    if not skill.error and skill.sources:
        has_content = any(
            source.snippet.strip() or source.content_excerpt.strip()
            for source in skill.sources
        )
        if not has_content:
            skill.error = "Found sources but could not extract meaningful content"

    return skill


def research_internet(topic: str, max_sources: int = 5) -> InternetResearch:
    cleaned_topic = clean_skill_topic(topic)
    queries = _research_queries(cleaned_topic)
    error = ""

    try:
        sources = _collect_sources(queries, max_sources=max_sources)
    except Exception as exc:
        sources = []
        error = str(exc)

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_sources) as executor:
        future_to_source = {
            executor.submit(_fetch_page_excerpt, source.url, cleaned_topic): source
            for source in sources[:max_sources]
        }
        for future in concurrent.futures.as_completed(future_to_source):
            source = future_to_source[future]
            try:
                source.content_excerpt = future.result()
            except Exception:
                source.content_excerpt = ""

    return InternetResearch(
        topic=cleaned_topic,
        summary=_build_research_summary(cleaned_topic, sources, error),
        sources=sources[:max_sources],
        queries=queries,
        error=error,
    )


def clean_skill_topic(text: str) -> str:
    topic = html_module.unescape(str(text or "")).strip()
    topic = re.sub(r"\s+", " ", topic)
    topic = TOPIC_PREFIX_PATTERN.sub("", topic)
    topic = TOPIC_PREP_PATTERN.sub("", topic)
    topic = TOPIC_SUFFIX_PATTERN.sub("", topic)
    topic = TOPIC_AUTO_PATTERN.sub("", topic)
    topic = topic.strip(" .,:;!?\"'")
    if not topic:
        return "research useful new computer skills"
    return topic[:120]


def skill_description(topic: str) -> str:
    cleaned = clean_skill_topic(topic).lower()
    cleaned = HOWTO_PATTERN.sub("", cleaned).strip()
    if not cleaned:
        return "research useful new computer skills"
    if cleaned.startswith(ACTION_WORDS):
        return cleaned
    return f"understand {cleaned}"


def format_learning_notification(skill: LearnedSkill) -> str:
    lines = [f"I learned new skill '{skill.description}' - test it.", "", skill.summary]
    source_lines = format_source_lines(skill)
    if source_lines:
        lines.extend(["", "Sources:", *source_lines])
    return "\n".join(line for line in lines if line is not None).strip()


def format_research_report(research: InternetResearch) -> str:
    lines = [f"Research: {research.topic}", "", research.summary]
    source_lines = format_source_lines(research)
    if source_lines:
        lines.extend(["", "Sources:", *source_lines])
    if research.error:
        lines.extend(["", f"Research note: {research.error}"])
    return "\n".join(line for line in lines if line is not None).strip()


def format_source_lines(skill: LearnedSkill | InternetResearch, limit: int = 3) -> list[str]:
    lines: list[str] = []
    for source in skill.sources[:limit]:
        title = source.title or source.url
        if source.url:
            lines.append(f"- {title}: {source.url}")
    return lines


def _build_skill_summary(description: str, sources: list[InternetSource], error: str) -> str:
    if not sources:
        if error:
            return "I saved the requested ability, but live internet research did not finish."
        return "I saved the requested ability as a reusable skill."

    candidate_text: list[str] = []
    for source in sources:
        candidate_text.extend([source.snippet, source.content_excerpt])

    sentences = _rank_sentences(" ".join(candidate_text), description)
    if not sentences:
        return f"I researched how to {description} and stored the source links."

    bullets = sentences[:5]
    lines = ["What I learned:"]
    lines.extend(f"- {sentence}" for sentence in bullets)
    lines.append(f"- I can apply this as a reusable workflow for: {description}.")
    return "\n".join(lines)


def _build_research_summary(topic: str, sources: list[InternetSource], error: str) -> str:
    if not sources:
        if error:
            return "I could not complete live research, but I kept the topic ready to retry."
        return "I did not find enough public results to summarize."

    candidate_text: list[str] = []
    for source in sources:
        candidate_text.extend([source.snippet, source.content_excerpt])

    sentences = _rank_sentences(" ".join(candidate_text), topic)
    if not sentences:
        return "I found sources for the topic, but the pages did not expose enough readable text."

    lines = ["Key findings:"]
    lines.extend(f"- {sentence}" for sentence in sentences[:5])
    return "\n".join(lines)


def _build_practice_prompt(description: str) -> str:
    return f"Give me a small example request and I will apply the skill: {description}."


def _research_queries(topic: str) -> list[str]:
    cleaned_topic = clean_skill_topic(topic)
    return [
        f"{cleaned_topic} tutorial guide examples",
        f"{cleaned_topic} official documentation guide",
        f"{cleaned_topic} best practices examples",
    ]


def _collect_sources(queries: list[str], max_sources: int = 5) -> list[InternetSource]:
    deduped: list[InternetSource] = []
    seen: set[str] = set()

    for query in queries:
        results = _search_duckduckgo(query, max_results=max_sources)
        for result in results:
            if not result.url or result.url in seen:
                continue
            seen.add(result.url)
            deduped.append(result)
            if len(deduped) >= max_sources:
                return deduped

    return deduped


def _search_duckduckgo(query: str, max_results: int = 3) -> list[InternetSource]:
    encoded = urllib.parse.urlencode({"q": query})
    url = f"https://duckduckgo.com/html/?{encoded}"
    html = _http_get(url, timeout=8, max_bytes=350_000)
    if not html:
        return []

    parser = _DuckDuckGoParser()
    parser.feed(html)
    results = parser.results
    if not results:
        results = _regex_duckduckgo_results(html)

    deduped: list[InternetSource] = []
    seen: set[str] = set()
    for result in results:
        if not result.url or result.url in seen:
            continue
        seen.add(result.url)
        deduped.append(result)
        if len(deduped) >= max_results:
            break
    return deduped


@lru_cache(maxsize=32)
def _http_get(url: str, timeout: int, max_bytes: int) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "JarvisAI/1.0 (+self-learning)"})
    retries = 3
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read(max_bytes)
                charset = response.headers.get_content_charset() or "utf-8"
            return raw.decode(charset, errors="ignore")
        except Exception:
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue
            return ""
    return ""


def _fetch_page_excerpt(url: str, topic: str) -> str:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return ""

    html = _http_get(url, timeout=6, max_bytes=250_000)
    if not html:
        return ""
        
    text = _html_to_text(html)
    sentences = _rank_sentences(text, topic)
    if sentences:
        return " ".join(sentences[:2])
    return text[:600].strip()


def _html_to_text(raw_html: str) -> str:
    raw_html = HTML_TAGS_PATTERN.sub(" ", raw_html)
    parser = _TextParser()
    parser.feed(raw_html)
    return _clean_text(" ".join(parser.parts))


def _rank_sentences(text: str, topic: str) -> list[str]:
    cleaned = _clean_text(text)
    if not cleaned:
        return []

    topic_tokens = _meaningful_tokens(topic)
    sentences = re.split(r"(?<=[.!?])\s+", cleaned)
    scored: list[tuple[float, str]] = []
    for sentence in sentences:
        sentence = sentence.strip()
        if len(sentence) < 35 or len(sentence) > 240:
            continue
        score = _token_score(sentence, topic_tokens)
        if score > 0: scored.append((score, sentence))

    scored.sort(key=lambda x: x[0], reverse=True)
    results: list[str] = []
    seen: set[str] = set()
    for _, sentence in scored:
        normalized = sentence.lower()
        if normalized in seen:
            continue
        seen.add(normalized)
        results.append(sentence)
        if len(results) >= 5:
            break
    return results


def _meaningful_tokens(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-zA-Z0-9]+", text.lower()) if token not in STOPWORDS}


def _token_score(text: str, tokens: set[str]) -> float:
    if not tokens:
        return 0.1
    lowered = text.lower()
    hits = sum(1 for token in tokens if token in lowered)
    return hits / len(tokens)


def _clean_text(text: str) -> str:
    text = html_module.unescape(text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


@trace_class
class _DuckDuckGoParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.results: list[InternetSource] = []
        self._capture: str = ""
        self._buffer: list[str] = []
        self._href: str = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {key: value or "" for key, value in attrs}
        classes = attr_map.get("class", "")
        if tag == "a" and "result__a" in classes:
            self._capture = "title"
            self._buffer = []
            self._href = attr_map.get("href", "")
        elif tag in {"a", "div"} and "result__snippet" in classes:
            self._capture = "snippet"
            self._buffer = []

    def handle_data(self, data: str) -> None:
        if self._capture:
            self._buffer.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self._capture == "title" and tag == "a":
            title = _clean_text(" ".join(self._buffer))
            url = _normalize_duckduckgo_url(self._href)
            if title and url:
                self.results.append(InternetSource(title=title, url=url))
            self._reset_capture()
        elif self._capture == "snippet" and tag in {"a", "div"}:
            snippet = _clean_text(" ".join(self._buffer))
            if snippet and self.results:
                self.results[-1].snippet = snippet
            self._reset_capture()

    def _reset_capture(self) -> None:
        self._capture = ""
        self._buffer = []
        self._href = ""


def _regex_duckduckgo_results(raw_html: str) -> list[InternetSource]:
    resultsS: list[InternetSource] = []
    for match in DDG_RESULT_PATTERN.finditer(raw_html):
        url = _normalize_duckduckgo_url(match.group(1))
        title = _clean_text(re.sub(r"<[^>]+>", " ", match.group(2)))
        if title and url:
            resultsS.append(InternetSource(title=title, url=url))
    return resultsS


def _normalize_duckduckgo_url(url: str) -> str:
    value = html_module.unescape(url or "").strip()
    if value.startswith("//"):
        value = "https:" + value
    if value.startswith("/"):
        value = "https://duckduckgo.com" + value

    parsed = urllib.parse.urlparse(value)
    query = urllib.parse.parse_qs(parsed.query)
    redirect_url = query.get("uddg", [""])[0]
    if redirect_url:
        return urllib.parse.unquote(redirect_url)
    return value


@trace_class
class _TextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._in_code = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"code", "pre"}:
            self._in_code = True
            self.parts.append(" `")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"code", "pre"}:
            self._in_code = False
            self.parts.append("` ")

    def handle_data(self, data: str) -> None:
        stripped = data.strip() if not self._in_code else data
        if stripped:
            self.parts.append(stripped)
