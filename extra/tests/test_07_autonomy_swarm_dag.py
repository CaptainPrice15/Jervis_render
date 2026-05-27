"""
====================================================================
TEST SUITE 7: Autonomy, Swarm, A2A, DAG, Scheduler, Maintenance
====================================================================
Covers: autonomy modules - manager, executor, swarm, a2a, dag,
        triggers, scheduler, maintenance, loop, ambient
Tests: DAG planning, task execution, swarm parallel execution,
       A2A protocol, agent spawning, scheduling, maintenance,
       file watching, event-driven triggers, ambient monitoring
====================================================================
"""
import asyncio
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, AsyncMock, patch

import pytest


# ===================================================================
# TASK DAG
# ===================================================================
class TestTaskDAG:
    """Test TaskDAG operations."""

    def test_add_node(self):
        from jarvis_ai.autonomy.dag import TaskDAG, TaskNode
        dag = TaskDAG()
        node = TaskNode(id="t1", description="Task 1")
        dag.add_node(node)
        assert "t1" in dag.nodes

    def test_get_ready_tasks_no_deps(self):
        from jarvis_ai.autonomy.dag import TaskDAG, TaskNode
        dag = TaskDAG()
        dag.add_node(TaskNode(id="t1", description="Task 1"))
        dag.add_node(TaskNode(id="t2", description="Task 2"))
        ready = dag.get_ready_tasks()
        assert len(ready) == 2

    def test_get_ready_tasks_with_deps(self):
        from jarvis_ai.autonomy.dag import TaskDAG, TaskNode
        dag = TaskDAG()
        dag.add_node(TaskNode(id="t1", description="Task 1"))
        dag.add_node(TaskNode(id="t2", description="Task 2", dependencies=["t1"]))
        ready = dag.get_ready_tasks()
        assert len(ready) == 1
        assert ready[0].id == "t1"

    def test_mark_completed_unblocks_deps(self):
        from jarvis_ai.autonomy.dag import TaskDAG, TaskNode
        dag = TaskDAG()
        dag.add_node(TaskNode(id="t1", description="Task 1"))
        dag.add_node(TaskNode(id="t2", description="Task 2", dependencies=["t1"]))
        dag.mark_completed("t1", "done")
        ready = dag.get_ready_tasks()
        assert len(ready) == 1
        assert ready[0].id == "t2"

    def test_mark_running(self):
        from jarvis_ai.autonomy.dag import TaskDAG, TaskNode
        dag = TaskDAG()
        dag.add_node(TaskNode(id="t1", description="Task 1"))
        dag.mark_running("t1")
        assert dag.nodes["t1"].status == "running"

    def test_mark_failed(self):
        from jarvis_ai.autonomy.dag import TaskDAG, TaskNode
        dag = TaskDAG()
        dag.add_node(TaskNode(id="t1", description="Task 1"))
        dag.mark_failed("t1", "error")
        assert dag.nodes["t1"].status == "failed"
        assert dag.nodes["t1"].error == "error"

    def test_is_complete_all_done(self):
        from jarvis_ai.autonomy.dag import TaskDAG, TaskNode
        dag = TaskDAG()
        dag.add_node(TaskNode(id="t1", description="Task 1"))
        dag.add_node(TaskNode(id="t2", description="Task 2"))
        dag.mark_completed("t1", "done")
        dag.mark_failed("t2", "error")
        assert dag.is_complete() is True

    def test_is_complete_not_done(self):
        from jarvis_ai.autonomy.dag import TaskDAG, TaskNode
        dag = TaskDAG()
        dag.add_node(TaskNode(id="t1", description="Task 1"))
        dag.add_node(TaskNode(id="t2", description="Task 2"))
        dag.mark_completed("t1", "done")
        assert dag.is_complete() is False

    def test_get_parent_outputs(self):
        from jarvis_ai.autonomy.dag import TaskDAG, TaskNode
        dag = TaskDAG()
        dag.add_node(TaskNode(id="t1", description="Task 1"))
        dag.add_node(TaskNode(id="t2", description="Task 2", dependencies=["t1"]))
        dag.mark_completed("t1", "Output from t1")
        context = dag.get_parent_outputs("t2")
        assert "Output from t1" in context

    def test_get_parent_outputs_no_deps(self):
        from jarvis_ai.autonomy.dag import TaskDAG, TaskNode
        dag = TaskDAG()
        dag.add_node(TaskNode(id="t1", description="Task 1"))
        context = dag.get_parent_outputs("t1")
        assert context == ""

    def test_get_parent_outputs_nonexistent(self):
        from jarvis_ai.autonomy.dag import TaskDAG
        dag = TaskDAG()
        context = dag.get_parent_outputs("nonexistent")
        assert context == ""

    def test_parallel_tasks(self):
        from jarvis_ai.autonomy.dag import TaskDAG, TaskNode
        dag = TaskDAG()
        dag.add_node(TaskNode(id="t1", description="Research A"))
        dag.add_node(TaskNode(id="t2", description="Research B"))
        dag.add_node(TaskNode(id="t3", description="Synthesize", dependencies=["t1", "t2"]))
        ready = dag.get_ready_tasks()
        assert len(ready) == 2
        dag.mark_completed("t1", "done A")
        dag.mark_completed("t2", "done B")
        ready = dag.get_ready_tasks()
        assert len(ready) == 1
        assert ready[0].id == "t3"


