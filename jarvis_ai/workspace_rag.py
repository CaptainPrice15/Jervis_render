from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, AsyncIterator

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 100
CODE_EXTENSIONS = {".py", ".ts", ".js", ".go", ".rs", ".java", ".cpp", ".c", ".rb", ".swift", ".kt", ".cs", ".scala", ".php", ".md", ".txt", ".rst", ".yaml", ".yml", ".json", ".toml", ".ini", ".cfg", ".env", ".sql", ".sh", ".ps1", ".bat"}
IGNORE_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".env", "dist", "build", ".opencode", "graphify-out", ".git"}


@dataclass
@trace_class
class ChunkResult:
    path: str
    chunks: list[str] = field(default_factory=list)
    error: str = ""


@trace_class
class WorkspaceIndexer:
    def __init__(self, workspace_root: Path, db_path: Path) -> None:
        self.workspace_root = workspace_root.resolve()
        self.db_path = db_path
        self.collection = None
        self._client = None
        self._ready = False

    async def initialize(self) -> bool:
        try:
            import chromadb
            from chromadb.utils import embedding_functions
            self._client = chromadb.PersistentClient(path=str(self.db_path))
            emb_fn = embedding_functions.DefaultEmbeddingFunction()
            self.collection = self._client.get_or_create_collection(
                name="workspace_rag",
                embedding_function=emb_fn,
            )
            self._ready = True
            return True
        except Exception as e:
            logging.warning(f"WorkspaceRAG initialization failed: {e}")
            return False

    def collect_files(self) -> list[Path]:
        files: list[Path] = []
        if not self.workspace_root.exists():
            return files
        for root, dirs, names in os.walk(self.workspace_root):
            root_path = Path(root)
            dirs[:] = [d for d in dirs if d not in IGNORE_DIRS and not d.startswith('.')]
            for name in names:
                if name.startswith('.'):
                    continue
                ext = Path(name).suffix.lower()
                if ext in CODE_EXTENSIONS:
                    files.append(root_path / name)
        return files

    def chunk_file(self, file_path: Path) -> ChunkResult:
        rel_path = str(file_path.relative_to(self.workspace_root))
        try:
            text = file_path.read_text(encoding="utf-8", errors="ignore")
        except Exception as e:
            return ChunkResult(path=rel_path, error=str(e))

        ext = file_path.suffix.lower()
        if ext in CODE_EXTENSIONS - {".md", ".txt", ".rst"}:
            chunks = self._chunk_code(text)
        else:
            chunks = self._chunk_text(text)
        return ChunkResult(path=rel_path, chunks=chunks)

    def _chunk_code(self, text: str) -> list[str]:
        parts = re.split(r"(?=^def |^class |^async def |^export |^pub (?:fn|struct|enum) )", text, flags=re.MULTILINE)
        merged: list[str] = []
        for part in parts:
            if not part.strip():
                continue
            if merged and len(merged[-1]) < CHUNK_SIZE:
                merged[-1] += "\n\n" + part
            else:
                merged.append(part)
        return merged

    def _chunk_text(self, text: str) -> list[str]:
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        chunks: list[str] = []
        current = ""
        for para in paragraphs:
            if len(current) + len(para) > CHUNK_SIZE and current:
                chunks.append(current)
                overlap = current[-CHUNK_OVERLAP:] if len(current) > CHUNK_OVERLAP else ""
                current = overlap + "\n\n" + para
            else:
                current = current + "\n\n" + para if current else para
        if current:
            chunks.append(current)
        return chunks

    async def index_workspace(self) -> int:
        if not self._ready or not self.collection:
            return 0
        files = self.collect_files()
        doc_ids: list[str] = []
        documents: list[str] = []
        metadatas: list[dict] = []
        existing_count = self.collection.count()

        for file_path in files:
            result = self.chunk_file(file_path)
            if result.error:
                continue
            for i, chunk in enumerate(result.chunks):
                doc_id = f"{result.path}#chunk{i}"
                doc_ids.append(doc_id)
                documents.append(chunk)
                metadatas.append({"source": result.path, "chunk": i})

        if doc_ids:
            try:
                self.collection.upsert(ids=doc_ids, documents=documents, metadatas=metadatas)
                new_count = self.collection.count()
                return new_count
            except Exception as e:
                logging.warning(f"Workspace index upsert failed: {e}")
                return 0
        return 0

    async def search(self, query: str, limit: int = 5) -> str:
        if not self._ready or not self.collection:
            return "Workspace RAG is not initialized."
        try:
            results = self.collection.query(query_texts=[query], n_results=limit)
            if not results or not results["documents"] or not results["documents"][0]:
                return f"No relevant results found for '{query}' in the workspace."
            lines: list[str] = []
            for i, (doc, meta, dist) in enumerate(
                zip(results["documents"][0], results["metadatas"][0], results["distances"][0])
            ):
                source = meta.get("source", "unknown")
                score = 1.0 - dist
                lines.append(f"[{i+1}] {source} (relevance: {score:.0%})")
                lines.append(doc[:500].strip())
                lines.append("")
            return "\n".join(lines)
        except Exception as e:
            return f"Workspace search error: {e}"


@trace_class
class WorkspaceWatcher:
    def __init__(self, indexer: WorkspaceIndexer, interval: int = 60) -> None:
        self.indexer = indexer
        self.interval = interval
        self._task: Any = None

    async def start(self) -> None:
        import asyncio
        async def loop():
            while True:
                try:
                    count = await self.indexer.index_workspace()
                    if count:
                        logging.info(f"WorkspaceRAG: indexed {count} chunks")
                except Exception as e:
                    logging.warning(f"WorkspaceRAG watch error: {e}")
                await asyncio.sleep(self.interval)

        self._task = asyncio.create_task(loop())

    async def stop(self) -> None:
        import asyncio
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
