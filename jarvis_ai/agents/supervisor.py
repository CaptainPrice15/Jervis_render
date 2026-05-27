"""Supervisor agent for multi-agent coordination."""
from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, AsyncIterator, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from jarvis_ai.agents.factory import AgentFactory
    from jarvis_ai.agents.protocol import AgentCommunicationBus
    from jarvis_ai.interfaces.memory import IMemoryStore
    from jarvis_ai.interfaces.tools import IToolRegistry


class Strategy(str, Enum):
    DIRECT = "direct"           # Single agent handles it
    PARALLEL = "parallel"       # Multiple agents work simultaneously
    SEQUENTIAL = "sequential"   # Agents work in sequence
    DAG = "dag"                 # Complex dependency graph


@dataclass
@trace_class
class CoordinationPlan:
    """Plan for coordinating multiple agents."""
    strategy: Strategy
    goal: str
    agents: list[str] = field(default_factory=list)
    tasks: list[dict[str, str]] = field(default_factory=list)  # [{agent, task}]
    dependencies: dict[str, list[str]] = field(default_factory=dict)  # {task_id: [dep_ids]}
    estimated_duration: float = 60.0
    priority: int = 0


@dataclass
@trace_class
class ProgressEvent:
    """Progress update during plan execution."""
    event_type: str  # "started", "completed", "failed", "progress"
    agent_id: str
    task: str
    result: Optional[str] = None
    error: Optional[str] = None
    progress_percent: float = 0.0
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())