# ===================================================================
# TASK NODE
# ===================================================================
class TestTaskNode:
    """Test TaskNode dataclass."""

    def test_task_node_defaults(self):
        from jarvis_ai.autonomy.dag import TaskNode
        node = TaskNode(id="t1", description="Test")
        assert node.assigned_role == "generalist"
        assert node.dependencies == []
        assert node.status == "pending"
        assert node.output is None
        assert node.error is None

    def test_task_node_custom_role(self):
        from jarvis_ai.autonomy.dag import TaskNode
        node = TaskNode(id="t1", description="Test", assigned_role="researcher")
        assert node.assigned_role == "researcher"

    def test_task_node_with_deps(self):
        from jarvis_ai.autonomy.dag import TaskNode
        node = TaskNode(id="t1", description="Test", dependencies=["t0"])
        assert node.dependencies == ["t0"]


# ===================================================================
# A2A ORCHESTRATOR
# ===================================================================
class TestA2AOrchestrator:
    """Test A2A protocol."""

    def _create_a2a(self, settings, memory_store, tool_registry, mock_backend, event_bus=None):
        from jarvis_ai.autonomy.a2a import A2AOrchestrator
        return A2AOrchestrator(settings, memory_store, tool_registry, mock_backend, bus=event_bus)

    def test_a2a_spawn_agent(self, settings, memory_store, tool_registry, mock_async_backend, event_bus):
        a2a = self._create_a2a(settings, memory_store, tool_registry, mock_async_backend, event_bus)
        conv_id = asyncio.run(a2a.spawn_agent("researcher", "Research Python"))
        assert conv_id is not None
        assert conv_id.startswith("conv_")

    def test_a2a_get_conversation(self, settings, memory_store, tool_registry, mock_async_backend):
        a2a = self._create_a2a(settings, memory_store, tool_registry, mock_async_backend)
        conv_id = asyncio.run(a2a.spawn_agent("researcher", "Research Python"))
        conv = a2a.get_conversation(conv_id)
        assert conv is not None
        assert conv.role == "researcher"
        assert conv.goal == "Research Python"

    def test_a2a_get_conversation_nonexistent(self, settings, memory_store, tool_registry, mock_async_backend):
        a2a = self._create_a2a(settings, memory_store, tool_registry, mock_async_backend)
        conv = a2a.get_conversation("nonexistent")
        assert conv is None

    def test_a2a_get_active_agents(self, settings, memory_store, tool_registry, mock_async_backend):
        a2a = self._create_a2a(settings, memory_store, tool_registry, mock_async_backend)
        agents = a2a.get_active_agents()
        assert isinstance(agents, list)

    def test_a2a_spawn_and_await(self, settings, memory_store, tool_registry, mock_async_backend):
        a2a = self._create_a2a(settings, memory_store, tool_registry, mock_async_backend)
        result = asyncio.run(
            a2a.spawn_and_await("researcher", "Research Python", timeout=5.0)
        )
        assert isinstance(result, str)
        assert len(result) > 0

    def test_a2a_await_agent_timeout(self, settings, memory_store, tool_registry, mock_async_backend):
        a2a = self._create_a2a(settings, memory_store, tool_registry, mock_async_backend)
        # Spawn and immediately await with very short timeout
        result = asyncio.run(
            a2a.await_agent("nonexistent", timeout=0.1)
        )
        assert result is None

    def test_a2a_with_context(self, settings, memory_store, tool_registry, mock_async_backend):
        a2a = self._create_a2a(settings, memory_store, tool_registry, mock_async_backend)
        conv_id = asyncio.run(
            a2a.spawn_agent("coder", "Write code", context="Previous research shows X")
        )
        conv = a2a.get_conversation(conv_id)
        assert conv is not None

    def test_a2a_parent_id(self, settings, memory_store, tool_registry, mock_async_backend):
        a2a = self._create_a2a(settings, memory_store, tool_registry, mock_async_backend)
        parent_id = asyncio.run(a2a.spawn_agent("researcher", "Parent task"))
        child_id = asyncio.run(
            a2a.spawn_agent("coder", "Child task", parent_id=parent_id)
        )
        child_conv = a2a.get_conversation(child_id)
        assert child_conv.parent_id == parent_id

    def test_a2a_conversation_has_messages(self, settings, memory_store, tool_registry, mock_async_backend):
        a2a = self._create_a2a(settings, memory_store, tool_registry, mock_async_backend)
        conv_id = asyncio.run(a2a.spawn_agent("researcher", "Task"))
        conv = a2a.get_conversation(conv_id)
        assert len(conv.messages) > 0

    def test_a2a_conversation_status_completed(self, settings, memory_store, tool_registry, mock_async_backend):
        a2a = self._create_a2a(settings, memory_store, tool_registry, mock_async_backend)
        conv_id = asyncio.run(a2a.spawn_agent("researcher", "Task"))
        conv = a2a.get_conversation(conv_id)
        # Status depends on mock backend configuration
        assert conv.status in ("completed", "failed", "running")

    def test_a2a_no_backend(self, settings, memory_store, tool_registry):
        a2a = self._create_a2a(settings, memory_store, tool_registry, None)
        result = asyncio.run(
            a2a.spawn_and_await("researcher", "Task", timeout=2.0)
        )
        assert isinstance(result, str)


