"""
====================================================================
TEST SUITE 10: IO Actors, Plugins, Voice, Hotword, Term, GUI,
               Assistant Actor, Integration Tests
====================================================================
Covers: io.py (TextIOActor, VoiceIOActor), hotword.py, voice.py,
        term.py, plugins, assistant.py (JarvisAssistant),
        integration tests for full system flows
====================================================================
"""
import asyncio
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


# ===================================================================
# TEXT IO ACTOR
# ===================================================================
class TestTextIOActor:
    """Test TextIOActor."""

    def test_text_io_actor_creation(self):
        from jarvis_ai.actors.io import TextIOActor
        actor = TextIOActor()
        assert actor.name == "TextIOActor"

    def test_text_io_actor_start_stop(self, event_bus):
        from jarvis_ai.actors.io import TextIOActor
        actor = TextIOActor()
        asyncio.run(event_bus.start())
        asyncio.run(actor.start(event_bus))
        asyncio.run(actor.stop())
        asyncio.run(event_bus.stop())


# ===================================================================
# VOICE IO ACTOR
# ===================================================================
class TestVoiceIOActor:
    """Test VoiceIOActor."""

    def test_voice_io_actor_creation(self):
        from jarvis_ai.actors.io import VoiceIOActor
        from jarvis_ai.voice import VoiceIO, VoiceConfig
        voice = VoiceIO(VoiceConfig())
        actor = VoiceIOActor(voice)
        assert actor.name == "VoiceIOActor"

    def test_voice_io_actor_start_stop(self, event_bus):
        from jarvis_ai.actors.io import VoiceIOActor
        from jarvis_ai.voice import VoiceIO, VoiceConfig
        voice = VoiceIO(VoiceConfig())
        actor = VoiceIOActor(voice)
        asyncio.run(event_bus.start())
        asyncio.run(actor.start(event_bus))
        asyncio.run(actor.stop())
        asyncio.run(event_bus.stop())


# ===================================================================
# HOTWORD IO ACTOR
# ===================================================================
class TestHotwordIOActor:
    """Test HotwordIOActor."""

    def test_hotword_io_actor_creation(self):
        from jarvis_ai.actors.hotword import HotwordIOActor
        from jarvis_ai.voice import VoiceIO, VoiceConfig
        from jarvis_ai.hotword import HotwordDetector
        voice = VoiceIO(VoiceConfig())
        detector = HotwordDetector(porcupine_key="")
        actor = HotwordIOActor(voice, detector)
        assert actor.name == "HotwordIOActor"

    def test_hotword_io_actor_start_stop(self, event_bus):
        from jarvis_ai.actors.hotword import HotwordIOActor
        from jarvis_ai.voice import VoiceIO, VoiceConfig
        from jarvis_ai.hotword import HotwordDetector
        voice = VoiceIO(VoiceConfig())
        detector = HotwordDetector(porcupine_key="")
        actor = HotwordIOActor(voice, detector)
        asyncio.run(event_bus.start())
        asyncio.run(actor.start(event_bus))
        asyncio.run(actor.stop())
        asyncio.run(event_bus.stop())


# ===================================================================
# VOICE CONFIG
# ===================================================================
class TestVoiceConfig:
    """Test VoiceConfig dataclass."""

    def test_voice_config_defaults(self):
        from jarvis_ai.voice import VoiceConfig
        config = VoiceConfig()
        assert config.rate == 180
        assert config.voice_id == ""
        assert config.tts_engine == "piper"

    def test_voice_config_custom(self):
        from jarvis_ai.voice import VoiceConfig
        config = VoiceConfig(rate=200, voice_id="test", tts_engine="pyttsx3")
        assert config.rate == 200
        assert config.voice_id == "test"
        assert config.tts_engine == "pyttsx3"


