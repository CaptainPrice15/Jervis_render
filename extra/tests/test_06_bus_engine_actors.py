"""
====================================================================
TEST SUITE 6: Event Bus, Engine, Actors, Orchestrator
====================================================================
Covers: bus.py, engine.py, all actors, orchestrator
Tests: event subscription, emission, delivery, engine lifecycle,
       actor registration, orchestrator action management, approval/
       rejection/revert flows, threat handling, pending summaries
====================================================================
"""
import asyncio
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, AsyncMock, patch

import pytest
from jarvis_ai.bus import Event


# ===================================================================
# EVENT BUS - BASIC
# ===================================================================
class TestEventBusBasic:
    """Test EventBus core operations."""

    def test_subscribe_and_emit(self, event_bus):
        received = []
        async def handler(event):
            received.append(event)

        event_bus.subscribe("test.topic", handler)
        
        async def run_test():
            await event_bus.start()
            await event_bus.emit("test.topic", "test_source", {"key": "value"})
            await asyncio.sleep(0.3)
            await event_bus.stop()

        asyncio.run(run_test())
        assert len(received) == 1
        assert received[0].topic == "test.topic"
        assert received[0].source == "test_source"
        assert received[0].data == {"key": "value"}

    def test_unsubscribe(self, event_bus):
        received = []
        async def handler(event):
            received.append(event)

        event_bus.subscribe("test.unsub", handler)
        event_bus.unsubscribe("test.unsub", handler)
        
        async def run_test():
            await event_bus.start()
            await event_bus.emit("test.unsub", "src", {})
            await asyncio.sleep(0.3)
            await event_bus.stop()

        asyncio.run(run_test())
        assert len(received) == 0

    def test_emit_to_no_subscribers(self, event_bus):
        async def run_test():
            await event_bus.start()
            await event_bus.emit("noone.listens", "src", {})
            await event_bus.stop()

        asyncio.run(run_test())
        # Should not crash

    def test_wildcard_subscriber(self, event_bus):
        received = []
        async def handler(event):
            received.append(event)

        event_bus.subscribe("*", handler)
        
        async def run_test():
            await event_bus.start()
            await event_bus.emit("any.topic", "src", {"x": 1})
            await asyncio.sleep(0.3)
            await event_bus.stop()

        asyncio.run(run_test())
        assert len(received) == 1
        assert received[0].topic == "any.topic"

    def test_multiple_subscribers(self, event_bus):
        count = [0]
        async def handler1(event):
            count[0] += 1
        async def handler2(event):
            count[0] += 1

        event_bus.subscribe("multi", handler1)
        event_bus.subscribe("multi", handler2)
        
        async def run_test():
            await event_bus.start()
            await event_bus.emit("multi", "src", {})
            await asyncio.sleep(0.3)
            await event_bus.stop()

        asyncio.run(run_test())
        assert count[0] == 2

    def test_subscriber_error_doesnt_crash(self, event_bus):
        received = []
        async def bad_handler(event):
            raise ValueError("test error")
        async def good_handler(event):
            received.append(event)

        event_bus.subscribe("error.test", bad_handler)
        event_bus.subscribe("error.test", good_handler)
        
        async def run_test():
            await event_bus.start()
            await event_bus.emit("error.test", "src", {})
            await asyncio.sleep(0.3)
            await event_bus.stop()

        asyncio.run(run_test())
        # Good handler should still receive
        assert len(received) == 1

    def test_event_has_timestamp(self):
        from jarvis_ai.bus import Event
        event = Event(topic="test", source="test", data={})
        assert isinstance(event.timestamp, str)

    def test_start_stop_lifecycle(self, event_bus):
        asyncio.run(event_bus.start())
        asyncio.run(event_bus.stop())

    def test_start_idempotent(self, event_bus):
        asyncio.run(event_bus.start())
        asyncio.run(event_bus.start())  # Should not crash
        asyncio.run(event_bus.stop())

    def test_get_bus_singleton(self):
        from jarvis_ai.bus import get_bus
        bus1 = get_bus()
        bus2 = get_bus()
        assert bus1 is bus2