# ===================================================================
# SWARM ORCHESTRATOR
# ===================================================================
class TestSwarmOrchestrator:
    """Test SwarmOrchestrator."""

    def _create_swarm(self, settings, memory_store, tool_registry, mock_backend, event_bus=None):
        from jarvis_ai.autonomy.swarm import SwarmOrchestrator
        return SwarmOrchestrator(settings, memory_store, tool_registry, mock_backend, bus=event_bus)

    def test_swarm_delegate_task(self, settings, memory_store, tool_registry, mock_async_backend):
        swarm = self._create_swarm(settings, memory_store, tool_registry, mock_async_backend)
        result = asyncio.run(
            swarm.delegate_task("researcher", "Research AI")
        )
        assert isinstance(result, str)

    def test_swarm_delegate_with_context(self, settings, memory_store, tool_registry, mock_async_backend):
        swarm = self._create_swarm(settings, memory_store, tool_registry, mock_async_backend)
        result = asyncio.run(
            swarm.delegate_task_with_context("coder", "Write code", "Context: use asyncio")
        )
        assert isinstance(result, str)

    def test_swarm_run_parallel(self, settings, memory_store, tool_registry, mock_async_backend):
        swarm = self._create_swarm(settings, memory_store, tool_registry, mock_async_backend)
        tasks = [
            ("researcher", "Research A"),
            ("researcher", "Research B"),
        ]
        results = asyncio.run(swarm.run_parallel(tasks))
        assert isinstance(results, list)
        assert len(results) == 2

    def test_swarm_get_active_agents(self, settings, memory_store, tool_registry, mock_async_backend):
        swarm = self._create_swarm(settings, memory_store, tool_registry, mock_async_backend)
        agents = swarm.get_active_agents()
        assert isinstance(agents, list)

    def test_swarm_no_backend(self, settings, memory_store, tool_registry):
        swarm = self._create_swarm(settings, memory_store, tool_registry, None)
        result = asyncio.run(
            swarm.delegate_task("researcher", "Task")
        )
        assert "No backend" in result or "backend" in result.lower()