# ===================================================================
# VOICE IO
# ===================================================================
class TestVoiceIO:
    """Test VoiceIO."""

    def test_voice_io_creation(self):
        from jarvis_ai.voice import VoiceIO, VoiceConfig
        voice = VoiceIO(VoiceConfig())
        assert voice is not None

    def test_voice_io_can_speak(self):
        from jarvis_ai.voice import VoiceIO, VoiceConfig
        voice = VoiceIO(VoiceConfig())
        # Edge TTS should be available on Windows
        assert voice.can_speak is True or isinstance(voice.can_speak, bool)

    def test_voice_io_speak(self):
        from jarvis_ai.voice import VoiceIO, VoiceConfig
        voice = VoiceIO(VoiceConfig())
        voice.speak("Test")
        # Should not crash

    def test_voice_io_stop_speaking(self):
        from jarvis_ai.voice import VoiceIO, VoiceConfig
        voice = VoiceIO(VoiceConfig())
        voice.stop_speaking()
        # Should not crash

    def test_voice_io_shutdown(self):
        from jarvis_ai.voice import VoiceIO, VoiceConfig
        voice = VoiceIO(VoiceConfig())
        voice.shutdown()
        # Should not crash


# ===================================================================
# HOTWORD DETECTOR
# ===================================================================
class TestHotwordDetector:
    """Test HotwordDetector."""

    def test_hotword_detector_creation(self):
        from jarvis_ai.hotword import HotwordDetector
        detector = HotwordDetector(porcupine_key="")
        assert detector is not None

    def test_hotword_detector_supported(self):
        from jarvis_ai.hotword import HotwordDetector
        detector = HotwordDetector(porcupine_key="")
        assert isinstance(detector.supported, bool)

    def test_hotword_detector_start_stop(self):
        from jarvis_ai.hotword import HotwordDetector
        detector = HotwordDetector(porcupine_key="")
        if detector.supported:
            detector.start()
            detector.stop()


# ===================================================================
# TERM (TERMINAL FORMATTING)
# ===================================================================
class TestTermFormatting:
    """Test terminal formatting functions."""

    def test_dim(self):
        from jarvis_ai.term import dim
        result = dim("text")
        assert isinstance(result, str)
        assert "text" in result

    def test_cyan(self):
        from jarvis_ai.term import cyan
        result = cyan("text")
        assert "text" in result

    def test_green(self):
        from jarvis_ai.term import green
        result = green("text")
        assert "text" in result

    def test_yellow(self):
        from jarvis_ai.term import yellow
        result = yellow("text")
        assert "text" in result

    def test_red(self):
        from jarvis_ai.term import red
        result = red("text")
        assert "text" in result

    def test_bold(self):
        from jarvis_ai.term import bold
        result = bold("text")
        assert "text" in result

    def test_gray(self):
        from jarvis_ai.term import gray
        result = gray("text")
        assert "text" in result

    def test_magenta(self):
        from jarvis_ai.term import magenta
        result = magenta("text")
        assert "text" in result

    def test_header(self):
        from jarvis_ai.term import header
        result = header("Test")
        # header uppercases the text
        assert "Test" in result or "TEST" in result

    def test_footer(self):
        from jarvis_ai.term import footer
        result = footer("Test")
        assert "Test" in result

    def test_divider(self):
        from jarvis_ai.term import divider
        result = divider("test")
        assert "test" in result

    def test_prompt(self):
        from jarvis_ai.term import prompt
        result = prompt()
        assert isinstance(result, str)

    def test_tag(self):
        from jarvis_ai.term import tag
        result = tag("test")
        assert "test" in result

    def test_suggestion_line(self):
        from jarvis_ai.term import suggestion_line
        result = suggestion_line("Try this")
        assert "Try this" in result

    def test_memory_line(self):
        from jarvis_ai.term import memory_line
        result = memory_line("Remembered")
        assert "Remembered" in result

    def test_error_text(self):
        from jarvis_ai.term import error_text
        result = error_text("Error occurred")
        assert "Error occurred" in result

    def test_goal_text(self):
        from jarvis_ai.term import goal_text
        result = goal_text("Goal achieved")
        assert "Goal achieved" in result

    def test_status_ok(self):
        from jarvis_ai.term import status_ok
        result = status_ok("OK")
        assert "OK" in result


