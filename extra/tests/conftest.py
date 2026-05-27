"""Shared test fixtures and utilities for Jervis comprehensive test suite."""
import json
import os
import tempfile
import asyncio
from pathlib import Path
from datetime import datetime
from unittest.mock import MagicMock, AsyncMock, patch

import pytest

# Monkey-patch ToolRegistry.execute globally to support synchronous execution in sync tests
from jarvis_ai.tools import ToolRegistry
original_execute = ToolRegistry.execute

def sync_execute(self, name: str, arguments_json: str):
    coro = original_execute(self, name, arguments_json)
    try:
        loop = asyncio.get_running_loop()
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as pool:
            def run_in_new_loop():
                new_loop = asyncio.new_event_loop()
                try:
                    return new_loop.run_until_complete(coro)
                finally:
                    new_loop.close()
            return pool.submit(run_in_new_loop).result()
    except RuntimeError:
        return asyncio.run(coro)

ToolRegistry.execute = sync_execute

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
TEST_DIR = Path(__file__).resolve().parent
STORAGE_DIR = TEST_DIR / "test_storage"
STORAGE_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
def temp_dir():
    """Create a temporary directory that is cleaned up after the test."""
    d = tempfile.TemporaryDirectory()
    yield Path(d.name)
    d.cleanup()


@pytest.fixture
def temp_file(temp_dir):
    """Create a temporary text file."""
    f = temp_dir / "test_file.txt"
    f.write_text("Hello, world!", encoding="utf-8")
    return f


@pytest.fixture
def temp_json_file(temp_dir):
    """Create a temporary JSON file."""
    f = temp_dir / "test.json"
    f.write_text('{"key": "value", "number": 42}', encoding="utf-8")
    return f


@pytest.fixture
def temp_csv_file(temp_dir):
    """Create a temporary CSV file."""
    f = temp_dir / "test.csv"
    f.write_text("name,age,city\nAlice,30,NYC\nBob,25,LA\n", encoding="utf-8")
    return f


@pytest.fixture
def temp_db_file(temp_dir):
    """Create a temporary SQLite database."""
    import sqlite3
    f = temp_dir / "test.db"
    conn = sqlite3.connect(str(f))
    c = conn.cursor()
    c.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, email TEXT)")
    c.execute("INSERT INTO users (name, email) VALUES ('Alice', 'alice@test.com')")
    c.execute("INSERT INTO users (name, email) VALUES ('Bob', 'bob@test.com')")
    c.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER, amount REAL)")
    c.execute("INSERT INTO orders (user_id, amount) VALUES (1, 99.99)")
    c.execute("INSERT INTO orders (user_id, amount) VALUES (2, 49.50)")
    conn.commit()
    conn.close()
    return f


@pytest.fixture
def memory_path():
    """Create a temporary memory.json path."""
    p = STORAGE_DIR / f"test_memory_{os.getpid()}_{datetime.now().timestamp()}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


@pytest.fixture
def settings():
    """Create a Settings instance with test-safe defaults."""
    from jarvis_ai.config import Settings
    s = Settings()
    s.backend = "local"
    s.assistant_name = "JervisTest"
    s.owner_name = "TestBoss"
    s.allow_shell = True
    s.allow_destructive_commands = True
    s.allow_internet_learning = False
    s.context_history_limit = 10
    s.enable_guardian = False
    s.enable_autonomy = False
    s.enable_life_context = False
    s.enable_wellness = False
    s.enable_relationship = False
    s.enable_workspace_rag = False
    return s


@pytest.fixture
def memory_store(memory_path):
    """Create a fresh MemoryStore."""
    from jarvis_ai.memory import MemoryStore
    ms = MemoryStore(memory_path)
    yield ms
    # Cleanup
    if memory_path.exists():
        try:
            memory_path.unlink()
        except Exception:
            pass
    # Clean up corresponding vector DB directory
    vector_db_path = memory_path.parent / f"{memory_path.stem}_vector_db"
    if vector_db_path.exists():
        try:
            import shutil
            shutil.rmtree(vector_db_path)
        except Exception:
            pass


