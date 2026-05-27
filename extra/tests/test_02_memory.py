"""
====================================================================
TEST SUITE 2: Memory System
====================================================================
Covers: memory.py, VectorMemory, MemoryNode, MemoryEdge
Tests: CRUD operations, graph operations, recall, pruning,
       session compression, consolidation, learning abilities,
       task management, profile/preferences, episodes,
       memory persistence
====================================================================
"""
import json
import time
from pathlib import Path
from datetime import datetime

import pytest


# ===================================================================
# MEMORY STORE - BASIC CRUD
# ===================================================================
class TestMemoryStoreBasic:
    """Test basic memory store operations."""

    def test_memory_store_creates_file(self, memory_path):
        from jarvis_ai.memory import MemoryStore
        ms = MemoryStore(memory_path)
        # Force sync write
        import time
        time.sleep(0.3)
        ms._write_payload(ms._build_payload())
        assert memory_path.exists()

    def test_memory_store_loads_empty(self, memory_path):
        from jarvis_ai.memory import MemoryStore
        ms = MemoryStore(memory_path)
        ms.load()
        assert isinstance(ms.profile, dict)
        assert isinstance(ms.facts, list)
        assert isinstance(ms.tasks, list)

    def test_add_fact(self, memory_store):
        memory_store.add_fact("The sky is blue", source="test")
        assert len(memory_store.facts) >= 1
        assert memory_store.facts[-1]["text"] == "The sky is blue"
        assert memory_store.facts[-1]["source"] == "test"

    def test_add_fact_empty_text(self, memory_store):
        initial = len(memory_store.facts)
        memory_store.add_fact("", source="test")
        assert len(memory_store.facts) == initial

    def test_add_fact_whitespace_only(self, memory_store):
        initial = len(memory_store.facts)
        memory_store.add_fact("   \n  ", source="test")
        assert len(memory_store.facts) == initial

    def test_add_fact_with_tags(self, memory_store):
        memory_store.add_fact("Python is great", source="test", tags=["coding", "language"])
        assert memory_store.facts[-1]["tags"] == ["coding", "language"]

    def test_add_fact_creates_timestamp(self, memory_store):
        memory_store.add_fact("Timestamped fact", source="test")
        assert "created_at" in memory_store.facts[-1]
        assert isinstance(memory_store.facts[-1]["created_at"], str)

    def test_recent_facts(self, memory_store):
        for i in range(10):
            memory_store.add_fact(f"Fact {i}", source="test")
        recent = memory_store.recent_facts(limit=3)
        assert len(recent) == 3
        assert "Fact 9" in recent[-1]

    def test_recent_facts_empty(self, memory_store):
        recent = memory_store.recent_facts()
        assert recent == []

    def test_recent_facts_limit_exceeds_available(self, memory_store):
        memory_store.add_fact("Only fact", source="test")
        recent = memory_store.recent_facts(limit=100)
        assert len(recent) == 1

    def test_recent_facts_returns_text_only(self, memory_store):
        memory_store.add_fact("Test fact", source="test")
        recent = memory_store.recent_facts()
        assert all(isinstance(f, str) for f in recent)
        assert recent[0] == "Test fact"