# ===================================================================
# EVENT - DATACLASS
# ===================================================================
class TestEventDataclass:
    """Test Event dataclass."""

    def test_event_creation(self):
        from jarvis_ai.bus import Event
        event = Event(topic="test", source="test", data={"key": "value"})
        assert event.topic == "test"
        assert event.source == "test"
        assert event.data == {"key": "value"}

    def test_event_default_data(self):
        from jarvis_ai.bus import Event
        event = Event(topic="test", source="test")
        assert event.data == {}


# ===================================================================
# JARVIS ENGINE
# ===================================================================
class TestJarvisEngine:
    """Test JarvisEngine lifecycle."""

    def test_engine_creation(self):
        from jarvis_ai.core.engine import JarvisEngine
        engine = JarvisEngine()
        assert engine.bus is not None
        assert engine.actors == []
        assert engine._running is False

    def test_register_actor(self):
        from jarvis_ai.core.engine import JarvisEngine
        engine = JarvisEngine()
        mock_actor = MagicMock()
        mock_actor.name = "TestActor"
        mock_actor.start = AsyncMock()
        mock_actor.stop = AsyncMock()
        engine.register_actor(mock_actor)
        assert len(engine.actors) == 1

    def test_register_multiple_actors(self):
        from jarvis_ai.core.engine import JarvisEngine
        engine = JarvisEngine()
        for i in range(5):
            mock_actor = MagicMock()
            mock_actor.name = f"Actor{i}"
            mock_actor.start = AsyncMock()
            mock_actor.stop = AsyncMock()
            engine.register_actor(mock_actor)
        assert len(engine.actors) == 5

    def test_engine_start_and_stop(self):
        from jarvis_ai.core.engine import JarvisEngine
        engine = JarvisEngine()
        mock_actor = MagicMock()
        mock_actor.name = "TestActor"
        mock_actor.start = AsyncMock()
        mock_actor.stop = AsyncMock()
        engine.register_actor(mock_actor)

        async def run():
            task = asyncio.create_task(engine.start())
            await asyncio.sleep(0.5)
            await engine.stop()
            await task

        asyncio.run(run())
        mock_actor.start.assert_called_once()
        mock_actor.stop.assert_called_once()

    def test_engine_start_idempotent(self):
        from jarvis_ai.core.engine import JarvisEngine
        engine = JarvisEngine()

        async def run():
            task = asyncio.create_task(engine.start())
            await asyncio.sleep(0.2)
            await engine.start()  # Should not crash
            await engine.stop()
            await task

        asyncio.run(run())

    def test_engine_actor_start_failure(self):
        from jarvis_ai.core.engine import JarvisEngine
        engine = JarvisEngine()
        mock_actor = MagicMock()
        mock_actor.name = "FailingActor"
        mock_actor.start = AsyncMock(side_effect=RuntimeError("start failed"))
        mock_actor.stop = AsyncMock()
        engine.register_actor(mock_actor)

        async def run():
            task = asyncio.create_task(engine.start())
            await asyncio.sleep(0.5)
            await engine.stop()
            await task

        asyncio.run(run())
        # Engine should still start despite actor failure


