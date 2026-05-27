from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import json
import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Any, List, Optional, Set, Dict

from .interfaces.memory import IMemoryStore

# Performance Constants
STOP_WORDS = {
    "a", "an", "the", "and", "or", "but", "if", "then", "else", "when",
    "at", "by", "for", "with", "about", "against", "between", "into",
    "through", "during", "before", "after", "above", "below", "to",
    "from", "up", "down", "in", "out", "on", "off", "over", "under",
    "again", "further", "then", "once", "here", "there", "when",
    "where", "why", "how", "all", "any", "both", "each", "few",
    "more", "most", "other", "some", "such", "no", "nor", "not",
    "only", "own", "same", "so", "than", "too", "very", "can",
    "will", "just", "should", "now", "i", "me", "my", "myself",
    "we", "our", "ours", "ourselves", "you", "your", "yours",
    "yourself", "yourselves", "he", "him", "his", "himself",
    "she", "her", "hers", "herself", "it", "its", "itself",
    "they", "them", "their", "theirs", "themselves", "what",
    "which", "who", "whom", "this", "that", "these", "those",
    "am", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "having", "do", "does", "did", "doing"
}
TOKEN_PATTERN = re.compile(r"[a-z0-9']+")

def _env_enabled(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


CHROMA_ENABLED = _env_enabled("JARVIS_ENABLE_VECTOR_MEMORY", True)

@dataclass(slots=True)
@trace_class
class MemoryNode:
    id: str
    label: str
    properties: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))

@dataclass(slots=True)
@trace_class
class MemoryEdge:
    source: str
    target: str
    relation: str
    weight: float = 1.0
    created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    last_accessed: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))