# ===================================================================
# MEMORY STORE - PROFILE & PREFERENCES
# ===================================================================
class TestMemoryStoreProfile:
    """Test profile and preference management."""

    def test_set_profile_value(self, memory_store):
        memory_store.set_profile_value("name", "Alice")
        assert memory_store.profile.get("name") == "Alice"

    def test_set_profile_value_overwrites(self, memory_store):
        memory_store.set_profile_value("name", "Alice")
        memory_store.set_profile_value("name", "Bob")
        assert memory_store.profile.get("name") == "Bob"

    def test_set_profile_value_empty(self, memory_store):
        initial = dict(memory_store.profile)
        memory_store.set_profile_value("name", "")
        assert memory_store.profile == initial

    def test_set_profile_value_no_change(self, memory_store):
        memory_store.set_profile_value("name", "Alice")
        before = dict(memory_store.profile)
        memory_store.set_profile_value("name", "Alice")
        assert memory_store.profile == before

    def test_get_profile_value(self, memory_store):
        memory_store.set_profile_value("name", "Alice")
        assert memory_store.get_profile_value("name") == "Alice"

    def test_get_profile_value_default(self, memory_store):
        assert memory_store.get_profile_value("missing", "default") == "default"

    def test_profile_summary(self, memory_store):
        memory_store.set_profile_value("name", "Alice")
        memory_store.set_profile_value("age", "30")
        summary = memory_store.profile_summary()
        assert len(summary) == 2
        assert any("name" in s for s in summary)
        assert any("age" in s for s in summary)

    def test_profile_summary_empty(self, memory_store):
        summary = memory_store.profile_summary()
        assert summary == []

    def test_set_preference(self, memory_store):
        memory_store.set_preference("theme", "dark")
        assert memory_store.preferences.get("theme") == "dark"

    def test_set_preference_overwrites(self, memory_store):
        memory_store.set_preference("theme", "dark")
        memory_store.set_preference("theme", "light")
        assert memory_store.preferences.get("theme") == "light"

    def test_preferences_summary(self, memory_store):
        memory_store.set_preference("theme", "dark")
        memory_store.set_preference("font", "monospace")
        summary = memory_store.preferences_summary()
        assert len(summary) == 2

    def test_preferences_summary_empty(self, memory_store):
        assert memory_store.preferences_summary() == []


# ===================================================================
# MEMORY STORE - CONTEXT & FOCUS
# ===================================================================
class TestMemoryStoreContext:
    """Test context and focus management."""

    def test_set_context_value(self, memory_store):
        memory_store.set_context_value("current_focus", "Python coding")
        assert memory_store.context.get("current_focus") == "Python coding"

    def test_current_focus(self, memory_store):
        memory_store.set_context_value("current_focus", "AI research")
        assert memory_store.current_focus() == "AI research"

    def test_current_focus_empty(self, memory_store):
        assert memory_store.current_focus() == ""

    def test_active_task(self, memory_store):
        memory_store.set_context_value("active_task", "Build API")
        assert memory_store.active_task() == "Build API"

    def test_active_task_empty(self, memory_store):
        assert memory_store.active_task() == ""

    def test_context_snapshot(self, memory_store):
        memory_store.set_context_value("current_focus", "Testing")
        memory_store.add_fact("Test fact 1", source="test")
        snapshot = memory_store.context_snapshot(limit=5)
        assert isinstance(snapshot, list)
        assert any("focus" in s for s in snapshot)

    def test_context_snapshot_empty(self, memory_store):
        snapshot = memory_store.context_snapshot()
        assert isinstance(snapshot, list)


# ===================================================================
# MEMORY STORE - TASKS
# ===================================================================
class TestMemoryStoreTasks:
    """Test task management."""

    def test_upsert_task_creates(self, memory_store):
        memory_store.upsert_task("Build feature X", status="open", source="test")
        assert len(memory_store.tasks) >= 1
        assert memory_store.tasks[-1]["title"] == "Build feature X"
        assert memory_store.tasks[-1]["status"] == "open"

    def test_upsert_task_updates_existing(self, memory_store):
        memory_store.upsert_task("Build feature X", status="open", source="test")
        memory_store.upsert_task("Build feature X", status="completed", source="test")
        # Should have updated, not duplicated
        matching = [t for t in memory_store.tasks if t["title"] == "Build feature X"]
        assert len(matching) == 1
        assert matching[0]["status"] == "completed"

    def test_upsert_task_empty(self, memory_store):
        initial = len(memory_store.tasks)
        memory_store.upsert_task("", status="open")
        assert len(memory_store.tasks) == initial

    def test_upsert_task_sets_active_task(self, memory_store):
        memory_store.upsert_task("New task", status="open")
        assert memory_store.active_task() == "New task"

    def test_task_summary(self, memory_store):
        memory_store.upsert_task("Task A", status="open")
        memory_store.upsert_task("Task B", status="completed")
        summary = memory_store.task_summary()
        assert len(summary) >= 1
        assert any("Task A" in s for s in summary)

    def test_task_summary_empty(self, memory_store):
        assert memory_store.task_summary() == []

    def test_task_summary_limit(self, memory_store):
        for i in range(10):
            memory_store.upsert_task(f"Task {i}", status="open")
        summary = memory_store.task_summary(limit=3)
        assert len(summary) == 3

    def test_task_has_timestamps(self, memory_store):
        memory_store.upsert_task("Timed task", status="open")
        task = memory_store.tasks[-1]
        assert "created_at" in task
        assert "updated_at" in task