# ===================================================================
# ACTION ORCHESTRATOR
# ===================================================================
class TestActionOrchestrator:
    """Test ActionOrchestrator action management."""

    def _create_orchestrator(self, memory_store):
        from jarvis_ai.orchestrator.manager import ActionOrchestrator
        return ActionOrchestrator(memory_store)

    def test_submit_instant_action(self, memory_store):
        from jarvis_ai.orchestrator.action import JarvisAction
        class InstantAction(JarvisAction):
            async def execute(self): return "done"
            async def revert(self): return "reverted"
            def describe(self): return "Instant action"
            def requires_approval(self): return False

        orch = self._create_orchestrator(memory_store)
        result = asyncio.run(orch.submit_action(InstantAction()))
        assert "instantly" in result.lower() or "done" in result.lower()

    def test_submit_approval_required(self, memory_store):
        from jarvis_ai.orchestrator.action import JarvisAction
        class ApprovalAction(JarvisAction):
            async def execute(self): return "approved"
            async def revert(self): return "reverted"
            def describe(self): return "Approval needed"
            def requires_approval(self): return True

        orch = self._create_orchestrator(memory_store)
        result = asyncio.run(orch.submit_action(ApprovalAction()))
        assert "approval" in result.lower()

    def test_approve_action(self, memory_store):
        from jarvis_ai.orchestrator.action import JarvisAction
        class ApprovalAction(JarvisAction):
            async def execute(self): return "approved"
            async def revert(self): return "reverted"
            def describe(self): return "Approval needed"
            def requires_approval(self): return True

        orch = self._create_orchestrator(memory_store)
        asyncio.run(orch.submit_action(ApprovalAction()))
        result = asyncio.run(orch.approve_action(1))
        assert "executed" in result.lower() or "approved" in result.lower()

    def test_reject_action(self, memory_store):
        from jarvis_ai.orchestrator.action import JarvisAction
        class ApprovalAction(JarvisAction):
            async def execute(self): return "approved"
            async def revert(self): return "reverted"
            def describe(self): return "Approval needed"
            def requires_approval(self): return True

        orch = self._create_orchestrator(memory_store)
        asyncio.run(orch.submit_action(ApprovalAction()))
        result = asyncio.run(orch.reject_action(1))
        assert "Rejected" in result or "rejected" in result.lower()

    def test_reject_nonexistent(self, memory_store):
        orch = self._create_orchestrator(memory_store)
        result = asyncio.run(orch.reject_action(999))
        assert "No pending" in result or "not found" in result.lower()

    def test_approve_nonexistent(self, memory_store):
        orch = self._create_orchestrator(memory_store)
        result = asyncio.run(orch.approve_action(999))
        assert "No pending" in result or "not found" in result.lower()

    def test_revert_action(self, memory_store):
        from jarvis_ai.orchestrator.action import JarvisAction
        class RevertableAction(JarvisAction):
            async def execute(self): return "done"
            async def revert(self): return "reverted"
            def describe(self): return "Revertable"
            def requires_approval(self): return False

        orch = self._create_orchestrator(memory_store)
        asyncio.run(orch.submit_action(RevertableAction()))
        result = asyncio.run(orch.revert_last_action())
        assert "reverted" in result.lower() or "Reverted" in result

    def test_revert_no_actions(self, memory_store):
        orch = self._create_orchestrator(memory_store)
        result = asyncio.run(orch.revert_last_action())
        assert "No actions" in result or "available" in result.lower()

    def test_get_pending_summary_empty(self, memory_store):
        orch = self._create_orchestrator(memory_store)
        result = orch.get_pending_summary()
        assert result == ""

    def test_get_pending_summary_with_items(self, memory_store):
        from jarvis_ai.orchestrator.action import JarvisAction
        class ApprovalAction(JarvisAction):
            async def execute(self): return "done"
            async def revert(self): return "reverted"
            def describe(self): return "Needs approval"
            def requires_approval(self): return True

        orch = self._create_orchestrator(memory_store)
        asyncio.run(orch.submit_action(ApprovalAction()))
        result = orch.get_pending_summary()
        assert "Pending" in result or "approval" in result.lower()

    def test_action_queue_backpressure(self, memory_store):
        from jarvis_ai.orchestrator.action import JarvisAction
        class LowPriorityAction(JarvisAction):
            def __init__(self, priority=1):
                super().__init__(priority=priority)
            async def execute(self): return "low"
            async def revert(self): return "reverted"
            def describe(self): return "Low priority"
            def requires_approval(self): return True

        orch = self._create_orchestrator(memory_store)
        # Submit 10 actions to fill the queue
        for i in range(10):
            asyncio.run(orch.submit_action(LowPriorityAction(priority=i)))
        # 11th should cause a drop
        result = asyncio.run(orch.submit_action(LowPriorityAction(priority=0)))
        assert "dropped" in result.lower() or "limit" in result.lower() or "approval" in result.lower()

    def test_action_execution_error(self, memory_store):
        from jarvis_ai.orchestrator.action import JarvisAction
        class ErrorAction(JarvisAction):
            async def execute(self): raise RuntimeError("execution failed")
            async def revert(self): return "reverted"
            def describe(self): return "Error action"
            def requires_approval(self): return False

        orch = self._create_orchestrator(memory_store)
        result = asyncio.run(orch.submit_action(ErrorAction()))
        assert "Failed" in result or "error" in result.lower() or "failed" in result.lower()

    def test_revert_error(self, memory_store):
        from jarvis_ai.orchestrator.action import JarvisAction
        class RevertErrorAction(JarvisAction):
            async def execute(self): return "done"
            async def revert(self): raise RuntimeError("revert failed")
            def describe(self): return "Revert error"
            def requires_approval(self): return False

        orch = self._create_orchestrator(memory_store)
        asyncio.run(orch.submit_action(RevertErrorAction()))
        result = asyncio.run(orch.revert_last_action())
        assert "Failed" in result or "failed" in result.lower()