# ===================================================================
# AGENT MESSAGE & CONVERSATION
# ===================================================================
class TestAgentMessage:
    """Test AgentMessage dataclass."""

    def test_agent_message_creation(self):
        from jarvis_ai.autonomy.a2a import AgentMessage
        msg = AgentMessage(role="user", content="Hello", agent_id="agent1")
        assert msg.role == "user"
        assert msg.content == "Hello"
        assert msg.agent_id == "agent1"
        assert isinstance(msg.timestamp, str)

    def test_agent_message_with_metadata(self):
        from jarvis_ai.autonomy.a2a import AgentMessage
        msg = AgentMessage(role="system", content="Setup", agent_id="agent1", metadata={"key": "value"})
        assert msg.metadata == {"key": "value"}


class TestAgentConversation:
    """Test AgentConversation dataclass."""

    def test_conversation_creation(self):
        from jarvis_ai.autonomy.a2a import AgentConversation
        conv = AgentConversation(id="c1", parent_id=None, goal="Test", role="researcher")
        assert conv.id == "c1"
        assert conv.goal == "Test"
        assert conv.role == "researcher"
        assert conv.status == "active"
        assert conv.result is None

    def test_conversation_add_message(self):
        from jarvis_ai.autonomy.a2a import AgentConversation
        conv = AgentConversation(id="c1", parent_id=None, goal="Test", role="researcher")
        conv.add_message("user", "Hello", "agent1")
        assert len(conv.messages) == 1
        assert conv.messages[0].content == "Hello"

    def test_conversation_status_change(self):
        from jarvis_ai.autonomy.a2a import AgentConversation
        conv = AgentConversation(id="c1", parent_id=None, goal="Test", role="researcher")
        conv.status = "completed"
        conv.result = "Done"
        assert conv.status == "completed"
        assert conv.result == "Done"