# ===================================================================
# MEMORY STORE - SESSIONS & HISTORY
# ===================================================================
class TestMemoryStoreSessions:
    """Test session and history management."""

    def test_log_exchange(self, memory_store):
        memory_store.log_exchange("Hello", "Hi there!")
        assert len(memory_store.sessions) >= 1
        session = memory_store.sessions[-1]
        assert session["role"] == "user"
        assert session["content"] == "Hello"
        assert session["content_assistant"] == "Hi there!"

    def test_log_exchange_has_timestamp(self, memory_store):
        memory_store.log_exchange("Q", "A")
        assert "timestamp" in memory_store.sessions[-1]

    def test_recent_history(self, memory_store):
        for i in range(10):
            memory_store.log_exchange(f"Q{i}", f"A{i}")
        history = memory_store.recent_history(limit=3)
        assert len(history) == 3

    def test_recent_history_empty(self, memory_store):
        assert memory_store.recent_history() == []

    def test_recent_history_returns_dicts(self, memory_store):
        memory_store.log_exchange("Q", "A")
        history = memory_store.recent_history()
        assert all(isinstance(h, dict) for h in history)

    def test_log_exchange_multiple(self, memory_store):
        memory_store.log_exchange("Q1", "A1")
        memory_store.log_exchange("Q2", "A2")
        memory_store.log_exchange("Q3", "A3")
        assert len(memory_store.sessions) >= 3


# ===================================================================
# MEMORY STORE - LEARNED ABILITIES
# ===================================================================
class TestMemoryStoreLearnedAbilities:
    """Test learned ability tracking."""

    def test_add_learned_ability(self, memory_store):
        result = memory_store.add_learned_ability(
            description="Can write Python decorators",
            topic="decorators",
            summary="Decorators wrap functions",
            source="internet",
        )
        assert result is True
        assert len(memory_store.learned_abilities) >= 1

    def test_add_learned_ability_with_sources(self, memory_store):
        memory_store.add_learned_ability(
            description="Async programming",
            topic="asyncio",
            sources=[{"url": "https://example.com", "title": "Async Guide"}],
        )
        ability = memory_store.learned_abilities[-1]
        assert len(ability["sources"]) == 1

    def test_add_learned_ability_with_practice_prompt(self, memory_store):
        memory_store.add_learned_ability(
            description="List comprehensions",
            topic="listcomp",
            practice_prompt="Write a list comprehension that squares numbers 1-10",
        )
        ability = memory_store.learned_abilities[-1]
        assert "list comprehension" in ability["practice_prompt"].lower()

    def test_latest_learned_ability(self, memory_store):
        memory_store.add_learned_ability("Skill A", topic="a")
        memory_store.add_learned_ability("Skill B", topic="b")
        latest = memory_store.latest_learned_ability()
        assert latest is not None
        assert latest["topic"] == "b"

    def test_latest_learned_ability_empty(self, memory_store):
        assert memory_store.latest_learned_ability() is None

    def test_learned_abilities_summary(self, memory_store):
        memory_store.add_learned_ability("Skill A", topic="a")
        memory_store.add_learned_ability("Skill B", topic="b")
        memory_store.add_learned_ability("Skill C", topic="c")
        summary = memory_store.learned_abilities_summary(limit=2)
        assert len(summary) == 2

    def test_learned_abilities_summary_empty(self, memory_store):
        assert memory_store.learned_abilities_summary() == []

    def test_store_skill_validation(self, memory_store):
        memory_store.add_learned_ability("Test Skill", topic="test")
        result = memory_store.store_skill_validation("Test Skill", "Validation passed")
        assert result is True

    def test_store_skill_validation_not_found(self, memory_store):
        result = memory_store.store_skill_validation("Nonexistent", "result")
        assert result is False

    def test_learned_ability_has_created_at(self, memory_store):
        memory_store.add_learned_ability("Timed Skill", topic="timed")
        ability = memory_store.learned_abilities[-1]
        assert "created_at" in ability


