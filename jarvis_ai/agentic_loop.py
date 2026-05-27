from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import json
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, AsyncIterator, Callable

MAX_PLAN_STEPS = 12
MAX_TOOL_RETRIES = 2


@dataclass(slots=True)
@trace_class
class AgentStep:
    thought: str
    action: str = ""
    action_input: dict[str, Any] = field(default_factory=dict)
    observation: str = ""
    step_number: int = 0
    success: bool = True


@dataclass(slots=True)
@trace_class
class AgentPlan:
    goal: str
    steps: list[str] = field(default_factory=list)
    completed_steps: list[AgentStep] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    context: dict[str, Any] = field(default_factory=dict)


@trace_class
class ReactAgent:
    """
    ReAct (Reasoning + Acting) loop for autonomous task completion.
    The LLM generates structured thoughts and actions, tools are executed,
    observations are fed back, and the loop continues until the goal is met.
    """

    def __init__(self, backend: object, memory, system_prompt: str):
        self.backend = backend
        self.memory = memory
        self.base_system_prompt = system_prompt
        self.current_plan: AgentPlan | None = None

    def _build_react_prompt(self, plan: AgentPlan) -> str:
        plan_context = f"""
You are operating in an autonomous ReAct loop.
Your current goal: {plan.goal}

Plan steps:
{chr(10).join(f'{i+1}. {s}' for i, s in enumerate(plan.steps)) if plan.steps else 'Not yet decomposed.'}

Completed steps:
{chr(10).join(f'Step {s.step_number}: {s.action} -> {"OK" if s.success else "FAILED"}' for s in plan.completed_steps) if plan.completed_steps else 'None yet.'}

Instructions:
- Think step by step. Output your reasoning.
- Then decide if you need a tool or can respond directly.
- When using a tool, use the format:
  THOUGHT: <your reasoning>
  ACTION: <tool_name>
  ACTION_INPUT: <JSON arguments>
- When you have the final answer, output:
  THOUGHT: <summary of what was accomplished>
  FINAL: <your response to the user>
"""
        return self.base_system_prompt + "\n\n" + plan_context

    async def execute_plan(
        self,
        goal: str,
        tools_list: list[dict],
        tool_executor: Callable,
        max_steps: int = MAX_PLAN_STEPS,
    ) -> str:
        initial_decomposition = await self._decompose_goal(goal)
        self.current_plan = AgentPlan(goal=goal, steps=initial_decomposition)

        messages = [{"role": "user", "content": goal}]
        step_count = 0

        while step_count < max_steps:
            step_count += 1
            system_prompt = self._build_react_prompt(self.current_plan)

            response = await self._llm_think(
                system_prompt, messages, tools_list, tool_executor
            )

            thought, action, action_input, final_answer = self._parse_react_response(
                response
            )

            step = AgentStep(
                thought=thought,
                action=action,
                action_input=action_input,
                step_number=step_count,
            )

            if final_answer:
                self.current_plan.completed_steps.append(step)
                return self._summarize_results(final_answer)

            if action and action_input is not None:
                for attempt in range(MAX_TOOL_RETRIES + 1):
                    try:
                        args_json = json.dumps(action_input)
                        observation = await tool_executor(action, args_json)
                        step.observation = observation
                        step.success = True
                        break
                    except Exception as e:
                        observation = f"Error (attempt {attempt + 1}): {e}"
                        step.observation = observation
                        step.success = False

                messages.append(
                    {
                        "role": "assistant",
                        "content": f"THOUGHT: {thought}\nACTION: {action}\nACTION_INPUT: {json.dumps(action_input)}",
                    }
                )
                messages.append(
                    {
                        "role": "system",
                        "content": f"OBSERVATION: {observation[:2000]}",
                    }
                )
            else:
                messages.append(
                    {"role": "assistant", "content": f"THOUGHT: {thought}"}
                )

            self.current_plan.completed_steps.append(step)

        return "I reached the maximum number of steps. Here is what I accomplished so far:\n" + self._summarize_results(
            ""
        )

    async def _decompose_goal(self, goal: str) -> list[str]:
        prompt = f"""Break this goal into a numbered list of up to 6 concrete steps:
Goal: {goal}

Return ONLY the numbered list, each step on its own line starting with a number."""
        try:
            messages = [{"role": "user", "content": prompt}]
            tools = []
            async for chunk in self.backend.respond(
                system_prompt="You are a planning assistant. Break down goals into steps.",
                messages=messages,
                tools=tools,
                tool_executor=None,
                memory=self.memory,
                brain_context=None,
            ):
                pass
            # Simple extraction
            lines = chunk.strip().split("\n")
            steps = []
            for line in lines:
                m = re.match(r"\d+[\.\)]\s*(.+)", line.strip())
                if m:
                    steps.append(m.group(1).strip())
            return steps if steps else [goal]
        except Exception:
            return [goal]

    async def _llm_think(
        self,
        system_prompt: str,
        messages: list[dict],
        tools_list: list[dict],
        tool_executor: Callable,
    ) -> str:
        try:
            response = await self.backend.respond_full(
                system_prompt=system_prompt,
                messages=messages,
                tools=tools_list,
                tool_executor=tool_executor,
                memory=self.memory,
                brain_context=None,
            )
            return response.text
        except Exception as e:
            return f"THOUGHT: Error in LLM call: {e}\nFINAL: I encountered an error: {e}"

    def _parse_react_response(self, response: str) -> tuple[str, str, dict | None, str | None]:
        thought = ""
        action = ""
        action_input: dict | None = None
        final = None

        if "FINAL:" in response:
            parts = response.split("FINAL:", 1)
            thought = parts[0].replace("THOUGHT:", "").strip() if "THOUGHT:" in parts[0] else parts[0].strip()
            final = parts[1].strip()
            return thought, action, action_input, final

        if "THOUGHT:" in response:
            m = re.search(r"THOUGHT:\s*(.+?)(?=ACTION:|FINAL:|$)", response, re.DOTALL)
            if m:
                thought = m.group(1).strip()

        if "ACTION:" in response:
            m = re.search(r"ACTION:\s*(\w+)", response)
            if m:
                action = m.group(1).strip()
            m2 = re.search(r"ACTION_INPUT:\s*(\{.+?\})", response, re.DOTALL)
            if m2:
                try:
                    action_input = json.loads(m2.group(1))
                except json.JSONDecodeError:
                    action_input = {"query": m2.group(1)}

        return thought, action, action_input, final

    def _summarize_results(self, final_answer: str) -> str:
        completed = len(self.current_plan.completed_steps)
        total = len(self.current_plan.steps) if self.current_plan.steps else completed
        summary = f"[Agent Plan] Completed {completed}/{total} steps."
        if final_answer:
            summary += f"\n{final_answer}"
        return summary