@trace_class
class SupervisorAgent:
    """Lightweight coordinator for multi-agent orchestration."""
    
    COMPLEXITY_INDICATORS = {
        "simple": ["what is", "tell me", "show", "get", "list", "read", "current"],
        "medium": ["analyze", "compare", "summarize", "research", "write", "create"],
        "complex": ["build", "implement", "design", "orchestrate", "coordinate", "multi"],
    }
    
    TASK_TYPE_TO_AGENT = {
        "research": "researcher",
        "code": "coder",
        "data": "analyst",
        "write": "writer",
        "automate": "automation",
        "system": "generalist",
    }
    
    def __init__(
        self,
        memory: "IMemoryStore",
        tools: "IToolRegistry",
        backend: object,
        factory: "AgentFactory",
        bus: Optional["AgentCommunicationBus"] = None,
    ):
        self.memory = memory
        self.tools = tools
        self.backend = backend
        self.factory = factory
        self.bus = bus
        self.active_plans: dict[str, CoordinationPlan] = {}
        self._plan_counter = 0
    
    def _assess_complexity(self, goal: str) -> str:
        """Assess task complexity."""
        goal_lower = goal.lower()
        
        # Count complexity indicators
        simple_count = sum(1 for ind in self.COMPLEXITY_INDICATORS["simple"] if ind in goal_lower)
        complex_count = sum(1 for ind in self.COMPLEXITY_INDICATORS["complex"] if ind in goal_lower)
        medium_count = sum(1 for ind in self.COMPLEXITY_INDICATORS["medium"] if ind in goal_lower)
        
        # Word count heuristic
        word_count = len(goal.split())
        
        if complex_count > 0 or word_count > 20 or (" and " in goal_lower and " then " in goal_lower):
            return "complex"
        elif medium_count > 0 or word_count > 10 or " and " in goal_lower:
            return "medium"
        return "simple"
    
    def _pick_best_agent(self, goal: str) -> str:
        """Select the best agent for a task."""
        goal_lower = goal.lower()
        
        for task_type, agent in self.TASK_TYPE_TO_AGENT.items():
            if task_type in goal_lower:
                return agent
        
        return "generalist"
    
    def _split_task(self, goal: str) -> list[dict[str, str]]:
        """Split a goal into parallel tasks."""
        # Simple heuristic: split on "and" or semicolons
        parts = []
        
        if " and " in goal:
            segments = goal.split(" and ")
        elif "; " in goal:
            segments = goal.split("; ")
        else:
            return [{"agent": self._pick_best_agent(goal), "task": goal}]
        
        for seg in segments:
            seg = seg.strip()
            if seg:
                parts.append({
                    "agent": self._pick_best_agent(seg),
                    "task": seg,
                })
        
        return parts if parts else [{"agent": "generalist", "task": goal}]
    
    async def create_plan(self, goal: str) -> CoordinationPlan:
        """Create a coordination plan for a goal."""
        complexity = self._assess_complexity(goal)
        
        self._plan_counter += 1
        plan_id = f"plan_{self._plan_counter}"
        
        if complexity == "simple":
            plan = CoordinationPlan(
                strategy=Strategy.DIRECT,
                goal=goal,
                agents=[self._pick_best_agent(goal)],
                tasks=[{"agent": self._pick_best_agent(goal), "task": goal}],
                estimated_duration=30.0,
            )
        
        elif complexity == "medium":
            tasks = self._split_task(goal)
            if len(tasks) > 1:
                plan = CoordinationPlan(
                    strategy=Strategy.PARALLEL,
                    goal=goal,
                    agents=[t["agent"] for t in tasks],
                    tasks=tasks,
                    estimated_duration=60.0,
                )
            else:
                plan = CoordinationPlan(
                    strategy=Strategy.SEQUENTIAL,
                    goal=goal,
                    agents=[self._pick_best_agent(goal)],
                    tasks=tasks,
                    estimated_duration=45.0,
                )
        
        else:
            # Complex: use DAG via LLM
            plan = await self._build_dag_plan(goal)
        
        self.active_plans[plan_id] = plan
        return plan
    
    async def _build_dag_plan(self, goal: str) -> CoordinationPlan:
        """Use LLM to build a DAG-based plan."""
        if not self.backend:
            return CoordinationPlan(
                strategy=Strategy.SEQUENTIAL,
                goal=goal,
                agents=["generalist"],
                tasks=[{"agent": "generalist", "task": goal}],
            )
        
        prompt = f"""Break down this complex goal into a structured task plan:

Goal: {goal}

For each task, identify:
1. A clear, actionable task description
2. The best agent role: researcher, coder, analyst, writer, automation, or generalist
3. Dependencies (other tasks that must complete first)

Output JSON array:
[
  {{"id": "t1", "task": "...", "agent": "...", "dependencies": []}},
  ...
]"""

        try:
            import json
            chunks = []
            async for chunk in self.backend.respond(
                system_prompt="You are a task planning assistant. Output valid JSON only.",
                messages=[{"role": "user", "content": prompt}],
                tools=[],
                tool_executor=None,
                memory=None,
                brain_context=None,
            ):
                chunks.append(chunk)
            
            raw = "".join(chunks).strip()
            
            # Clean markdown
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[1] if "\n" in raw else raw[3:]
            if raw.endswith("```"):
                raw = raw[:-3]
            
            tasks_data = json.loads(raw.strip())
            
            tasks = []
            deps = {}
            agents = set()
            
            for t in tasks_data:
                tasks.append({
                    "id": t.get("id", f"t{len(tasks)+1}"),
                    "agent": t.get("agent", "generalist"),
                    "task": t.get("task", ""),
                })
                agents.add(t.get("agent", "generalist"))
                if t.get("dependencies"):
                    deps[t.get("id")] = t["dependencies"]
            
            return CoordinationPlan(
                strategy=Strategy.DAG,
                goal=goal,
                agents=list(agents),
                tasks=tasks,
                dependencies=deps,
                estimated_duration=120.0,
            )
        
        except Exception as e:
            logging.warning(f"DAG planning failed: {e}, falling back to sequential")
            return CoordinationPlan(
                strategy=Strategy.SEQUENTIAL,
                goal=goal,
                agents=["generalist"],
                tasks=[{"agent": "generalist", "task": goal}],
            )
    
    async def execute_plan(
        self,
        plan: CoordinationPlan,
    ) -> AsyncIterator[ProgressEvent]:
        """Execute a coordination plan, yielding progress events."""
        yield ProgressEvent(
            event_type="started",
            agent_id="supervisor",
            task=plan.goal,
            progress_percent=0.0,
        )
        
        if plan.strategy == Strategy.DIRECT:
            async for event in self._execute_direct(plan):
                yield event
        
        elif plan.strategy == Strategy.PARALLEL:
            async for event in self._execute_parallel(plan):
                yield event
        
        elif plan.strategy == Strategy.SEQUENTIAL:
            async for event in self._execute_sequential(plan):
                yield event
        
        elif plan.strategy == Strategy.DAG:
            async for event in self._execute_dag(plan):
                yield event
    
    async def _execute_direct(self, plan: CoordinationPlan) -> AsyncIterator[ProgressEvent]:
        """Execute single-agent task."""
        task_info = plan.tasks[0]
        agent_id = await self.factory.spawn_agent(
            role=task_info["agent"],
            goal=task_info["task"],
        )
        
        yield ProgressEvent(
            event_type="progress",
            agent_id=agent_id,
            task=task_info["task"],
            progress_percent=50.0,
        )
        
        result = await self.factory.get_result(agent_id, timeout=60.0)
        
        yield ProgressEvent(
            event_type="completed" if result else "failed",
            agent_id=agent_id,
            task=task_info["task"],
            result=result,
            progress_percent=100.0,
        )
    
    async def _execute_parallel(self, plan: CoordinationPlan) -> AsyncIterator[ProgressEvent]:
        """Execute multiple agents in parallel."""
        agent_ids = []
        
        for task_info in plan.tasks:
            agent_id = await self.factory.spawn_agent(
                role=task_info["agent"],
                goal=task_info["task"],
            )
            agent_ids.append((agent_id, task_info))
            
            yield ProgressEvent(
                event_type="progress",
                agent_id=agent_id,
                task=task_info["task"],
                progress_percent=10.0,
            )
        
        # Wait for all results
        results = await asyncio.gather(
            *[self.factory.get_result(aid, timeout=60.0) for aid, _ in agent_ids]
        )
        
        for (agent_id, task_info), result in zip(agent_ids, results):
            yield ProgressEvent(
                event_type="completed" if result else "failed",
                agent_id=agent_id,
                task=task_info["task"],
                result=result,
                progress_percent=100.0,
            )
    
    async def _execute_sequential(self, plan: CoordinationPlan) -> AsyncIterator[ProgressEvent]:
        """Execute agents in sequence."""
        total = len(plan.tasks)
        
        for i, task_info in enumerate(plan.tasks):
            agent_id = await self.factory.spawn_agent(
                role=task_info["agent"],
                goal=task_info["task"],
            )
            
            yield ProgressEvent(
                event_type="progress",
                agent_id=agent_id,
                task=task_info["task"],
                progress_percent=(i / total) * 100,
            )
            
            result = await self.factory.get_result(agent_id, timeout=60.0)
            
            yield ProgressEvent(
                event_type="completed" if result else "failed",
                agent_id=agent_id,
                task=task_info["task"],
                result=result,
                progress_percent=((i + 1) / total) * 100,
            )
    
    async def _execute_dag(self, plan: CoordinationPlan) -> AsyncIterator[ProgressEvent]:
        """Execute tasks respecting DAG dependencies."""
        from jarvis_ai.autonomy.dag import TaskDAG, TaskNode
        
        dag = TaskDAG()
        task_to_agent: dict[str, str] = {}
        
        # Build DAG
        for task_info in plan.tasks:
            node = TaskNode(
                id=task_info.get("id", f"t{len(dag.nodes)+1}"),
                description=task_info["task"],
                assigned_role=task_info["agent"],
                dependencies=plan.dependencies.get(task_info.get("id", ""), []),
            )
            dag.add_node(node)
        
        completed = 0
        total = len(dag.nodes)
        
        while not dag.is_complete():
            ready = dag.get_ready_tasks()
            
            if not ready:
                # Check for deadlock
                running = sum(1 for n in dag.nodes.values() if n.status == "running")
                if running == 0:
                    yield ProgressEvent(
                        event_type="failed",
                        agent_id="supervisor",
                        task="DAG execution",
                        error="Deadlock detected",
                        progress_percent=(completed / total) * 100,
                    )
                    return
                
                await asyncio.sleep(0.5)
                continue
            
            # Execute ready tasks in parallel
            async def run_task(node: TaskNode):
                dag.mark_running(node.id)
                agent_id = await self.factory.spawn_agent(
                    role=node.assigned_role,
                    goal=node.description,
                )
                task_to_agent[node.id] = agent_id
                result = await self.factory.get_result(agent_id, timeout=60.0)
                
                if result and "error" not in result.lower():
                    dag.mark_completed(node.id, result)
                else:
                    dag.mark_failed(node.id, result or "Unknown error")
                
                return node.id, result
            
            results = await asyncio.gather(*[run_task(n) for n in ready])
            
            for node_id, result in results:
                completed = sum(1 for n in dag.nodes.values() if n.status == "completed")
                yield ProgressEvent(
                    event_type="progress",
                    agent_id=task_to_agent.get(node_id, "unknown"),
                    task=dag.nodes[node_id].description,
                    result=result,
                    progress_percent=(completed / total) * 100,
                )
        
        yield ProgressEvent(
            event_type="completed",
            agent_id="supervisor",
            task=plan.goal,
            progress_percent=100.0,
        )