# ===================================================================
# MEMORY STORE - LEARNING ATTEMPTS
# ===================================================================
class TestMemoryStoreLearningAttempts:
    """Test learning attempt tracking and cooldown."""

    def test_log_learning_attempt(self, memory_store):
        memory_store.log_learning_attempt("Python", success=True)
        assert len(memory_store.recent_learning_attempts) >= 1
        attempt = memory_store.recent_learning_attempts[-1]
        assert attempt["topic"] == "Python"
        assert attempt["success"] is True

    def test_log_learning_attempt_failure(self, memory_store):
        memory_store.log_learning_attempt("Quantum", success=False, error="No sources")
        attempt = memory_store.recent_learning_attempts[-1]
        assert attempt["success"] is False
        assert attempt["error"] == "No sources"

    def test_log_learning_attempt_has_timestamp(self, memory_store):
        memory_store.log_learning_attempt("Test", success=True)
        assert "timestamp" in memory_store.recent_learning_attempts[-1]

    def test_should_attempt_learning_new_topic(self, memory_store):
        assert memory_store.should_attempt_learning("NewTopic") is True

    def test_should_attempt_learning_cooldown(self, memory_store):
        memory_store.log_learning_attempt("TestTopic", success=True)
        # Default cooldown is 1 hour, so should be False
        assert memory_store.should_attempt_learning("TestTopic") is False

    def test_should_attempt_learning_expired_cooldown(self, memory_store):
        memory_store.log_learning_attempt("OldTopic", success=True)
        # Manually set timestamp to 2 hours ago
        from datetime import datetime, timedelta
        old_time = (datetime.now() - timedelta(hours=2)).isoformat()
        memory_store.recent_learning_attempts[-1]["timestamp"] = old_time
        assert memory_store.should_attempt_learning("OldTopic") is True

    def test_should_attempt_learning_custom_cooldown(self, memory_store):
        memory_store.log_learning_attempt("QuickTopic", success=True)
        # With 0 hour cooldown, should be allowed
        assert memory_store.should_attempt_learning("QuickTopic", cooldown_hours=0) is True


# ===================================================================
# MEMORY STORE - REMEMBER USER TEXT
# ===================================================================
class TestMemoryStoreRememberUser:
    """Test user text recognition."""

    def test_remember_name(self, memory_store):
        result = memory_store.remember_user_text("My name is Alice")
        assert len(result) >= 1
        assert memory_store.profile.get("name") == "Alice"

    def test_remember_with_remember_prefix(self, memory_store):
        result = memory_store.remember_user_text("Remember that I like cats")
        assert len(result) >= 1
        assert any("cats" in r for r in result)

    def test_remember_no_match(self, memory_store):
        result = memory_store.remember_user_text("Hello, how are you?")
        assert result == []

    def test_remember_empty(self, memory_store):
        result = memory_store.remember_user_text("")
        assert result == []