@pytest.fixture
def tool_registry():
    """Create a ToolRegistry with default tools."""
    from jarvis_ai.tools import build_default_tools
    return build_default_tools(
        notes_path=STORAGE_DIR / "test_notes",
        allow_shell=True,
        allow_internet_learning=False,
        allow_destructive_commands=True,
        workspace_root=PROJECT_ROOT,
    )


@pytest.fixture
def local_backend():
    """Create a LocalBackend instance."""
    from jarvis_ai.llm import LocalBackend
    return LocalBackend(
        assistant_name="JervisTest",
        owner_name="TestBoss",
        allow_internet_learning=False,
        power_mode="test",
    )


@pytest.fixture
def event_bus():
    """Create a fresh EventBus."""
    from jarvis_ai.bus import EventBus
    return EventBus()


@pytest.fixture
def brain():
    """Create a LocalBrain instance."""
    from jarvis_ai.brain import LocalBrain
    return LocalBrain()


@pytest.fixture
def mock_async_backend():
    """Create a mock async LLM backend."""
    backend = MagicMock()
    backend.respond = AsyncMock()
    backend.respond_full = AsyncMock()

    async def mock_respond(**kwargs):
        yield "Mock response"

    backend.respond.side_effect = mock_respond
    backend.respond_full.return_value = MagicMock(text="Mock full response")
    return backend


@pytest.fixture
def sample_brain_context():
    """Create a sample BrainContext for testing."""
    from jarvis_ai.brain import BrainContext
    return BrainContext(
        raw_user_text="test query",
        resolved_user_text="test query",
        topic="general",
        intent="general",
        entities=["test"],
        related_memories=[],
        context_snapshot=[],
        focus_candidates=[],
        current_focus="",
        active_task="",
        previous_user_message="",
        resolved_reference="",
        action_hint="general_response",
        confidence=0.5,
        recent_messages=[],
        proactive_hint="",
        autonomous_learning_topic="",
        is_ambiguous=False,
        needs_clarification=False,
        core_directive="",
        thought_process=[],
        pending_steps=[],
        verification_status="not_started",
        step_results={},
        current_step_index=0,
        is_replanning=False,
        life_state={},
    )


@pytest.fixture
def sample_life_state():
    """Create a sample LifeState dict."""
    return {
        "timestamp": datetime.now().isoformat(),
        "time_of_day": "deep_work",
        "day_type": "weekday",
        "active_project": "test_project",
        "active_app": "vscode",
        "cognitive_load": "moderate",
        "focus_duration_minutes": 30,
        "recent_window_switches": 2,
        "stress_signals": 0,
        "system_health": "healthy",
        "social_context": "alone",
        "session_duration_minutes": 60,
        "break_needed": False,
        "last_break_minutes_ago": 30,
        "uptime_hours": 5.0,
    }


@pytest.fixture
def sample_relationship_state():
    """Create a sample relationship state dict."""
    return {
        "affinity_score": 0.5,
        "banter_style": "formal",
        "trust_tier": 1,
        "total_interactions": 10,
        "positive_interactions": 7,
        "negative_interactions": 3,
        "current_user_emotion": "neutral",
        "dominant_user_emotion": "neutral",
        "last_interaction": "test",
        "last_interaction_time": datetime.now().isoformat(),
        "consecutive_positive": 2,
        "consecutive_negative": 0,
        "nickname": "TestBoss",
    }


@pytest.fixture
def sample_plugin_dir(temp_dir):
    """Create a temporary plugin directory with a test plugin."""
    plugin_file = temp_dir / "test_plugin.py"
    plugin_file.write_text('''
from jarvis_ai.tools import ToolSpec

def test_plugin_handler(args):
    return f"Plugin result: {args.get('input', '')}"

TOOL_SPEC = ToolSpec(
    name="test_plugin",
    description="A test plugin",
    input_schema={"type": "object", "properties": {"input": {"type": "string"}}},
    handler=test_plugin_handler,
)

def register(registry):
    registry.register(TOOL_SPEC)
''', encoding="utf-8")
    return temp_dir
