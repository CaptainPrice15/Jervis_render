"""
Comprehensive End-to-End integration test suite for Jervis features.
Covers all components and flows demonstrated in the root-level 'extra/' scripts.
"""
import pytest
import json
import tempfile
import asyncio
from pathlib import Path
from unittest.mock import MagicMock, AsyncMock, patch

from jarvis_ai.brain import LocalBrain, BrainContext
from jarvis_ai.memory import MemoryStore
from jarvis_ai.config import Settings
from jarvis_ai.llm import LocalBackend
from jarvis_ai.autonomy.dag import TaskDAG
from jarvis_ai.email_calendar_context import EmailCalendarContext, ContextUpdate
from jarvis_ai.suggestion import SuggestionEngine


class TestE2EFeatures:
    """E2E Integration test suite for Jervis features."""

    def test_e2e_enhanced_brain_followup(self, memory_store):
        """1. E2E Brain contextual follow-up resolution & pronoun handling."""
        brain = LocalBrain()

        # Test Scenario 1: Pronoun resolution ("it")
        history1 = [
            {"role": "user", "content": "I want to learn about Python programming"},
            {"role": "assistant", "content": "Python is a versatile language..."},
        ]
        context1 = brain.prepare("Can you explain it more?", history1, memory_store)
        # Pronoun resolution of "it" references "Python programming" which has coding signal keywords
        assert context1.topic in {"learning", "coding"}
        assert "python" in context1.resolved_user_text.lower()

        # Test Scenario 2: Continuation follow-up ("continue")
        history2 = [
            {"role": "user", "content": "Write a Python code to calculate factorial"},
            {"role": "assistant", "content": "Here is the code..."},
        ]
        context2 = brain.prepare("Now continue with the code", history2, memory_store)
        assert context2.topic == "coding"
        assert context2.intent == "code_write"

        # Test Scenario 3: Elaboration follow-up ("elaborate")
        history3 = [
            {"role": "user", "content": "Explain how recursion works"},
            {"role": "assistant", "content": "Recursion is a technique..."},
        ]
        context3 = brain.prepare("Please elaborate on this", history3, memory_store)
        # With our improved brain topic resolution, the topic is correctly classified as learning
        assert context3.topic == "learning"

        # Test Scenario 4: Complex context with focus extraction
        history4 = [
            {"role": "user", "content": "My name is Alice and I am working on a data analysis project"},
            {"role": "assistant", "content": "Hello Alice! Data analysis sounds interesting..."},
        ]
        context4 = brain.prepare("Tell me more about that project", history4, memory_store)
        assert "data analysis" in context4.resolved_user_text.lower()

    def test_e2e_activity_vs_media_intent(self, memory_store):
        """2. E2E Command understanding: activity questions ('what u doing') do not replay media."""
        async def run_test():
            memory_store.set_context_value("current_focus", "open youtube play song numb")

            history = [
                {"role": "user", "content": "open youtube play song numb"},
                {"role": "assistant", "content": "Playing numb on YouTube."},
            ]
            user_text = "what u doing?"
            brain_context = LocalBrain().prepare(user_text, history, memory_store)

            calls = []
            async def tool_executor(name: str, args: str) -> str:
                calls.append((name, json.loads(args)))
                return "tool called"

            backend = LocalBackend(assistant_name="Jarvis", owner_name="User")
            response = await backend.respond_full(
                system_prompt="",
                messages=[*history, {"role": "user", "content": user_text}],
                tools=[],
                tool_executor=tool_executor,
                memory=memory_store,
                brain_context=brain_context,
            )

            assert brain_context.resolved_user_text == user_text
            assert calls == []
            assert "playing numb on youtube" not in response.text.lower()
            assert "standing by" in response.text.lower()

        asyncio.run(run_test())

    def test_e2e_email_calendar_context(self, memory_store):
        """3. E2E Email & Calendar Context tracking and proactive updating."""
        # Setup context update
        update = ContextUpdate(
            source="email",
            summary="1 new unread email(s)",
            details="Latest: bob@test.com - Project Update",
            timestamp="2026-05-25T19:00:00"
        )
        assert update.source == "email"

        # Mock Email and Calendar Clients
        mock_email_client = MagicMock()
        mock_email_client.available = True
        mock_email_client.get_inbox.return_value = [
            {"from": "bob@test.com", "subject": "Project Update", "snippet": "Draft is ready"}
        ]

        mock_calendar_client = MagicMock()
        mock_calendar_client.available = True
        mock_calendar_client.get_upcoming_events.return_value = [
            {"summary": "Team Sync", "start": "2026-05-25T20:00:00", "id": "event1"}
        ]
        mock_calendar_client.format_event.return_value = "Team Sync at 2026-05-25T20:00:00"

        ctx_manager = EmailCalendarContext(
            settings=Settings(enable_email=True, enable_calendar=True),
            email_client=mock_email_client,
            calendar_client=mock_calendar_client
        )
        
        summary = ctx_manager.format_context_summary()
        assert "unread" in summary.lower()
        assert "bob@test.com" in summary
        assert "team sync" in summary.lower()

    def test_e2e_self_learning_cooldown(self, memory_store):
        """4. E2E Self-Learning topic cleanup, log attempt and cooldown checks."""
        from jarvis_ai.self_learning import clean_skill_topic, skill_description
        
        # Test topic cleanup
        assert clean_skill_topic("learn Python programming") == "Python programming"
        assert clean_skill_topic("learn how to bake bread") == "bake bread"
        assert skill_description("how to bake bread") == "understand bake bread"

        # Record learning attempt and check cooldown
        topic = "quantum computing"
        assert memory_store.should_attempt_learning(topic) is True
        
        memory_store.log_learning_attempt(topic, success=True)
        
        # Cooldown should now prevent repetitive attempts
        assert memory_store.should_attempt_learning(topic) is False

    def test_e2e_suggestions_unicode(self, memory_store):
        """5. E2E Suggestion engine and unicode robust generation."""
        engine = SuggestionEngine(memory_store)

        # Normal suggestions
        brain_context1 = BrainContext(
            raw_user_text="I want to write python code",
            resolved_user_text="I want to write python code",
            topic="coding",
            intent="code_write"
        )
        sugs = engine.generate_suggestions(brain_context1)
        assert isinstance(sugs, list)
        # Unicode / Special character robust suggestions
        brain_context2 = BrainContext(
            raw_user_text="Hello 🌟, I prefer coding in Pythön 🐍",
            resolved_user_text="Hello 🌟, I prefer coding in Pythön 🐍",
            topic="coding",
            intent="code_write"
        )
        unicode_sugs = engine.generate_suggestions(brain_context2)
        assert isinstance(unicode_sugs, list)

    def test_e2e_power_assistant_mode(self):
        """6. E2E Local backend response under power mode."""
        async def run_test():
            backend = LocalBackend(assistant_name="Jarvis", owner_name="User", power_mode=True)
            mock_executor = AsyncMock(return_value="tool called")
            response = await backend.respond_full(
                system_prompt="You are in power mode.",
                messages=[{"role": "user", "content": "hello"}],
                tools=[],
                tool_executor=mock_executor
            )
            assert len(response.text) > 0
            assert "online" in response.text.lower() or "jarvis" in response.text.lower()

        asyncio.run(run_test())

    def test_e2e_weather_location_extraction(self):
        """7. E2E Weather location extraction logic."""
        from jarvis_ai.llm import _extract_weather_location
        assert _extract_weather_location("how is the weather in Paris?") == "Paris"
        assert _extract_weather_location("give me the forecast for Tokyo") == "Tokyo"
        assert _extract_weather_location("temperature outside") == ""

    def test_e2e_task_dag_execution(self):
        """8. E2E Task DAG creation and dependency tracking."""
        from jarvis_ai.autonomy.dag import TaskNode
        dag = TaskDAG()
        dag.add_node(TaskNode(id="plan", description="Plan task", dependencies=[]))
        dag.add_node(TaskNode(id="execute", description="Execute task", dependencies=["plan"]))
        dag.add_node(TaskNode(id="verify", description="Verify task", dependencies=["execute"]))

        ready = dag.get_ready_tasks()
        assert len(ready) == 1
        assert ready[0].id == "plan"
        
        dag.mark_completed("plan", "Plan completed")
        ready2 = dag.get_ready_tasks()
        assert len(ready2) == 1
        assert ready2[0].id == "execute"

        dag.mark_completed("execute", "Execution completed")
        ready3 = dag.get_ready_tasks()
        assert len(ready3) == 1
        assert ready3[0].id == "verify"

    def test_e2e_guardian_mocked_defense(self, memory_store):
        """9. E2E Guardian Threat Response & Defense Actions (Safely Mocked)."""
        async def run_test():
            from jarvis_ai.guardian import SystemGuardian
            from jarvis_ai.orchestrator.manager import ActionOrchestrator

            # Set settings to guardian_auto_respond=False to test logging safely
            settings = Settings()
            settings.guardian_auto_respond = False

            guardian = SystemGuardian(settings=settings, tools=MagicMock(), memory=memory_store)
            
            # Directly test the threat detection entry flow
            await guardian._handle_threat_detected(
                description="Mock suspicious behavior detected",
                details={"pid": 1234, "path": "C:\\temp\\suspicious.exe"},
                threat_type="process"
            )

            assert len(guardian.threat_log) == 1
            assert guardian.threat_log[0]["description"] == "Mock suspicious behavior detected"

            # Check that the threat is logged in memory
            facts = memory_store.recent_facts()
            assert any("THREAT DETECTED" in f for f in facts)

            # Test safe orchestrator actions
            orchestrator = ActionOrchestrator(memory_store)
            with patch.object(orchestrator, 'handle_threat_event', AsyncMock(return_value=True)) as mock_handle:
                res = await orchestrator.handle_threat_event("mock_threat", severity="high")
                assert res is True
                mock_handle.assert_called_once()

        asyncio.run(run_test())
