from jarvis_ai.system_logger import trace_class
import asyncio
import json
import logging
from datetime import datetime
from typing import Any, Optional

from jarvis_ai.config import Settings
from jarvis_ai.interfaces.memory import IMemoryStore
from jarvis_ai.interfaces.tools import IToolRegistry

from .dag import TaskDAG, TaskNode
from .swarm import SwarmOrchestrator

PLANNING_PROMPT = """
You are the master planner for an autonomous agent swarm.
The user has provided a complex goal.
You must decompose this goal into a Directed Acyclic Graph (DAG) of discrete, actionable tasks.
Tasks that do not depend on each other MUST be modeled so they can run in parallel.

Return ONLY a valid JSON array of objects. Each object must represent a task node with the following schema:
- "id": A unique string identifier for the task (e.g., "task_1").
- "description": Clear, actionable instructions for the sub-agent that will execute this task.
- "assigned_role": The specialized role needed (e.g., "researcher", "coder", "writer", "reviewer").
- "dependencies": A list of task "id"s that MUST be completed before this task can start.

Example:
[
  {"id": "t1", "description": "Research topic A", "assigned_role": "researcher", "dependencies": []},
  {"id": "t2", "description": "Research topic B", "assigned_role": "researcher", "dependencies": []},
  {"id": "t3", "description": "Synthesize research A and B", "assigned_role": "writer", "dependencies": ["t1", "t2"]}
]

Do not include markdown code blocks. Output strict JSON.
"""