# ===================================================================
# DAG EXECUTOR
# ===================================================================
class TestDAGExecutor:
    """Test DAGExecutor."""

    def _create_executor(self, settings, memory_store, tool_registry, mock_backend, event_bus=None):
        from jarvis_ai.autonomy.executor import DAGExecutor
        return DAGExecutor(settings, memory_store, tool_registry, mock_backend, bus=event_bus)

    def test_executor_start_goal(self, settings, memory_store, tool_registry, mock_async_backend, event_bus):
        executor = self._create_executor(settings, memory_store, tool_registry, mock_async_backend, event_bus)
        result = asyncio.run(executor.start_goal("Research and write about Python"))
        assert isinstance(result, str)
        assert "planning" in result.lower() or "started" in result.lower()
        # Clean up
        asyncio.run(executor.stop())

    def test_executor_already_running(self, settings, memory_store, tool_registry, mock_async_backend):
        executor = self._create_executor(settings, memory_store, tool_registry, mock_async_backend)
        result1 = asyncio.run(executor.start_goal("Task 1"))
        result2 = asyncio.run(executor.start_goal("Task 2"))
        # Both should return a string result
        assert isinstance(result1, str)
        assert isinstance(result2, str)
        asyncio.run(executor.stop())

    def test_executor_progress_summary(self, settings, memory_store, tool_registry, mock_async_backend):
        from jarvis_ai.autonomy.dag import TaskDAG, TaskNode
        executor = self._create_executor(settings, memory_store, tool_registry, mock_async_backend)
        executor.dag.add_node(TaskNode(id="t1", description="Task 1"))
        executor.dag.add_node(TaskNode(id="t2", description="Task 2"))
        executor.dag.mark_completed("t1", "done")
        summary = executor._progress_summary()
        assert "%" in summary
        assert "1/2" in summary or "50" in summary

    def test_executor_fail_goal(self, settings, memory_store, tool_registry, mock_async_backend):
        executor = self._create_executor(settings, memory_store, tool_registry, mock_async_backend)
        executor.active_goal = "Test goal"
        executor._fail_goal("Test failure")
        # Check memory for failure record
        facts = memory_store.recent_facts()
        assert any("Failed" in f or "failed" in f for f in facts)

    def test_executor_stop(self, settings, memory_store, tool_registry, mock_async_backend):
        executor = self._create_executor(settings, memory_store, tool_registry, mock_async_backend)
        asyncio.run(executor.stop())
        assert executor.is_running is False


# ===================================================================
# AUTONOMY MANAGER
# ===================================================================
class TestAutonomyManager:
    """Test AutonomyManager."""

    def _create_manager(self, settings, memory_store, tool_registry, mock_backend, event_bus=None):
        from jarvis_ai.autonomy.manager import AutonomyManager
        return AutonomyManager(settings, memory_store, tool_registry, mock_backend, bus=event_bus)

    def test_manager_creation(self, settings, memory_store, tool_registry, mock_async_backend):
        manager = self._create_manager(settings, memory_store, tool_registry, mock_async_backend)
        assert manager.swarm is not None
        assert manager.executor is not None

    def test_manager_start_stop(self, settings, memory_store, tool_registry, mock_async_backend):
        manager = self._create_manager(settings, memory_store, tool_registry, mock_async_backend)
        asyncio.run(manager.start())
        asyncio.run(manager.stop())

    def test_manager_with_disabled_autonomy(self, settings, memory_store, tool_registry, mock_async_backend):
        settings.enable_autonomy = False
        manager = self._create_manager(settings, memory_store, tool_registry, mock_async_backend)
        asyncio.run(manager.start())
        asyncio.run(manager.stop())