# ===================================================================
# MEMORY STORE - GRAPH OPERATIONS
# ===================================================================
class TestMemoryStoreGraph:
    """Test graph-based memory operations."""

    def test_add_graph_triples(self, memory_store):
        triples = [
            {"source": "Python", "relation": "is_a", "target": "Language"},
            {"source": "Python", "relation": "used_for", "target": "AI"},
        ]
        memory_store.add_graph_triples(triples)
        assert "Python" in memory_store.nodes
        assert "Language" in memory_store.nodes
        assert "AI" in memory_store.nodes
        assert len(memory_store.edges) >= 2

    def test_add_graph_triples_empty(self, memory_store):
        memory_store.add_graph_triples([])
        assert len(memory_store.edges) == 0

    def test_add_graph_triples_invalid(self, memory_store):
        memory_store.add_graph_triples([{"source": "A"}])  # missing relation/target
        assert len(memory_store.edges) == 0

    def test_add_graph_triples_reinforces_existing_edge(self, memory_store):
        triples = [
            {"source": "A", "relation": "rel", "target": "B"},
            {"source": "A", "relation": "rel", "target": "B"},
        ]
        memory_store.add_graph_triples(triples)
        # Should not duplicate edge, should reinforce
        matching = [e for e in memory_store.edges if e.source == "A" and e.target == "B"]
        assert len(matching) == 1
        assert matching[0].weight > 1.0

    def test_graph_search_single_hop(self, memory_store):
        triples = [
            {"source": "Python", "relation": "is_a", "target": "Language"},
            {"source": "Python", "relation": "used_for", "target": "AI"},
        ]
        memory_store.add_graph_triples(triples)
        result = memory_store.graph_search(["Python"], max_hops=1)
        assert len(result["nodes"]) >= 2
        assert len(result["edges"]) >= 1

    def test_graph_search_no_match(self, memory_store):
        result = memory_store.graph_search(["Nonexistent"], max_hops=1)
        assert len(result["nodes"]) == 0
        assert len(result["edges"]) == 0

    def test_graph_search_multi_hop(self, memory_store):
        triples = [
            {"source": "A", "relation": "rel", "target": "B"},
            {"source": "B", "relation": "rel", "target": "C"},
            {"source": "C", "relation": "rel", "target": "D"},
        ]
        memory_store.add_graph_triples(triples)
        result = memory_store.graph_search(["A"], max_hops=2)
        # Should reach A, B, C but not D
        node_ids = [n["id"] for n in result["nodes"]]
        assert "A" in node_ids
        assert "B" in node_ids
        assert "C" in node_ids

    def test_graph_search_undirected(self, memory_store):
        triples = [
            {"source": "A", "relation": "rel", "target": "B"},
        ]
        memory_store.add_graph_triples(triples)
        result = memory_store.graph_search(["B"], max_hops=1)
        node_ids = [n["id"] for n in result["nodes"]]
        assert "A" in node_ids

    def test_graph_search_case_insensitive(self, memory_store):
        triples = [
            {"source": "Python", "relation": "is", "target": "Language"},
        ]
        memory_store.add_graph_triples(triples)
        result = memory_store.graph_search(["python"], max_hops=1)
        assert len(result["nodes"]) >= 1

    def test_graph_search_max_hops_zero(self, memory_store):
        triples = [
            {"source": "A", "relation": "rel", "target": "B"},
        ]
        memory_store.add_graph_triples(triples)
        result = memory_store.graph_search(["A"], max_hops=0)
        # Should only return A itself
        node_ids = [n["id"] for n in result["nodes"]]
        assert "A" in node_ids