@trace_class
class DAGExecutor:
    """Concurrent DAG execution model with retry and progress tracking."""
    def __init__(self, settings: Settings, memory: IMemoryStore, tools: IToolRegistry, backend: object, bus=None):
        self.settings = settings
        self.memory = memory
        self.tools = tools
        self.backend = backend
        self.bus = bus
        self.swarm = SwarmOrchestrator(settings, memory, tools, backend)
        
        self.active_goal: Optional[str] = None
        self.is_running: bool = False
        self.dag: TaskDAG = TaskDAG()
        self._loop_task: Optional[asyncio.Task] = None
        self.max_retries = 2
        self._progress_listeners: list[Any] = []

    async def start_goal(self, goal_description: str) -> str:
        if self.is_running:
            return "A goal is already running."
            
        self.active_goal = goal_description
        self.is_running = True
        self.dag = TaskDAG()
        
        self.memory.add_fact(f"Started planning autonomous DAG for: {self.active_goal}", source="autonomy")
        self.memory.upsert_task(f"Autonomous Goal: {self.active_goal}", status="planning", source="autonomy")
        
        self._loop_task = asyncio.create_task(self._plan_and_execute())
        return f"Autonomous goal planning started: {goal_description}"

    async def stop(self):
        self.is_running = False
        if self._loop_task:
            self._loop_task.cancel()
            try:
                await self._loop_task
            except asyncio.CancelledError:
                pass

    async def _emit_progress(self, event_type: str, data: dict[str, Any]) -> None:
        if self.bus:
            try:
                await self.bus.emit(event_type, "dag_executor", data)
            except Exception:
                pass

    def _progress_summary(self) -> str:
        total = len(self.dag.nodes)
        completed = sum(1 for n in self.dag.nodes.values() if n.status == "completed")
        failed = sum(1 for n in self.dag.nodes.values() if n.status == "failed")
        running = sum(1 for n in self.dag.nodes.values() if n.status == "running")
        pct = int((completed / total) * 100) if total else 0
        bar_len = 20
        filled = int(bar_len * completed / total) if total else 0
        bar = "=" * filled + ">" * min(running, 1) + "." * (bar_len - filled - min(running, 1))
        return f"[{bar}] {pct}%  {completed}/{total} tasks  ({failed} failed, {running} running)"

    async def _plan_and_execute(self):
        try:
            success = await self._plan_dag()
            if not success:
                self._fail_goal("DAG Planning failed.")
                return

            self.memory.upsert_task(f"Autonomous Goal: {self.active_goal}", status="executing", source="autonomy")
            await self._emit_progress("goal.progress", {"goal": self.active_goal, "summary": "Planned DAG, starting execution"})

            retry_counts: dict[str, int] = {}

            while self.is_running and not self.dag.is_complete():
                ready_tasks = self.dag.get_ready_tasks()

                if not ready_tasks:
                    running_count = sum(1 for n in self.dag.nodes.values() if n.status == "running")
                    if running_count == 0:
                        self._fail_goal("DAG Deadlock detected.")
                        return
                    await asyncio.sleep(1)
                    continue

                aws = []
                for task in ready_tasks:
                    self.dag.mark_running(task.id)
                    aws.append(asyncio.create_task(self._execute_node(task)))

                done, pending = await asyncio.wait(aws, return_when=asyncio.FIRST_COMPLETED)

                summary = self._progress_summary()
                await self._emit_progress("goal.progress", {
                    "goal": self.active_goal,
                    "summary": summary,
                })

                for task_node in self.dag.nodes.values():
                    if task_node.status == "failed":
                        retry_counts[task_node.id] = retry_counts.get(task_node.id, 0) + 1
                        if retry_counts[task_node.id] <= self.max_retries:
                            logging.info(f"Retrying task '{task_node.id}' (attempt {retry_counts[task_node.id]}/{self.max_retries})")
                            task_node.status = "pending"
                            task_node.error = ""

            if self.is_running:
                failed_count = sum(1 for n in self.dag.nodes.values() if n.status == "failed")
                if failed_count == 0:
                    self.memory.add_fact(f"Successfully completed autonomous goal: {self.active_goal}", source="autonomy")
                    self.memory.upsert_task(f"Autonomous Goal: {self.active_goal}", status="completed", source="autonomy")
                    await self._emit_progress("goal.complete", {"goal": self.active_goal, "status": "completed"})
                else:
                    self._fail_goal(f"Goal completed with {failed_count} failed tasks.")

        except asyncio.CancelledError:
            pass
        except Exception as e:
            self._fail_goal(f"Execution crashed: {e}")
        finally:
            self.is_running = False
            self.active_goal = None

    async def _plan_dag(self) -> bool:
        """Query LLM to generate the task graph."""
        if not self.backend:
            return False
            
        messages = [{"role": "user", "content": f"Create a task graph for this goal: {self.active_goal}"}]
        
        try:
            chunks = []
            async for chunk in self.backend.respond(
                system_prompt=PLANNING_PROMPT,
                messages=messages,
                tools=[],
                tool_executor=None,
                memory=None,
                brain_context=None
            ):
                chunks.append(chunk)
                
            raw_response = "".join(chunks).strip()
            
            # Clean up markdown
            if raw_response.startswith("```json"):
                raw_response = raw_response[7:]
            elif raw_response.startswith("```"):
                raw_response = raw_response[3:]
            if raw_response.endswith("```"):
                raw_response = raw_response[:-3]
                
            tasks_data = json.loads(raw_response.strip())
            
            if not isinstance(tasks_data, list):
                return False
                
            for t in tasks_data:
                node = TaskNode(
                    id=t.get("id"),
                    description=t.get("description"),
                    assigned_role=t.get("assigned_role", "generalist"),
                    dependencies=t.get("dependencies", [])
                )
                self.dag.add_node(node)
                
            logging.info(f"Planned DAG with {len(self.dag.nodes)} nodes.")
            return len(self.dag.nodes) > 0
            
        except Exception as e:
            logging.error(f"Failed to plan DAG: {e}")
            return False

    async def _execute_node(self, node: TaskNode) -> None:
        """Delegate a single task to the Swarm and update DAG state."""
        try:
            logging.info(f"Executing DAG Node '{node.id}': {node.description}")
            
            parent_context = self.dag.get_parent_outputs(node.id)
            full_description = node.description
            if parent_context:
                full_description += f"\n\nContext from dependencies:\n{parent_context}"
                output = await self.swarm.delegate_task_with_context(node.assigned_role, node.description, parent_context)
            else:
                output = await self.swarm.delegate_task(node.assigned_role, node.description)
            
            # Simple heuristic for failure detection from swarm
            if "Sub-agent" in output and "failed" in output:
                 self.dag.mark_failed(node.id, output)
            else:
                 self.dag.mark_completed(node.id, output)
                 
        except Exception as e:
            self.dag.mark_failed(node.id, str(e))

    def _fail_goal(self, reason: str):
        self.memory.add_fact(f"Failed autonomous goal: {self.active_goal}. Reason: {reason}", source="autonomy")
        self.memory.upsert_task(f"Autonomous Goal: {self.active_goal}", status="failed", source="autonomy")