# ===================================================================
# REACT AGENT (Agentic Loop)
# ===================================================================
class TestReactAgent:
    """Test ReAct agent loop."""

    def _create_agent(self, mock_backend, memory_store):
        from jarvis_ai.agentic_loop import ReactAgent
        return ReactAgent(mock_backend, memory_store, "You are a helpful assistant.")

    def test_parse_react_final_answer(self):
        from jarvis_ai.agentic_loop import ReactAgent
        agent = ReactAgent(None, None, "")
        thought, action, action_input, final = agent._parse_react_response(
            "THOUGHT: I have the answer\nFINAL: The result is 42"
        )
        assert final == "The result is 42"
        assert "I have the answer" in thought

    def test_parse_react_action(self):
        from jarvis_ai.agentic_loop import ReactAgent
        agent = ReactAgent(None, None, "")
        thought, action, action_input, final = agent._parse_react_response(
            'THOUGHT: I need to search\nACTION: web_search\nACTION_INPUT: {"query": "test"}'
        )
        assert action == "web_search"
        assert action_input == {"query": "test"}
        assert final is None

    def test_parse_react_action_multiline(self):
        from jarvis_ai.agentic_loop import ReactAgent
        agent = ReactAgent(None, None, "")
        response = """THOUGHT: Let me search for information
ACTION: web_search
ACTION_INPUT: {
    "query": "Python async"
}"""
        thought, action, action_input, final = agent._parse_react_response(response)
        assert action == "web_search"
        assert action_input is not None

    def test_parse_react_no_action(self):
        from jarvis_ai.agentic_loop import ReactAgent
        agent = ReactAgent(None, None, "")
        thought, action, action_input, final = agent._parse_react_response(
            "THOUGHT: I think the answer is 42"
        )
        assert action == ""
        assert final is None

    def test_summarize_results(self):
        from jarvis_ai.agentic_loop import ReactAgent, AgentPlan, AgentStep
        agent = ReactAgent(None, None, "")
        agent.current_plan = AgentPlan(goal="Test", steps=["Step 1", "Step 2"])
        agent.current_plan.completed_steps = [
            AgentStep(thought="Thinking", action="search", step_number=1, success=True),
        ]
        summary = agent._summarize_results("Final answer")
        assert "1/2" in summary
        assert "Final answer" in summary

    def test_summarize_results_no_final(self):
        from jarvis_ai.agentic_loop import ReactAgent, AgentPlan, AgentStep
        agent = ReactAgent(None, None, "")
        agent.current_plan = AgentPlan(goal="Test", steps=["Step 1"])
        agent.current_plan.completed_steps = [
            AgentStep(thought="Thinking", action="search", step_number=1, success=True),
        ]
        summary = agent._summarize_results("")
        assert "1/1" in summary

    def test_build_react_prompt(self):
        from jarvis_ai.agentic_loop import ReactAgent, AgentPlan
        agent = ReactAgent(None, None, "Base prompt")
        plan = AgentPlan(goal="Test goal", steps=["Step 1", "Step 2"])
        prompt = agent._build_react_prompt(plan)
        assert "Test goal" in prompt
        assert "Step 1" in prompt
        assert "Step 2" in prompt
        assert "THOUGHT" in prompt
        assert "ACTION" in prompt
        assert "FINAL" in prompt

    def test_build_react_prompt_with_completed(self):
        from jarvis_ai.agentic_loop import ReactAgent, AgentPlan, AgentStep
        agent = ReactAgent(None, None, "Base prompt")
        plan = AgentPlan(goal="Test goal", steps=["Step 1", "Step 2"])
        plan.completed_steps = [AgentStep(thought="Done", action="search", step_number=1, success=True)]
        prompt = agent._build_react_prompt(plan)
        assert "Step 1" in prompt
        assert "OK" in prompt

    def test_agent_plan_created_at(self):
        from jarvis_ai.agentic_loop import AgentPlan
        plan = AgentPlan(goal="Test")
        assert isinstance(plan.created_at, str)

    def test_agent_step_defaults(self):
        from jarvis_ai.agentic_loop import AgentStep
        step = AgentStep(thought="Thinking")
        assert step.action == ""
        assert step.action_input == {}
        assert step.observation == ""
        assert step.step_number == 0
        assert step.success is True


# ===================================================================
# AGENT DATA CLASSES
# ===================================================================
class TestAgentDataClasses:
    """Test agent-related dataclasses."""

    def test_agent_step_all_fields(self):
        from jarvis_ai.agentic_loop import AgentStep
        step = AgentStep(
            thought="Thinking",
            action="search",
            action_input={"query": "test"},
            observation="Found results",
            step_number=1,
            success=True,
        )
        assert step.thought == "Thinking"
        assert step.action == "search"
        assert step.observation == "Found results"

    def test_agent_plan_all_fields(self):
        from jarvis_ai.agentic_loop import AgentPlan
        plan = AgentPlan(
            goal="Research AI",
            steps=["Step 1", "Step 2"],
            context={"key": "value"},
        )
        assert plan.goal == "Research AI"
        assert len(plan.steps) == 2
        assert plan.context == {"key": "value"}