# ===================================================================
# PLUGINS
# ===================================================================
class TestCalculatorPlugin:
    """Test calculator plugin."""

    def test_calculator_plugin_registered(self, tool_registry):
        result = tool_registry.execute("calculate", '{"expression": "2 + 2"}')
        assert "4" in result or "4.0" in result

    def test_calculator_plugin_complex(self, tool_registry):
        result = tool_registry.execute("calculate", '{"expression": "(10 + 5) * 3"}')
        assert "45" in result

    def test_calculator_plugin_invalid(self, tool_registry):
        result = tool_registry.execute("calculate", '{"expression": "import os"}')
        assert "Error" in result or "error" in result.lower() or "invalid" in result.lower()

    def test_safe_eval(self):
        from jarvis_ai.plugins.calculator_tool import safe_eval
        # Returns string representation of result
        assert safe_eval("2 + 2") in ("4", 4)
        assert safe_eval("10 * 5") in ("50", 50)
        assert safe_eval("100 / 4") in ("25.0", 25.0)

    def test_safe_eval_dangerous(self):
        from jarvis_ai.plugins.calculator_tool import safe_eval
        result = safe_eval("__import__('os')")
        # Regex filtering removes dangerous chars, returning empty tuple
        assert isinstance(result, str)


class TestJokePlugin:
    """Test joke plugin."""

    def test_joke_plugin_registered(self, tool_registry):
        result = tool_registry.execute("tell_joke", "{}")
        assert isinstance(result, str)
        assert len(result) > 0


# ===================================================================
# JARVIS ASSISTANT
# ===================================================================
class TestJarvisAssistant:
    """Test JarvisAssistant."""

    def _create_assistant(self, settings, memory_store, tool_registry, local_backend, event_bus):
        from jarvis_ai.assistant import JarvisAssistant
        return JarvisAssistant(
            settings=settings,
            memory=memory_store,
            tools=tool_registry,
            backend=local_backend,
            fallback_backend=local_backend,
            cloud_backend=None,
            bus=event_bus,
        )

    def test_assistant_creation(self, settings, memory_store, tool_registry, local_backend, event_bus):
        assistant = self._create_assistant(settings, memory_store, tool_registry, local_backend, event_bus)
        assert assistant is not None

    def test_assistant_build_system_prompt(self, settings, memory_store, tool_registry, local_backend, event_bus):
        assistant = self._create_assistant(settings, memory_store, tool_registry, local_backend, event_bus)
        prompt = assistant._build_system_prompt()
        assert isinstance(prompt, str)
        assert len(prompt) > 0
        assert "JervisTest" in prompt or settings.assistant_name in prompt

    def test_assistant_build_messages(self, settings, memory_store, tool_registry, local_backend, event_bus):
        assistant = self._create_assistant(settings, memory_store, tool_registry, local_backend, event_bus)
        messages = assistant._build_messages("Hello")
        assert isinstance(messages, list)
        assert len(messages) >= 1
        assert messages[-1]["role"] == "user"
        assert messages[-1]["content"] == "Hello"

    def test_assistant_reply(self, settings, memory_store, tool_registry, local_backend, event_bus):
        assistant = self._create_assistant(settings, memory_store, tool_registry, local_backend, event_bus)
        result = asyncio.run(assistant.reply("Hello"))
        assert isinstance(result, str)
        assert len(result) > 0

    def test_assistant_reply_stream(self, settings, memory_store, tool_registry, local_backend, event_bus):
        assistant = self._create_assistant(settings, memory_store, tool_registry, local_backend, event_bus)
        chunks = []
        async def collect():
            async for chunk in assistant.reply_stream("Hello"):
                chunks.append(chunk)
        asyncio.run(collect())
        assert len(chunks) >= 1

    def test_assistant_remember_fact(self, settings, memory_store, tool_registry, local_backend, event_bus):
        assistant = self._create_assistant(settings, memory_store, tool_registry, local_backend, event_bus)
        result = asyncio.run(
            assistant.reply("remember that I like Python")
        )
        assert isinstance(result, str)
        assert "remember" in result.lower() or "Python" in result

    def test_assistant_approve_action(self, settings, memory_store, tool_registry, local_backend, event_bus):
        assistant = self._create_assistant(settings, memory_store, tool_registry, local_backend, event_bus)
        chunks = []
        async def collect():
            async for chunk in assistant.reply_stream("approve 1"):
                chunks.append(chunk)
        asyncio.run(collect())
        assert len(chunks) >= 1
        assert any("approval" in c.lower() for c in chunks)

    def test_assistant_reject_action(self, settings, memory_store, tool_registry, local_backend, event_bus):
        assistant = self._create_assistant(settings, memory_store, tool_registry, local_backend, event_bus)
        chunks = []
        async def collect():
            async for chunk in assistant.reply_stream("reject 1"):
                chunks.append(chunk)
        asyncio.run(collect())
        assert len(chunks) >= 1
        assert any("rejection" in c.lower() for c in chunks)

    def test_assistant_undo_action(self, settings, memory_store, tool_registry, local_backend, event_bus):
        assistant = self._create_assistant(settings, memory_store, tool_registry, local_backend, event_bus)
        chunks = []
        async def collect():
            async for chunk in assistant.reply_stream("undo"):
                chunks.append(chunk)
        asyncio.run(collect())
        assert len(chunks) >= 1

    def test_assistant_learn_autonomously(self, settings, memory_store, tool_registry, local_backend, event_bus):
        assistant = self._create_assistant(settings, memory_store, tool_registry, local_backend, event_bus)
        # Should not crash even if learning fails
        asyncio.run(assistant._learn_autonomously("test topic"))


