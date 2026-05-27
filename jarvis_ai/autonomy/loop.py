from jarvis_ai.system_logger import trace_class
import asyncio
import json
from jarvis_ai.config import Settings
from jarvis_ai.interfaces.memory import IMemoryStore
from jarvis_ai.interfaces.tools import IToolRegistry

@trace_class
class GoalLoop:
    """AutoGPT style goal-oriented execution loop."""
    def __init__(self, settings: Settings, memory: IMemoryStore, tools: IToolRegistry, backend: object):
        self.settings = settings
        self.memory = memory
        self.tools = tools
        self.backend = backend
        self.active_goal = None
        self.is_running = False

    async def start_goal(self, goal_description: str):
        """Start a long-running autonomous loop."""
        if self.is_running:
            return "A goal is already running."
            
        self.active_goal = goal_description
        self.is_running = True
        
        # Spawn the loop in the background
        asyncio.create_task(self._run_loop())
        return f"Autonomous goal started: {goal_description}"

    async def _run_loop(self):
        """The core AutoGPT self-prompting loop."""
        loop_history = []
        max_iterations = self.settings.autonomy_max_iterations
        iteration = 0
        
        system_prompt = (
            f"You are operating in FULLY AUTONOMOUS mode to achieve this goal: '{self.active_goal}'.\n"
            "You must self-prompt. Use tools to progress.\n"
            "When the goal is 100% complete, respond with exactly: [GOAL_COMPLETE].\n"
            "If you are stuck and cannot proceed, respond with exactly: [GOAL_FAILED]."
        )
        
        loop_history.append({"role": "user", "content": f"Begin execution for goal: {self.active_goal}"})
        
        self.memory.upsert_task(f"Autonomous Goal: {self.active_goal}", status="in_progress", source="autonomy")
        
        async def tool_executor(name: str, args_json: str) -> str:
            try:
                return await self.tools.execute(name, args_json)
            except Exception as e:
                # Log traceback for unexpected errors
                import traceback
                tb = traceback.format_exc()
                self.memory.add_fact(f"Unexpected tool execution error in autonomy loop: {tb}", source="autonomy_loop")
                return f"Tool Error: {str(e)}"
        
        try:
            while self.is_running and iteration < max_iterations:
                iteration += 1
                
                chunks = []
                async for chunk in self.backend.respond(
                    system_prompt=system_prompt,
                    messages=loop_history,
                    tools=self.tools.list_for_model(),
                    tool_executor=tool_executor,
                    memory=self.memory,
                    brain_context=None # Simplification for autonomous loop
                ):
                    chunks.append(chunk)
                    
                response = "".join(chunks)
                loop_history.append({"role": "assistant", "content": response})
                
                if "[GOAL_COMPLETE]" in response:
                    self.memory.add_fact(f"Successfully completed autonomous goal: {self.active_goal}", source="autonomy")
                    self.memory.upsert_task(f"Autonomous Goal: {self.active_goal}", status="completed", source="autonomy")
                    break
                elif "[GOAL_FAILED]" in response:
                    self.memory.add_fact(f"Failed autonomous goal: {self.active_goal}", source="autonomy")
                    self.memory.upsert_task(f"Autonomous Goal: {self.active_goal}", status="failed", source="autonomy")
                    break
                    
                # Self-prompt for the next iteration based on the tool results
                loop_history.append({"role": "user", "content": "Continue to the next step. If done, output [GOAL_COMPLETE]."})
                
        except Exception as e:
            self.memory.add_fact(f"Goal loop crashed: {str(e)}", source="autonomy")
            
        self.is_running = False
        self.active_goal = None