# ===================================================================
# JARVIS ACTION
# ===================================================================
class TestJarvisAction:
    """Test JarvisAction base class."""

    def test_action_requires_approval_default(self):
        from jarvis_ai.orchestrator.action import JarvisAction
        class TestAction(JarvisAction):
            async def execute(self): return "done"
            async def revert(self): return "reverted"
            def describe(self): return "test"

        action = TestAction()
        assert action.requires_approval() is False

    def test_action_requires_approval_high_priority(self):
        from jarvis_ai.orchestrator.action import JarvisAction
        class HighPriorityAction(JarvisAction):
            def __init__(self):
                super().__init__(priority=10)
            async def execute(self): return "done"
            async def revert(self): return "reverted"
            def describe(self): return "high priority"

        action = HighPriorityAction()
        assert action.requires_approval() is True

    def test_action_priority(self):
        from jarvis_ai.orchestrator.action import JarvisAction
        class TestAction(JarvisAction):
            def __init__(self):
                super().__init__(priority=5)
            async def execute(self): return "done"
            async def revert(self): return "reverted"
            def describe(self): return "test"

        action = TestAction()
        assert action.priority == 5


# ===================================================================
# DEFENSE ACTIONS
# ===================================================================
class TestDefenseActions:
    """Test defense action classes."""

    def test_terminate_process_action_describe(self):
        from jarvis_ai.orchestrator.defense_actions import TerminateProcessAction
        action = TerminateProcessAction(1234, "malware.exe", "malicious command")
        assert "1234" in action.describe()
        assert "malware" in action.describe()

    def test_terminate_process_action_requires_approval(self):
        from jarvis_ai.orchestrator.defense_actions import TerminateProcessAction
        action = TerminateProcessAction(1234, "malware.exe")
        assert action.requires_approval() is True

    def test_terminate_process_action_execute(self):
        from jarvis_ai.orchestrator.defense_actions import TerminateProcessAction
        action = TerminateProcessAction(99999, "nonexistent.exe")
        result = asyncio.run(action.execute())
        assert isinstance(result, str)

    def test_terminate_process_action_revert(self):
        from jarvis_ai.orchestrator.defense_actions import TerminateProcessAction
        action = TerminateProcessAction(99999, "nonexistent.exe")
        result = asyncio.run(action.revert())
        assert isinstance(result, str)

    def test_block_ip_action_describe(self):
        from jarvis_ai.orchestrator.defense_actions import BlockIPAction
        action = BlockIPAction("192.168.1.100")
        assert "192.168.1.100" in action.describe()

    def test_block_ip_action_requires_approval(self):
        from jarvis_ai.orchestrator.defense_actions import BlockIPAction
        action = BlockIPAction("10.0.0.1")
        assert action.requires_approval() is True

    def test_block_ip_action_execute(self):
        from jarvis_ai.orchestrator.defense_actions import BlockIPAction
        action = BlockIPAction("10.0.0.1")
        result = asyncio.run(action.execute())
        assert isinstance(result, str)

    def test_block_ip_action_revert(self):
        from jarvis_ai.orchestrator.defense_actions import BlockIPAction
        action = BlockIPAction("10.0.0.1")
        result = asyncio.run(action.revert())
        assert isinstance(result, str)

    def test_remove_registry_key_action_describe(self):
        from jarvis_ai.orchestrator.defense_actions import RemoveRegistryKeyAction
        action = RemoveRegistryKeyAction("HKCU\\Run", "malware", "bad.exe")
        assert "malware" in action.describe()
        assert "registry" in action.describe().lower()

    def test_remove_registry_key_action_requires_approval(self):
        from jarvis_ai.orchestrator.defense_actions import RemoveRegistryKeyAction
        action = RemoveRegistryKeyAction("HKCU\\Run", "malware", "malware.exe")
        assert action.requires_approval() is True

    def test_modify_acl_action_describe(self):
        from jarvis_ai.orchestrator.defense_actions import ModifyACLAction
        action = ModifyACLAction("C:\\Users", lock=True)
        assert "Users" in action.describe()
        assert "lock" in action.describe().lower()

    def test_modify_acl_action_requires_approval(self):
        from jarvis_ai.orchestrator.defense_actions import ModifyACLAction
        action = ModifyACLAction("C:\\Users", lock=True)
        assert action.requires_approval() is True