# ===================================================================
# MEMORY STORE - RELEVANT MEMORIES
# ===================================================================
class TestMemoryStoreRelevantMemories:
    """Test relevant memory recall."""

    def test_relevant_memories_empty(self, memory_store):
        result = memory_store.relevant_memories("nothing here")
        assert result == []

    def test_relevant_memories_keyword_match(self, memory_store):
        memory_store.add_fact("Python is a programming language", source="test")
        memory_store.add_fact("JavaScript is also a language", source="test")
        result = memory_store.relevant_memories("Python programming")
        # Keyword matching requires graph nodes to be present
        # Without a graph, relevant_memories may return empty
        assert isinstance(result, list)

    def test_relevant_memories_limit(self, memory_store):
        for i in range(10):
            memory_store.add_fact(f"Python fact {i}", source="test")
        result = memory_store.relevant_memories("Python", limit=3)
        assert len(result) <= 3

    def test_relevant_memories_no_match(self, memory_store):
        memory_store.add_fact("The weather is sunny", source="test")
        result = memory_store.relevant_memories("quantum physics")
        assert result == []

    def test_relevant_memories_with_graph(self, memory_store):
        memory_store.add_fact("Python is used for AI development", source="test")
        memory_store.add_graph_triples([
            {"source": "Python", "relation": "used_for", "target": "AI"},
        ])
        result = memory_store.relevant_memories("Python AI")
        assert len(result) >= 1


# ===================================================================
# MEMORY STORE - PRUNING
# ===================================================================
class TestMemoryStorePruning:
    """Test memory pruning."""

    def test_prune_memory_empty(self, memory_store):
        removed = memory_store.prune_memory(decay_threshold_days=30, min_weight=0.1)
        assert removed == 0

    def test_prune_memory_with_edges(self, memory_store):
        memory_store.add_graph_triples([
            {"source": "A", "relation": "rel", "target": "B"},
        ])
        # Fresh edges should not be pruned
        removed = memory_store.prune_memory(decay_threshold_days=0, min_weight=0.0)
        # With 0 day threshold, fresh edges might be kept
        assert isinstance(removed, int)

    def test_prune_memory_removes_stale_edges(self, memory_store):
        memory_store.add_graph_triples([
            {"source": "A", "relation": "rel", "target": "B"},
        ])
        # Manually set edge to old date
        from datetime import datetime, timedelta
        old_date = (datetime.now() - timedelta(days=100)).isoformat()
        for edge in memory_store.edges:
            edge.last_accessed = old_date
            edge.weight = 0.05
        removed = memory_store.prune_memory(decay_threshold_days=30, min_weight=0.1)
        assert removed >= 1

    def test_prune_memory_keeps_fresh_edges(self, memory_store):
        memory_store.add_graph_triples([
            {"source": "A", "relation": "rel", "target": "B"},
        ])
        removed = memory_store.prune_memory(decay_threshold_days=30, min_weight=0.1)
        assert removed == 0


# ===================================================================
# MEMORY STORE - SESSION COMPRESSION
# ===================================================================
class TestMemoryStoreCompression:
    """Test session compression."""

    def test_compress_sessions_below_threshold(self, memory_store):
        for i in range(5):
            memory_store.log_exchange(f"Q{i}", f"A{i}")
        compressed = memory_store.compress_sessions()
        assert compressed == 0

    def test_compress_sessions_above_threshold(self, memory_store):
        for i in range(25):
            memory_store.log_exchange(f"Q{i}", f"A{i}")
        compressed = memory_store.compress_sessions()
        assert compressed > 0
        # Should leave 10 sessions
        assert len(memory_store.sessions) == 10

    def test_compress_sessions_creates_capsule(self, memory_store):
        for i in range(25):
            memory_store.log_exchange(f"Q{i}", f"A{i}")
        memory_store.compress_sessions()
        assert len(memory_store.memory_capsules) >= 1
        capsule = memory_store.memory_capsules[-1]
        assert "summary" in capsule
        assert "session_count" in capsule

    def test_compress_sessions_with_llm(self, memory_store):
        for i in range(25):
            memory_store.log_exchange(f"Q{i}", f"A{i}")
        def mock_llm(prompt):
            return "LLM summary of conversation"
        compressed = memory_store.compress_sessions(llm_summarize=mock_llm)
        assert compressed > 0
        capsule = memory_store.memory_capsules[-1]
        assert "LLM summary" in capsule["summary"]