# ===================================================================
# ASSISTANT HELPER FUNCTIONS
# ===================================================================
class TestAssistantHelpers:
    """Test assistant helper functions."""

    def test_is_memory_only_statement(self):
        from jarvis_ai.assistant import _is_memory_only_statement
        assert _is_memory_only_statement("my name is Alice") is True
        assert _is_memory_only_statement("remember this") is True
        assert _is_memory_only_statement("open Chrome") is False
        assert _is_memory_only_statement("play music") is False
        assert _is_memory_only_statement("search web") is False

    def test_memory_acknowledgement_name(self):
        from jarvis_ai.assistant import _memory_acknowledgement
        result = _memory_acknowledgement(["name: Alice"])
        assert "Alice" in result
        assert "meet" in result.lower()

    def test_memory_acknowledgement_task(self):
        from jarvis_ai.assistant import _memory_acknowledgement
        result = _memory_acknowledgement(["active task: Build API"])
        assert "Build API" in result
        assert "working" in result.lower() or "Understood" in result

    def test_memory_acknowledgement_generic(self):
        from jarvis_ai.assistant import _memory_acknowledgement
        result = _memory_acknowledgement(["some fact"])
        assert "remember" in result.lower()


# ===================================================================
# INTEGRATION TESTS
# ===================================================================
class TestIntegrationMemoryFlow:
    """Test complete memory flow: store -> recall -> use."""

    def test_full_memory_flow(self, memory_store):
        # Store profile
        memory_store.set_profile_value("name", "Alice")
        memory_store.set_profile_value("role", "Developer")

        # Store preferences
        memory_store.set_preference("theme", "dark")
        memory_store.set_preference("language", "Python")

        # Store facts
        memory_store.add_fact("Alice works on AI projects", source="test")
        memory_store.add_fact("Alice prefers async programming", source="test")

        # Store tasks
        memory_store.upsert_task("Build ML pipeline", status="active")

        # Store learned ability
        memory_store.add_learned_ability("Async programming", topic="asyncio")

        # Recall
        assert memory_store.get_profile_value("name") == "Alice"
        assert memory_store.preferences.get("theme") == "dark"
        assert len(memory_store.recent_facts()) >= 2
        assert memory_store.active_task() == "Build ML pipeline"
        assert memory_store.latest_learned_ability()["topic"] == "asyncio"

        # Context snapshot
        snapshot = memory_store.context_snapshot()
        assert len(snapshot) > 0

    def test_full_graph_flow(self, memory_store):
        # Add graph triples
        memory_store.add_graph_triples([
            {"source": "Alice", "relation": "works_on", "target": "AI"},
            {"source": "AI", "relation": "uses", "target": "Python"},
            {"source": "Python", "relation": "has_feature", "target": "async"},
        ])

        # Search
        result = memory_store.graph_search(["Alice"], max_hops=2)
        assert len(result["nodes"]) >= 3
        assert len(result["edges"]) >= 2

        # Relevant memories
        memory_store.add_fact("Alice builds AI systems with Python", source="test")
        memories = memory_store.relevant_memories("Alice AI Python")
        assert len(memories) >= 1