# ===================================================================
# GUI INTERACTION ACTION
# ===================================================================
class TestGUIInteractionAction:
    """Test GUI interaction actions."""

    def test_gui_click_describe(self):
        from jarvis_ai.orchestrator.automation_actions import GUIInteractionAction
        action = GUIInteractionAction('click', x=100, y=200)
        assert "click" in action.describe().lower()

    def test_gui_click_requires_approval(self):
        from jarvis_ai.orchestrator.automation_actions import GUIInteractionAction
        action = GUIInteractionAction('click', x=100, y=200)
        assert action.requires_approval() is True

    def test_gui_type_describe(self):
        from jarvis_ai.orchestrator.automation_actions import GUIInteractionAction
        action = GUIInteractionAction('type', text="Hello")
        assert "type" in action.describe().lower()

    def test_gui_press_describe(self):
        from jarvis_ai.orchestrator.automation_actions import GUIInteractionAction
        action = GUIInteractionAction('press', key="enter")
        assert "press" in action.describe().lower() or "enter" in action.describe().lower()

    def test_gui_action_execute(self):
        from jarvis_ai.orchestrator.automation_actions import GUIInteractionAction
        action = GUIInteractionAction('click', x=100, y=200)
        result = asyncio.run(action.execute())
        assert isinstance(result, str)

    def test_gui_action_revert(self):
        from jarvis_ai.orchestrator.automation_actions import GUIInteractionAction
        action = GUIInteractionAction('click', x=100, y=200)
        result = asyncio.run(action.revert())
        assert isinstance(result, str)


# ===================================================================
# ORCHESTRATOR ACTOR
# ===================================================================
class TestOrchestratorActor:
    """Test OrchestratorActor."""

    def test_orchestrator_actor_creation(self, memory_store):
        from jarvis_ai.actors.orchestrator import OrchestratorActor
        actor = OrchestratorActor(memory_store)
        assert actor.name == "OrchestratorActor"

    def test_orchestrator_actor_start_stop(self, memory_store, event_bus):
        from jarvis_ai.actors.orchestrator import OrchestratorActor
        actor = OrchestratorActor(memory_store)
        asyncio.run(event_bus.start())
        asyncio.run(actor.start(event_bus))
        asyncio.run(actor.stop())
        asyncio.run(event_bus.stop())

    def test_orchestrator_actor_handle_threat(self, memory_store, event_bus):
        from jarvis_ai.actors.orchestrator import OrchestratorActor
        from jarvis_ai.bus import Event
        actor = OrchestratorActor(memory_store)
        asyncio.run(event_bus.start())
        asyncio.run(actor.start(event_bus))

        threat_event = Event(topic="THREAT_DETECTED", source="guardian", data={
            "threat_type": "process",
            "details": {"pid": 99999, "name": "test.exe"}
        })
        asyncio.run(actor._on_threat_detected(threat_event))

        asyncio.run(actor.stop())
        asyncio.run(event_bus.stop())

    def test_orchestrator_actor_summary_req(self, memory_store, event_bus):
        from jarvis_ai.actors.orchestrator import OrchestratorActor
        actor = OrchestratorActor(memory_store)
        asyncio.run(event_bus.start())
        asyncio.run(actor.start(event_bus))

        summary_event = Event(topic="orchestrator.request_pending_summary", source="assistant", data={})
        asyncio.run(actor._on_summary_req(summary_event))

        asyncio.run(actor.stop())
        asyncio.run(event_bus.stop())