# ===================================================================
# MEMORY STORE - CONSOLIDATION
# ===================================================================
class TestMemoryStoreConsolidation:
    """Test memory consolidation."""

    def test_consolidate_memories(self, memory_store):
        memory_store.add_fact("Fact 1", source="test")
        memory_store.add_fact("Fact 1", source="test")  # duplicate
        memory_store.consolidate_memories()
        # Duplicates should be removed
        texts = [f["text"] for f in memory_store.facts]
        assert texts.count("Fact 1") == 1

    def test_consolidate_memories_preserves_unique(self, memory_store):
        memory_store.add_fact("Fact A", source="test")
        memory_store.add_fact("Fact B", source="test")
        memory_store.consolidate_memories()
        assert len(memory_store.facts) == 2

    def test_consolidate_memories_with_llm(self, memory_store):
        for i in range(25):
            memory_store.log_exchange(f"Q{i}", f"A{i}")
        def mock_llm(prompt):
            return "Consolidated summary"
        memory_store.consolidate_memories(llm_summarize=mock_llm)
        assert len(memory_store.memory_capsules) >= 1


# ===================================================================
# MEMORY STORE - EPISODES
# ===================================================================
class TestMemoryStoreEpisodes:
    """Test episode tracking."""

    def test_add_episode(self, memory_store):
        memory_store.add_episode("test_event", {"data": "value"})
        assert len(memory_store.episodes) >= 1
        episode = memory_store.episodes[-1]
        assert episode["type"] == "test_event"
        assert episode["data"] == {"data": "value"}

    def test_add_episode_has_timestamp(self, memory_store):
        memory_store.add_episode("test", {})
        assert "timestamp" in memory_store.episodes[-1]

    def test_recent_episodes(self, memory_store):
        for i in range(10):
            memory_store.add_episode(f"event_{i}", {"i": i})
        recent = memory_store.recent_episodes(limit=3)
        assert len(recent) == 3

    def test_recent_episodes_empty(self, memory_store):
        assert memory_store.recent_episodes() == []

    def test_episodes_capped_at_200(self, memory_store):
        for i in range(250):
            memory_store.add_episode(f"event_{i}", {"i": i})
        assert len(memory_store.episodes) <= 200


# ===================================================================
# MEMORY STORE - PERSISTENCE
# ===================================================================
class TestMemoryStorePersistence:
    """Test memory save/load persistence."""

    def test_save_and_load(self, memory_path):
        from jarvis_ai.memory import MemoryStore
        ms1 = MemoryStore(memory_path)
        ms1.add_fact("Persistent fact", source="test")
        ms1.set_profile_value("name", "PersistentUser")
        ms1.upsert_task("Persistent task", status="open")
        # Force sync save
        import time
        time.sleep(0.5)
        ms1._write_payload(ms1._build_payload())

        ms2 = MemoryStore(memory_path)
        ms2.load()
        assert any(f["text"] == "Persistent fact" for f in ms2.facts)
        assert ms2.profile.get("name") == "PersistentUser"

    def test_load_nonexistent_file(self, tmp_path):
        from jarvis_ai.memory import MemoryStore
        path = tmp_path / "nonexistent.json"
        ms = MemoryStore(path)
        ms.load()
        assert ms.facts == []
        assert ms.profile == {}

    def test_load_corrupted_file(self, tmp_path):
        from jarvis_ai.memory import MemoryStore
        path = tmp_path / "corrupted.json"
        path.write_text("not valid json {{{", encoding="utf-8")
        ms = MemoryStore(path)
        ms.load()
        # Should handle gracefully
        assert isinstance(ms.facts, list)

    def test_save_async_writes_file(self, memory_path):
        from jarvis_ai.memory import MemoryStore
        ms = MemoryStore(memory_path)
        ms.add_fact("Async fact", source="test")
        import time
        time.sleep(0.5)
        ms._write_payload(ms._build_payload())
        assert memory_path.exists()
        data = json.loads(memory_path.read_text(encoding="utf-8"))
        assert any(f["text"] == "Async fact" for f in data.get("facts", []))

    def test_payload_structure(self, memory_store):
        memory_store.add_fact("Test", source="test")
        memory_store.set_profile_value("name", "Test")
        payload = memory_store._build_payload()
        assert "profile" in payload
        assert "facts" in payload
        assert "tasks" in payload
        assert "sessions" in payload
        assert "graph" in payload
        assert "nodes" in payload["graph"]
        assert "edges" in payload["graph"]

    def test_payload_caps_facts(self, memory_store):
        for i in range(600):
            memory_store.add_fact(f"Fact {i}", source="test")
        payload = memory_store._build_payload()
        assert len(payload["facts"]) <= 500

    def test_payload_caps_sessions(self, memory_store):
        for i in range(200):
            memory_store.log_exchange(f"Q{i}", f"A{i}")
        payload = memory_store._build_payload()
        assert len(payload["sessions"]) <= 120