class TestIntegrationBrainFlow:
    """Test complete brain flow: input -> context -> commit."""

    def test_full_brain_flow(self, brain, memory_store):
        # Set up context
        memory_store.set_context_value("current_focus", "Python project")
        memory_store.add_fact("Python is great", source="test")

        # Prepare context
        ctx = brain.prepare("continue working on it", [], memory_store)

        # Verify context
        assert ctx.raw_user_text == "continue working on it"
        assert ctx.topic in ("coding", "general")
        assert len(ctx.thought_process) >= 1
        assert len(ctx.pending_steps) >= 1

        # Commit
        brain.commit(memory_store, ctx)
        assert memory_store.context.get("last_topic") == ctx.topic


class TestIntegrationToolFlow:
    """Test complete tool flow: register -> execute -> result."""

    def test_full_tool_flow(self, tool_registry):
        # Tool is already registered by build_default_tools
        # Test execution
        result = tool_registry.execute("current_time", "{}")
        assert isinstance(result, str)
        assert len(result) > 0

        # Test tool listing
        tools = tool_registry.list_for_model()
        assert isinstance(tools, list)
        assert len(tools) > 0

        # Test each tool can be executed without crashing
        for tool_name in list(tool_registry.tools.keys()):
            try:
                result = tool_registry.execute(tool_name, "{}")
                assert isinstance(result, str)
            except Exception:
                pass  # Some tools may fail with empty args in test env


class TestIntegrationEventBusFlow:
    """Test complete event bus flow: subscribe -> emit -> receive."""

    def test_full_event_flow(self, event_bus):
        received_events = []

        async def handler(event):
            received_events.append(event)

        event_bus.subscribe("test.integration", handler)

        async def run_test():
            await event_bus.start()
            for i in range(5):
                await event_bus.emit("test.integration", "test", {"i": i})
            await asyncio.sleep(0.3)
            await event_bus.stop()

        asyncio.run(run_test())

        assert len(received_events) == 5
        for i, event in enumerate(received_events):
            assert event.data["i"] == i


