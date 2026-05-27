"""Integration layer for enhanced multi-agent orchestration."""
from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional, TYPE_CHECKING

from jarvis_ai.agents.factory import AgentFactory
from jarvis_ai.agents.protocol import AgentCommunicationBus, AgentMessage, MessageResponse
from jarvis_ai.agents.supervisor import SupervisorAgent, CoordinationPlan, ProgressEvent, Strategy
from jarvis_ai.agents.learning import AgentSkillMemory
from jarvis_ai.agents.tool_negotiation import ToolNegotiator
from jarvis_ai.autonomy.self_correction import SelfCorrectingExecutor, FailureAnalysis, RecoveryAction

if TYPE_CHECKING:
    from jarvis_ai.interfaces.memory import IMemoryStore
    from jarvis_ai.interfaces.tools import IToolRegistry
    from jarvis_ai.bus import EventBus


@dataclass
@trace_class
class OrchestrationResult:
    """Result of an orchestrated multi-agent task."""
    success: bool
    goal: str
    strategy_used: str
    agents_used: list[str]
    results: dict[str, str]
    total_duration_seconds: float
    failure_count: int
    recovery_count: int


@trace_class
class AgentOrchestrator:
    """High-level orchestrator integrating all agent enhancements."""
    
    def __init__(
        self,
        memory: "IMemoryStore",
        tools: "IToolRegistry",
        backend: object,
        bus: Optional["EventBus"] = None,
        max_concurrent_agents: int = 5,
    ):
        self.memory = memory
        self.tools = tools
        self.backend = backend
        self.bus = bus
        
        # Initialize components
        self.comm_bus = AgentCommunicationBus()
        self.factory = AgentFactory(
            memory=memory,
            tools=tools,
            backend=backend,
            max_concurrent_agents=max_concurrent_agents,
        )
        self.skill_memory = AgentSkillMemory()
        self.tool_negotiator = ToolNegotiator(tools)
        self.supervisor = SupervisorAgent(
            memory=memory,
            tools=tools,
            backend=backend,
            factory=self.factory,
            bus=self.comm_bus,
        )
        self.self_correction = SelfCorrectingExecutor(backend=backend)
        
        self._initialized = False
        self._active_coordinations: dict[str, CoordinationPlan] = {}
    
    def initialize(self) -> None:
        """Initialize the orchestrator and register agents."""
        if self._initialized:
            return
        
        # Register the supervisor on the comm bus
        self.comm_bus.register_agent("supervisor")
        
        # Subscribe to agent completion events
        self.comm_bus.subscribe("agent.completed", self._on_agent_completed)
        self.comm_bus.subscribe("agent.failed", self._on_agent_failed)
        
        self._initialized = True
        logging.info("AgentOrchestrator initialized")
    
    async def _on_agent_completed(self, from_agent: str, payload: dict) -> None:
        """Handle agent completion events."""
        agent_name = payload.get("agent_name", "")
        task = payload.get("task", "")
        result = payload.get("result", "")
        duration = payload.get("duration_seconds", 0.0)
        
        # Record success for learning
        self.skill_memory.record_success(
            agent_name=agent_name,
            task=task,
            approach=payload.get("approach", ""),
            result=result,
            duration_seconds=duration,
        )
        
        # Emit to main event bus if available
        if self.bus:
            await self.bus.emit("orchestration.agent_completed", "orchestrator", payload)
    
    async def _on_agent_failed(self, from_agent: str, payload: dict) -> None:
        """Handle agent failure events."""
        agent_name = payload.get("agent_name", "")
        task = payload.get("task", "")
        error = payload.get("error", "")
        
        # Record failure for learning
        self.skill_memory.record_failure(
            agent_name=agent_name,
            task=task,
            error=error,
            error_type=payload.get("error_type"),
        )
        
        # Emit to main event bus if available
        if self.bus:
            await self.bus.emit("orchestration.agent_failed", "orchestrator", payload)
    
    async def execute_goal(
        self,
        goal: str,
        context: Optional[str] = None,
        priority: int = 0,
    ) -> OrchestrationResult:
        """Execute a goal using the full orchestration stack."""
        if not self._initialized:
            self.initialize()
        
        start_time = datetime.now()
        
        # Create coordination plan
        plan = await self.supervisor.create_plan(goal)
        self._active_coordinations[plan.goal] = plan
        
        results: dict[str, str] = {}
        failure_count = 0
        recovery_count = 0
        agents_used = []
        
        try:
            # Execute plan with progress tracking
            async for event in self.supervisor.execute_plan(plan):
                if event.event_type == "completed" and event.agent_id != "supervisor":
                    results[event.task] = event.result or ""
                    agents_used.append(event.agent_id)
                
                elif event.event_type == "failed":
                    # Attempt self-correction
                    if event.agent_id != "supervisor":
                        recovery = await self._handle_failure(
                            plan=plan,
                            event=event,
                        )
                        if recovery:
                            recovery_count += 1
                            results[event.task] = recovery
                        else:
                            failure_count += 1
                            results[event.task] = f"FAILED: {event.error}"
                
                # Emit progress
                if self.bus:
                    await self.bus.emit("orchestration.progress", "orchestrator", {
                        "goal": goal,
                        "event_type": event.event_type,
                        "agent_id": event.agent_id,
                        "progress_percent": event.progress_percent,
                    })
        
        except Exception as e:
            logging.error(f"Orchestration failed: {e}")
            failure_count += 1
        
        finally:
            self._active_coordinations.pop(plan.goal, None)
        
        duration = (datetime.now() - start_time).total_seconds()
        
        return OrchestrationResult(
            success=failure_count == 0,
            goal=goal,
            strategy_used=plan.strategy.value,
            agents_used=list(set(agents_used)),
            results=results,
            total_duration_seconds=duration,
            failure_count=failure_count,
            recovery_count=recovery_count,
        )
    
    async def _handle_failure(
        self,
        plan: CoordinationPlan,
        event: ProgressEvent,
    ) -> Optional[str]:
        """Handle a task failure with self-correction."""
        from jarvis_ai.autonomy.dag import TaskNode
        
        # Create a temporary TaskNode for analysis
        node = TaskNode(
            id=event.agent_id,
            description=event.task,
            assigned_role=event.agent_id.split("_")[0] if "_" in event.agent_id else "generalist",
        )
        
        analysis = self.self_correction.analyze_failure(
            node=node,
            error=event.error or "Unknown error",
            context={"plan": plan.goal},
        )
        
        action = self.self_correction.get_recovery_action(analysis)
        
        if action.action == "retry_modified" and action.modified_task:
            # Retry with modified task
            agent_id = await self.factory.spawn_agent(
                role=node.assigned_role,
                goal=action.modified_task,
            )
            return await self.factory.get_result(agent_id)
        
        elif action.action == "redelegate" and action.new_role:
            # Re-delegate to different agent type
            agent_id = await self.factory.spawn_agent(
                role=action.new_role,
                goal=node.description,
            )
            return await self.factory.get_result(agent_id)
        
        elif action.action == "retry":
            # Simple retry
            agent_id = await self.factory.spawn_agent(
                role=node.assigned_role,
                goal=node.description,
            )
            return await self.factory.get_result(agent_id)
        
        return None
    
    async def delegate_to_agent(
        self,
        role: str,
        task: str,
        context: Optional[str] = None,
    ) -> str:
        """Quick delegation to a single agent."""
        if not self._initialized:
            self.initialize()
        
        # Negotiate tools for this task
        grant = self.tool_negotiator.negotiate_tools(
            agent_name=f"{role}_quick",
            role=role,
            task=task,
        )
        
        agent_id = await self.factory.spawn_agent(
            role=role,
            goal=task,
            tools=grant.tools,
            context=context,
        )
        
        result = await self.factory.get_result(agent_id)
        return result or "No result returned"
    
    async def delegate_parallel(
        self,
        tasks: list[tuple[str, str]],
        context: Optional[str] = None,
    ) -> dict[str, str]:
        """Delegate multiple tasks in parallel."""
        if not self._initialized:
            self.initialize()
        
        coros = [
            self.delegate_to_agent(role, task, context)
            for role, task in tasks
        ]
        results = await asyncio.gather(*coros, return_exceptions=True)
        
        return {
            f"{role}_{i}": str(r) if not isinstance(r, Exception) else f"Error: {r}"
            for i, ((role, _), r) in enumerate(zip(tasks, results))
        }
    
    def get_status(self) -> dict[str, Any]:
        """Get orchestrator status."""
        return {
            "initialized": self._initialized,
            "active_coordinations": len(self._active_coordinations),
            "active_agents": len(self.factory.list_active()),
            "comm_bus_stats": self.comm_bus.get_stats(),
            "skill_memory_stats": {
                name: {
                    "total": s.total_tasks,
                    "success_rate": s.successful_tasks / max(1, s.total_tasks),
                    "patterns": s.patterns_learned,
                }
                for name, s in self.skill_memory.get_all_stats().items()
            },
            "failure_stats": self.self_correction.get_failure_stats(),
        }
    
    def get_available_roles(self) -> list[dict[str, str]]:
        """Get available agent roles."""
        return self.factory.get_available_roles()
    
    def suggest_approach(self, role: str, task: str) -> Optional[str]:
        """Get suggested approach from learned patterns."""
        return self.skill_memory.suggest_approach(role, task)