@trace_class
class MemoryStore(IMemoryStore):
    def __init__(self, path: Path):
        self.path = path
        self.profile: dict[str, Any] = {}
        self.preferences: dict[str, Any] = {}
        self.facts: list[dict[str, Any]] = []
        self.tasks: list[dict[str, Any]] = []
        self.learned_abilities: list[dict[str, Any]] = []
        self.context: dict[str, Any] = {}
        self.sessions: list[dict[str, Any]] = []
        self.recent_learning_attempts: list[dict[str, Any]] = []
        
        # Graph Store
        self.nodes: Dict[str, MemoryNode] = {}
        self.edges: List[MemoryEdge] = []
        
        # Phase 4 Overhaul - Vector Store (isolated by path stem to prevent cross-test pollution)
        self.vector_memory = VectorMemory(path.parent / f"{path.stem}_vector_db") if CHROMA_ENABLED else None

        # Tiered Memory (P2.1)
        self.episodes: list[dict[str, Any]] = []
        self.memory_capsules: list[dict[str, Any]] = []
        
        self._executor = ThreadPoolExecutor(max_workers=1)
        self._lock = threading.RLock()
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            self.save_async()
            return

        with self._lock:
            try:
                payload = json.loads(self.path.read_text(encoding="utf-8"))
                self.profile = payload.get("profile", {})
                self.preferences = payload.get("preferences", {})
                self.facts = payload.get("facts", [])
                self.tasks = payload.get("tasks", [])
                self.learned_abilities = payload.get("learned_abilities", [])
                self.context = payload.get("context", {})
                self.sessions = payload.get("sessions", [])
                self.episodes = payload.get("episodes", [])
                self.memory_capsules = payload.get("memory_capsules", [])
                
                # Load Graph
                self.nodes = {}
                self.edges = []
                graph_data = payload.get("graph", {"nodes": {}, "edges": []})
                for nid, node_data in graph_data.get("nodes", {}).items():
                    self.nodes[nid] = MemoryNode(**node_data)
                for edge_data in graph_data.get("edges", []):
                    self.edges.append(MemoryEdge(**edge_data))
            except Exception:
                pass

    def save_async(self) -> None:
        payload = self._build_payload()
        try:
            self._executor.submit(self._write_payload, payload)
        except RuntimeError:
            # Executor is already shut down, write synchronously
            self._write_payload(payload)

    def _build_payload(self) -> dict[str, Any]:
        with self._lock:
            return {
                "profile": self.profile.copy(),
                "preferences": self.preferences.copy(),
                "facts": self.facts[-500:],
                "tasks": self.tasks[-50:],
                "learned_abilities": self.learned_abilities[-100:],
                "context": self.context.copy(),
                "sessions": self.sessions[-120:],
                "recent_learning_attempts": self.recent_learning_attempts[-50:],
                "graph": {
                    "nodes": {nid: asdict(node) for nid, node in self.nodes.items()},
                    "edges": [asdict(edge) for edge in self.edges]
                }
            }

    def _write_payload(self, payload: dict[str, Any]) -> None:
        try:
            temp_path = self.path.with_suffix(".tmp")
            temp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            temp_path.replace(self.path)
        except Exception:
            pass

    def add_fact(self, text: str, source: str = "conversation", tags: list[str] | None = None) -> None:
        cleaned = text.strip()
        if not cleaned: return
        
        with self._lock:
            # Prevent duplicate facts in the in-memory database
            for fact in self.facts:
                if fact.get("text", "").strip().lower() == cleaned.lower():
                    fact["created_at"] = datetime.now().isoformat(timespec="seconds")
                    self.save_async()
                    return
            
            # 1. Store as raw fact for backward compatibility
            self.facts.append({
                "text": cleaned,
                "source": source,
                "tags": tags or [],
                "created_at": datetime.now().isoformat(timespec="seconds"),
            })
            
            # 2. Vector Update: Semantic Indexing
            if self.vector_memory:
                self.vector_memory.add(cleaned, {"source": source, "tags": ",".join(tags or [])})
                
        self.save_async()

    def add_graph_triples(self, triples: list[dict[str, Any]]) -> None:
        """Add multiple node/edge definitions to the semantic graph."""
        with self._lock:
            for t in triples:
                subj = t.get("source")
                rel = t.get("relation")
                obj = t.get("target")
                if not subj or not obj or not rel:
                    continue
                
                # Ensure nodes exist
                if subj not in self.nodes:
                    self.nodes[subj] = MemoryNode(id=subj, label=subj)
                if obj not in self.nodes:
                    self.nodes[obj] = MemoryNode(id=obj, label=obj)
                
                # Create Edge
                # Check for existing
                exists = False
                for edge in self.edges:
                    if edge.source == subj and edge.target == obj and edge.relation == rel:
                        edge.weight = min(2.0, edge.weight + 0.1)
                        edge.last_accessed = datetime.now().isoformat(timespec="seconds")
                        exists = True
                        break
                if not exists:
                    self.edges.append(MemoryEdge(source=subj, target=obj, relation=rel))
        self.save_async()

    def graph_search(self, entities: list[str], max_hops: int = 2) -> dict[str, Any]:
        """Perform a multi-hop BFS traversal from the given entities."""
        visited_nodes = set()
        visited_edges = []
        
        # Normalize inputs
        start_entities = {e.lower() for e in entities}
        
        # Find starting nodes
        queue = []
        with self._lock:
            for node_id in self.nodes:
                if any(e in node_id.lower() for e in start_entities):
                    queue.append((node_id, 0))
                    visited_nodes.add(node_id)
            
            # BFS traversal
            while queue:
                curr_node, depth = queue.pop(0)
                if depth >= max_hops:
                    continue
                    
                for edge in self.edges:
                    # Undirected traversal for context
                    next_node = None
                    if edge.source == curr_node:
                        next_node = edge.target
                    elif edge.target == curr_node:
                        next_node = edge.source
                        
                    if next_node:
                        edge.last_accessed = datetime.now().isoformat(timespec="seconds")
                        if edge not in visited_edges:
                            visited_edges.append(edge)
                        if next_node not in visited_nodes:
                            visited_nodes.add(next_node)
                            queue.append((next_node, depth + 1))
                            
            # Build Subgraph
            subgraph = {
                "nodes": [asdict(self.nodes[nid]) for nid in visited_nodes if nid in self.nodes],
                "edges": [asdict(e) for e in visited_edges]
            }
        return subgraph

    def relevant_memories(self, text: str, limit: int = 5) -> list[str]:
        # 1. Semantic Recall (Vector Search)
        semantic_memories = []
        if self.vector_memory:
            semantic_memories = self.vector_memory.query(text, limit=limit)

        # 2. Keyword/Graph Recall
        tokens = set(_text_tokens(text))
        if not tokens and not semantic_memories: return []
        
        # Associative Recall: Find nodes related to the tokens
        related_nodes = set()
        for node_id in self.nodes:
            if any(t in node_id.lower() for t in tokens):
                related_nodes.add(node_id)
        
        # Expand to neighbors (1-hop) and reinforce edges
        expanded_nodes = set(related_nodes)
        with self._lock:
            for edge in self.edges:
                if edge.source in related_nodes:
                    expanded_nodes.add(edge.target)
                    edge.weight = min(2.0, edge.weight + 0.05) # Reinforce
                    edge.last_accessed = datetime.now().isoformat(timespec="seconds")
                if edge.target in related_nodes:
                    expanded_nodes.add(edge.source)
                    edge.weight = min(2.0, edge.weight + 0.05) # Reinforce
                    edge.last_accessed = datetime.now().isoformat(timespec="seconds")
        
        # Match raw facts against the expanded set of concepts
        scored = []
        for item in self.facts:
            t = item.get("text", "")
            # Score based on how many 'related' nodes appear in the text
            score = sum(1 for node in expanded_nodes if node.lower() in t.lower())
            if score > 0: scored.append((score, t))
            
        scored.sort(key=lambda x: x[0], reverse=True)
        
        # Merge results, prioritizing semantic if they exist
        keyword_memories = [x[1] for x in scored[:limit]]
        all_memories = list(dict.fromkeys(semantic_memories + keyword_memories))
        return all_memories[:limit]

    def prune_memory(self, decay_threshold_days: int = 30, min_weight: float = 0.1) -> int:
        """
        Path 2: Dynamic Graph Pruning.
        Removes weak or ancient edges to prevent graph bloat.
        """
        with self._lock:
            initial_count = len(self.edges)
            now = datetime.now()
            
            def is_stale(date_str: str) -> bool:
                try:
                    dt = datetime.fromisoformat(date_str)
                    return (now - dt).days > decay_threshold_days
                except: return False

            self.edges = [
                edge for edge in self.edges 
                if not (edge.weight < min_weight and is_stale(edge.last_accessed))
            ]
            
            # Also prune orphaned nodes
            active_nodes = set()
            for edge in self.edges:
                active_nodes.add(edge.source)
                active_nodes.add(edge.target)
            
            # We keep nodes that are explicitly defined in profile/preferences
            # but prune generic nodes not connected to anything
            self.nodes = {nid: node for nid, node in self.nodes.items() if nid in active_nodes or nid in self.profile}
            
            return initial_count - len(self.edges)

    # --- Existing API Methods (Maintained for Compatibility) ---

    def recent_facts(self, limit: int = 8) -> list[str]:
        return [item["text"] for item in self.facts[-limit:] if item.get("text")]

    def profile_summary(self) -> list[str]:
        return [f"{k}: {v}" for k, v in self.profile.items()]

    def preferences_summary(self) -> list[str]:
        return [f"{k}: {v}" for k, v in self.preferences.items()]

    def set_profile_value(self, key: str, value: str) -> None:
        cleaned = value.strip()
        if not cleaned or self.profile.get(key) == cleaned: return
        self.profile[key] = cleaned
        self.save_async()

    def get_profile_value(self, key: str, default: str = "") -> str:
        return self.profile.get(key, default)

    def set_preference(self, key: str, value: str) -> None:
        cleaned = value.strip()
        if not cleaned or self.preferences.get(key) == cleaned: return
        self.preferences[key] = cleaned
        self.save_async()

    def set_context_value(self, key: str, value: Any) -> None:
        if self.context.get(key) == value: return
        self.context[key] = value
        self.save_async()

    def current_focus(self) -> str:
        return str(self.context.get("current_focus", "")).strip()

    def active_task(self) -> str:
        return str(self.context.get("active_task", "")).strip()

    def context_snapshot(self, limit: int = 10) -> list[str]:
        snapshot = []
        if self.current_focus(): snapshot.append(f"focus: {self.current_focus()}")
        if self.active_task(): snapshot.append(f"task: {self.active_task()}")
        if self.context.get("email_summary"):
            snapshot.append(f"emails: {self.context['email_summary']}")
        if self.context.get("calendar_summary"):
            snapshot.append(f"calendar: {self.context['calendar_summary']}")
        snapshot.extend(self.recent_facts(limit=limit-len(snapshot)))
        return snapshot

    def set_email_context(self, unread_count: int, latest_subject: str = "", latest_from: str = "") -> None:
        self.context["email_unread"] = unread_count
        self.context["email_latest_subject"] = latest_subject
        self.context["email_latest_from"] = latest_from
        self.context["email_summary"] = f"{unread_count} unread"
        self.save_async()

    def set_calendar_context(self, upcoming_events: list[str]) -> None:
        self.context["calendar_events"] = upcoming_events
        self.context["calendar_summary"] = "; ".join(upcoming_events[:2]) if upcoming_events else "No upcoming"
        self.save_async()

    def recent_history(self, limit: int = 10) -> list[dict[str, str]]:
        return self.sessions[-limit:] if self.sessions else []

    def task_summary(self, limit: int = 5) -> list[str]:
        return [f"{t.get('status', 'open')}: {t.get('title')}" for t in self.tasks[-limit:]]

    def upsert_task(self, title: str, status: str = "open", source: str = "direct") -> None:
        cleaned = title.strip()
        if not cleaned: return
        for task in self.tasks:
            if task.get("title", "").lower() == cleaned.lower():
                task["status"] = status
                task["updated_at"] = datetime.now().isoformat(timespec="seconds")
                self.context["active_task"] = cleaned
                self.save_async()
                return

        self.tasks.append({
            "title": cleaned,
            "status": status,
            "source": source,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "updated_at": datetime.now().isoformat(timespec="seconds"),
        })
        self.context["active_task"] = cleaned
        self.save_async()

    def add_learned_ability(self, description: str, source: str = "internet", topic: str = "", summary: str = "", sources: list = None, practice_prompt: str = "") -> bool:
        self.learned_abilities.append({
            "description": description,
            "topic": topic,
            "summary": summary,
            "sources": sources or [],
            "practice_prompt": practice_prompt,
            "source": source,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "validation_result": ""
        })
        self.save_async()
        return True

    def store_skill_validation(self, description: str, validation_result: str) -> bool:
        with self._lock:
            for ability in reversed(self.learned_abilities):
                if ability.get("description", "").lower() == description.lower():
                    ability["validation_result"] = validation_result
                    break
            else:
                return False
        self.save_async()
        return True

    def latest_learned_ability(self) -> Optional[dict[str, Any]]:
        return self.learned_abilities[-1] if self.learned_abilities else None

    def learned_abilities_summary(self, limit: int = 5) -> list[str]:
        return [str(a.get("description")) for a in self.learned_abilities[-limit:]]

    def log_learning_attempt(self, topic: str, success: bool, error: str = "") -> None:
        self.recent_learning_attempts.append({
            "topic": topic,
            "success": success,
            "error": error,
            "timestamp": datetime.now().isoformat(timespec="seconds")
        })
        self.save_async()

    def should_attempt_learning(self, topic: str, cooldown_hours: int = 1) -> bool:
        """Prevent repetitive learning attempts for the same topic."""
        now = datetime.now()
        topic_lower = topic.lower()
        
        for attempt in reversed(self.recent_learning_attempts):
            if attempt.get("topic", "").lower() == topic_lower:
                try:
                    ts = datetime.fromisoformat(attempt["timestamp"])
                    if (now - ts).total_seconds() < (cooldown_hours * 3600):
                        return False
                except (ValueError, KeyError):
                    continue
        return True

    def remember_user_text(self, text: str) -> list[str]:
        lower = text.lower()
        remembered = []
        
        # Smart name extraction
        name_match = re.search(r"my name\s*(?:is|-|:|as)\s*([a-zA-Z\s]+)", text, re.IGNORECASE)
        if name_match:
            n = name_match.group(1).strip(" .")
            if n:
                self.set_profile_value("name", n)
                remembered.append(f"name: {n}")
                
        if lower.startswith("remember "):
            f = text[9:].strip()
            self.add_fact(f)
            remembered.append(f)
        return remembered

    def log_exchange(self, user_text: str, assistant_text: str) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        self.sessions.append({
            "role": "user", "content": user_text,
            "role_assistant": "assistant", "content_assistant": assistant_text,
            "timestamp": now,
        })
        self.add_episode("exchange", {"user": user_text[:200], "assistant": assistant_text[:200]})
        self.save_async()

    def add_episode(self, event_type: str, data: dict[str, Any]) -> None:
        self.episodes.append({
            "type": event_type,
            "data": data,
            "timestamp": datetime.now().isoformat(timespec="seconds"),
        })
        if len(self.episodes) > 200:
            self.episodes = self.episodes[-200:]

    def recent_episodes(self, limit: int = 10) -> list[dict[str, Any]]:
        return self.episodes[-limit:]

    def compress_sessions(self, llm_summarize=None) -> int:
        if len(self.sessions) < 20:
            return 0
        compress_count = len(self.sessions) - 10
        old_sessions = self.sessions[:compress_count]
        user_messages = [s.get("content", "") for s in old_sessions if s.get("role") == "user"]
        assistant_messages = [s.get("content_assistant", "") for s in old_sessions if s.get("role_assistant") == "assistant"]

        summary = ""
        if llm_summarize and user_messages:
            try:
                prompt = (
                    "Summarize the key topics, decisions, and facts from this conversation:\n\n"
                    + "\n".join(user_messages[:20])
                )
                summary = llm_summarize(prompt)
            except Exception:
                pass

        if not summary:
            topics = [m[:80] for m in user_messages if m]
            summary = "; ".join(topics[:5]) if topics else "General conversation"

        capsule_id = f"capsule_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        capsule = {
            "id": capsule_id,
            "summary": summary[:500],
            "session_count": len(old_sessions),
            "timestamp": datetime.now().isoformat(timespec="seconds"),
        }
        self.memory_capsules.append(capsule)

        # Cross-session graph linking: extract entities from summary and link to graph nodes
        import re as _re
        caps_entities = _re.findall(r"\b[A-Z][a-zA-Z0-9_]{2,}\b", summary) + _re.findall(r"['\"]([^'\"]+)['\"]", summary)
        if caps_entities:
            with self._lock:
                # Create capsule node in the graph
                self.nodes[capsule_id] = MemoryNode(
                    id=capsule_id,
                    label=f"Session: {summary[:60]}",
                    properties={"type": "capsule", "summary": summary[:200], "timestamp": capsule["timestamp"], "session_count": len(old_sessions)},
                )
                # Link capsule to matching entity nodes
                linked = set()
                for ent in caps_entities:
                    for nid in self.nodes:
                        if ent.lower() in nid.lower() and nid != capsule_id and nid not in linked:
                            self.edges.append(MemoryEdge(
                                source=capsule_id,
                                target=nid,
                                relation="references",
                                weight=0.5,
                            ))
                            linked.add(nid)
                            break

        self.sessions = self.sessions[-10:]
        self.add_episode("compression", {"capsules": summary[:100], "compressed": len(old_sessions)})
        self.save_async()
        return compress_count

    def consolidate_memories(self, llm_summarize=None) -> None:
        """Consolidates long-term memory to keep the context window efficient."""
        with self._lock:
            self.prune_memory(decay_threshold_days=30, min_weight=0.1)

            seen_texts = set()
            unique_facts = []
            for fact in reversed(self.facts):
                t = fact.get("text", "").lower()
                if t not in seen_texts:
                    seen_texts.add(t)
                    unique_facts.append(fact)
            self.facts = list(reversed(unique_facts))

            compressed = self.compress_sessions(llm_summarize=llm_summarize)
            if compressed:
                self.add_episode("consolidation", {"compressed_sessions": compressed})
        self.save_async()