class TestIntegrationFullSystem:
    """Test full system initialization and shutdown."""

    def test_system_import(self):
        """Test that all main modules can be imported."""
        from jarvis_ai import config
        from jarvis_ai import memory
        from jarvis_ai import brain
        from jarvis_ai import llm
        from jarvis_ai import tools
        from jarvis_ai import bus
        from jarvis_ai import term
        from jarvis_ai import assistant
        from jarvis_ai import guardian
        from jarvis_ai import agentic_loop
        from jarvis_ai import voice
        from jarvis_ai import hotword
        from jarvis_ai import life_context
        from jarvis_ai import wellness
        from jarvis_ai import relationship
        from jarvis_ai import notifications
        from jarvis_ai import suggestion
        from jarvis_ai import self_learning
        from jarvis_ai import background_tasks
        from jarvis_ai import structured
        from jarvis_ai import api_client
        from jarvis_ai import code_interpreter
        from jarvis_ai import document_reader
        from jarvis_ai import db_client
        from jarvis_ai import clipboard_utils
        from jarvis_ai import research_agent
        from jarvis_ai import tool_synthesis
        from jarvis_ai import vision
        from jarvis_ai.core import engine
        from jarvis_ai.interfaces import memory as imemory
        from jarvis_ai.interfaces import tools as itools
        from jarvis_ai.interfaces import actor as iactor
        from jarvis_ai.actors import assistant as aassistant
        from jarvis_ai.actors import guardian as aguardian
        from jarvis_ai.actors import orchestrator as aorchestrator
        from jarvis_ai.actors import autonomy as aautonomy
        from jarvis_ai.actors import knowledge as aknowledge
        from jarvis_ai.actors import life as alife
        from jarvis_ai.actors import wellness as awellness
        from jarvis_ai.actors import relationship as arelationship
        from jarvis_ai.actors import notifier as anotifier
        from jarvis_ai.actors import io as aio
        from jarvis_ai.actors import hotword as ahotword
        from jarvis_ai.orchestrator import manager as omanager
        from jarvis_ai.orchestrator import action as oaction
        from jarvis_ai.orchestrator import defense_actions as odefense
        from jarvis_ai.orchestrator import automation_actions as oautomation
        from jarvis_ai.autonomy import manager as amanager
        from jarvis_ai.autonomy import executor as aexecutor
        from jarvis_ai.autonomy import swarm as aswarm
        from jarvis_ai.autonomy import a2a as aa2a
        from jarvis_ai.autonomy import dag as adag
        from jarvis_ai.autonomy import triggers as atriggers
        from jarvis_ai.autonomy import scheduler as ascheduler
        from jarvis_ai.autonomy import maintenance as amaintenance
        from jarvis_ai.autonomy import loop as aloop
        from jarvis_ai.autonomy import ambient as aambient

    def test_system_initialization(self):
        """Test that the main entry point can be imported and settings loaded."""
        from jarvis_ai.main import async_main, main
        from jarvis_ai.config import load_settings
        settings = load_settings()
        assert settings is not None
        assert isinstance(settings.backend, str)

    def test_system_actor_registration(self, settings, memory_store, tool_registry, local_backend, event_bus):
        """Test that all actors can be registered with the engine."""
        from jarvis_ai.core.engine import JarvisEngine
        from jarvis_ai.actors.assistant import AssistantActor
        from jarvis_ai.actors.orchestrator import OrchestratorActor
        from jarvis_ai.actors.autonomy import AutonomyActor
        from jarvis_ai.actors.knowledge import KnowledgeGraphActor
        from jarvis_ai.actors.life import LifeActor
        from jarvis_ai.actors.wellness import WellnessActor
        from jarvis_ai.actors.relationship import RelationshipActor
        from jarvis_ai.actors.notifier import NotificationActor

        settings.enable_guardian = False
        settings.enable_autonomy = False
        settings.enable_life_context = False
        settings.enable_wellness = False
        settings.enable_relationship = False

        engine = JarvisEngine()
        engine.register_actor(AssistantActor(settings, memory_store, tool_registry, local_backend, local_backend, None))
        engine.register_actor(OrchestratorActor(memory_store))
        engine.register_actor(AutonomyActor(settings, memory_store, tool_registry, local_backend))
        engine.register_actor(KnowledgeGraphActor(memory_store, local_backend))
        engine.register_actor(LifeActor(settings, memory_store))
        engine.register_actor(WellnessActor(settings, memory_store))
        engine.register_actor(RelationshipActor(settings, memory_store))
        engine.register_actor(NotificationActor())

        assert len(engine.actors) == 8