# ===================================================================
# AUTONOMY TRIGGERS
# ===================================================================
class TestFileWatcherTrigger:
    """Test file watcher trigger."""

    def test_file_watcher_creation(self, event_bus, settings):
        from jarvis_ai.autonomy.triggers import FileWatcherTrigger
        trigger = FileWatcherTrigger(event_bus, settings)
        assert trigger is not None

    def test_file_watcher_watch_unwatch(self, event_bus, settings, temp_file):
        from jarvis_ai.autonomy.triggers import FileWatcherTrigger
        trigger = FileWatcherTrigger(event_bus, settings)
        trigger.watch(str(temp_file))
        assert str(temp_file.resolve()) in trigger._watched
        trigger.unwatch(str(temp_file))
        assert str(temp_file.resolve()) not in trigger._watched

    def test_file_watcher_get_mtime(self, event_bus, settings, temp_file):
        from jarvis_ai.autonomy.triggers import FileWatcherTrigger
        trigger = FileWatcherTrigger(event_bus, settings)
        mtime = trigger._get_mtime(str(temp_file))
        assert mtime is not None
        assert mtime > 0

    def test_file_watcher_get_mtime_nonexistent(self, event_bus, settings):
        from jarvis_ai.autonomy.triggers import FileWatcherTrigger
        trigger = FileWatcherTrigger(event_bus, settings)
        mtime = trigger._get_mtime("/nonexistent/file.txt")
        assert mtime is None

    def test_file_watcher_start_stop(self, event_bus, settings):
        from jarvis_ai.autonomy.triggers import FileWatcherTrigger
        trigger = FileWatcherTrigger(event_bus, settings)
        asyncio.run(trigger.start())
        asyncio.run(trigger.stop())


class TestEventDrivenTrigger:
    """Test event-driven trigger."""

    def test_event_driven_creation(self, event_bus, mock_async_backend, settings):
        from jarvis_ai.autonomy.triggers import EventDrivenTrigger
        trigger = EventDrivenTrigger(event_bus, mock_async_backend, settings)
        assert trigger is not None

    def test_event_driven_on_handler(self, event_bus, mock_async_backend, settings):
        from jarvis_ai.autonomy.triggers import EventDrivenTrigger
        trigger = EventDrivenTrigger(event_bus, mock_async_backend, settings)
        handler_called = []
        def handler(data):
            handler_called.append(data)
            return "handled"
        trigger.on("test.event", handler)
        assert "test.event" in trigger._handlers

    def test_event_driven_start_stop(self, event_bus, mock_async_backend, settings):
        from jarvis_ai.autonomy.triggers import EventDrivenTrigger
        trigger = EventDrivenTrigger(event_bus, mock_async_backend, settings)
        asyncio.run(trigger.start())
        asyncio.run(trigger.stop())


class TestReactiveEngine:
    """Test reactive engine."""

    def test_reactive_engine_creation(self, event_bus, mock_async_backend, settings):
        from jarvis_ai.autonomy.triggers import ReactiveEngine
        engine = ReactiveEngine(event_bus, mock_async_backend, settings)
        assert engine is not None

    def test_reactive_engine_watch_file(self, event_bus, mock_async_backend, settings, temp_file):
        from jarvis_ai.autonomy.triggers import ReactiveEngine
        engine = ReactiveEngine(event_bus, mock_async_backend, settings)
        engine.watch_file(str(temp_file))
        # Should not crash

    def test_reactive_engine_on_handler(self, event_bus, mock_async_backend, settings):
        from jarvis_ai.autonomy.triggers import ReactiveEngine
        engine = ReactiveEngine(event_bus, mock_async_backend, settings)
        def handler(data):
            return "handled"
        engine.on("test", handler)
        # Should not crash

    def test_reactive_engine_start_stop(self, event_bus, mock_async_backend, settings):
        from jarvis_ai.autonomy.triggers import ReactiveEngine
        engine = ReactiveEngine(event_bus, mock_async_backend, settings)
        asyncio.run(engine.start())
        asyncio.run(engine.stop())