def _text_tokens(text: str) -> list[str]:
    return TOKEN_PATTERN.findall(text.lower())

def _text_score(text: str, tokens: set[str]) -> float:
    if not tokens: return 0.0
    lowered = text.lower()
    hits = sum(1 for token in tokens if token in lowered)
    return hits / len(tokens)

@trace_class
class VectorMemory:
    """Lightweight wrapper for semantic memory using ChromaDB."""
    def __init__(self, path: Path):
        self.path = path
        self.collection = None
        try:
            import chromadb
            from chromadb.utils import embedding_functions
            self.client = chromadb.PersistentClient(path=str(self.path))
            emb_fn = embedding_functions.DefaultEmbeddingFunction()
            self.collection = self.client.get_or_create_collection(
                name="jervis_memory",
                embedding_function=emb_fn
            )
        except Exception:
            pass

    def add(self, text: str, metadata: dict = None, doc_id: str = None):
        if not self.collection: return
        try:
            self.collection.add(
                documents=[text],
                metadatas=[metadata or {}],
                ids=[doc_id or str(datetime.now().timestamp())]
            )
        except Exception:
            pass

    def query(self, text: str, limit: int = 5) -> list[str]:
        if not self.collection: return []
        try:
            results = self.collection.query(
                query_texts=[text],
                n_results=limit
            )
            if not results or not results.get('documents'):
                return []
            
            docs = results['documents'][0]
            distances = results.get('distances', [[]])[0]
            
            # Filter by a similarity distance threshold (L2 distance < 1.15)
            # This prevents returning completely unrelated documents when the database is empty or has low matches
            filtered_docs = []
            for doc, dist in zip(docs, distances):
                if dist < 1.15:
                    filtered_docs.append(doc)
            return filtered_docs
        except Exception:
            return []