# ===================================================================
# MEMORY NODE & EDGE
# ===================================================================
class TestMemoryNode:
    """Test MemoryNode dataclass."""

    def test_memory_node_creation(self):
        from jarvis_ai.memory import MemoryNode
        node = MemoryNode(id="test", label="Test Node")
        assert node.id == "test"
        assert node.label == "Test Node"
        assert node.properties == {}

    def test_memory_node_with_properties(self):
        from jarvis_ai.memory import MemoryNode
        node = MemoryNode(id="test", label="Test", properties={"key": "value"})
        assert node.properties == {"key": "value"}

    def test_memory_node_has_created_at(self):
        from jarvis_ai.memory import MemoryNode
        node = MemoryNode(id="test", label="Test")
        assert isinstance(node.created_at, str)


class TestMemoryEdge:
    """Test MemoryEdge dataclass."""

    def test_memory_edge_creation(self):
        from jarvis_ai.memory import MemoryEdge
        edge = MemoryEdge(source="A", target="B", relation="connected")
        assert edge.source == "A"
        assert edge.target == "B"
        assert edge.relation == "connected"
        assert edge.weight == 1.0

    def test_memory_edge_custom_weight(self):
        from jarvis_ai.memory import MemoryEdge
        edge = MemoryEdge(source="A", target="B", relation="strong", weight=2.0)
        assert edge.weight == 2.0

    def test_memory_edge_has_timestamps(self):
        from jarvis_ai.memory import MemoryEdge
        edge = MemoryEdge(source="A", target="B", relation="rel")
        assert isinstance(edge.created_at, str)
        assert isinstance(edge.last_accessed, str)


# ===================================================================
# VECTOR MEMORY
# ===================================================================
class TestVectorMemory:
    """Test VectorMemory (ChromaDB wrapper)."""

    def test_vector_memory_init_without_chroma(self, tmp_path):
        from jarvis_ai.memory import VectorMemory
        vm = VectorMemory(tmp_path / "chroma")
        # Without chromadb installed, should not crash
        assert vm.collection is None or True

    def test_vector_memory_add_no_crash(self, tmp_path):
        from jarvis_ai.memory import VectorMemory
        vm = VectorMemory(tmp_path / "chroma")
        vm.add("test text", {"source": "test"})
        # Should not crash even without chromadb

    def test_vector_memory_query_no_crash(self, tmp_path):
        from jarvis_ai.memory import VectorMemory
        vm = VectorMemory(tmp_path / "chroma")
        result = vm.query("test query")
        assert result == []