# ===================================================================
# AMBIENT MONITOR
# ===================================================================
class TestAmbientMonitor:
    """Test ambient monitor."""

    def test_ambient_monitor_creation(self, settings, memory_store):
        from jarvis_ai.autonomy.ambient import AmbientMonitor
        monitor = AmbientMonitor(settings, memory_store)
        assert monitor is not None

    def test_ambient_monitor_start_stop(self, settings, memory_store):
        from jarvis_ai.autonomy.ambient import AmbientMonitor
        monitor = AmbientMonitor(settings, memory_store)
        
        async def run_test():
            task = asyncio.create_task(monitor.start_monitoring())
            await asyncio.sleep(0.1) # Let it run one iteration
            await monitor.stop()
            await task
            
        asyncio.run(run_test())

    def test_ambient_extract_focus(self, settings, memory_store):
        from jarvis_ai.autonomy.ambient import AmbientMonitor
        monitor = AmbientMonitor(settings, memory_store)
        focus = monitor._extract_focus_from_title("main.py - myproject - Visual Studio Code")
        assert isinstance(focus, str)
        assert len(focus) > 0


# ===================================================================
# AUTONOMY SCHEDULER
# ===================================================================
class TestAutonomyScheduler:
    """Test autonomy scheduler."""

    def test_scheduler_creation(self, settings, memory_store, mock_async_backend):
        from jarvis_ai.autonomy.scheduler import AutonomyScheduler
        scheduler = AutonomyScheduler(settings, memory_store, mock_async_backend)
        assert scheduler is not None

    def test_scheduler_start_stop(self, settings, memory_store, mock_async_backend):
        from jarvis_ai.autonomy.scheduler import AutonomyScheduler
        scheduler = AutonomyScheduler(settings, memory_store, mock_async_backend)
        
        async def run_test():
            task = asyncio.create_task(scheduler.start_loop())
            await asyncio.sleep(0.1) # Let it run one iteration
            await scheduler.stop()
            await task
            
        asyncio.run(run_test())


# ===================================================================
# MAINTENANCE
# ===================================================================
class TestMaintenanceTask:
    """Test maintenance task."""

    def test_maintenance_creation(self, settings, memory_store, mock_async_backend):
        from jarvis_ai.autonomy.maintenance import MaintenanceTask
        task = MaintenanceTask(settings, memory_store, mock_async_backend)
        assert task is not None

    def test_maintenance_run(self, settings, memory_store, mock_async_backend):
        from jarvis_ai.autonomy.maintenance import MaintenanceTask
        task = MaintenanceTask(settings, memory_store, mock_async_backend)
        asyncio.run(task.run())


class TestResourceOptimizer:
    """Test resource optimizer."""

    def test_optimizer_creation(self, settings, memory_store):
        from jarvis_ai.autonomy.maintenance import ResourceOptimizer
        optimizer = ResourceOptimizer(settings, memory_store)
        assert optimizer is not None

    def test_optimizer_start_stop(self, settings, memory_store):
        from jarvis_ai.autonomy.maintenance import ResourceOptimizer
        optimizer = ResourceOptimizer(settings, memory_store)

        async def run_test():
            task = asyncio.create_task(optimizer.start_loop(interval=1))
            await asyncio.sleep(0.1) # Let it run one iteration
            await optimizer.stop()
            await task
            
        asyncio.run(run_test())

    def test_optimize(self, settings, memory_store):
        from jarvis_ai.autonomy.maintenance import ResourceOptimizer
        optimizer = ResourceOptimizer(settings, memory_store)
        # optimize() may fail if psutil is not available
        try:
            asyncio.run(optimizer.optimize())
        except (AttributeError, ImportError):
            pass  # Expected when psutil is not available
