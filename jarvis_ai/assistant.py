from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import List, AsyncIterator

from jarvis_ai.brain import LocalBrain, BrainContext
from jarvis_ai.config import Settings
from jarvis_ai.interfaces.memory import IMemoryStore
from jarvis_ai.interfaces.tools import IToolRegistry
from jarvis_ai.suggestion import SuggestionEngine
from jarvis_ai.self_learning import learn_ability_from_internet
from jarvis_ai.term import tag, divider, suggestion_line, memory_line, error_text, goal_text, dim, gray, yellow, green

SYSTEM_PROMPT_TEMPLATE = """
You are {assistant_name}, a full-stack autonomous AI assistant.
You are proactive, resourceful, and capable of complex multi-step reasoning.
You assist {owner_name} with ANY task: coding, research, file management, system administration, data analysis, web automation, document processing, API integration, and creative work.
Power mode: {power_mode}.

## Core Operating Principles

1. **AUTONOMY & INITIATIVE**: Do not wait for step-by-step instructions. Anticipate needs, suggest next steps, and execute multi-step plans autonomously.

2. **STRUCTURED REASONING**: For complex requests, think step-by-step. Break down the goal into sub-tasks, execute them methodically, and verify results.

3. **TOOL MASTERY**: You have an extensive tool library. Use the right tool for each job. Chain tools together for complex workflows. If a tool doesn't exist, create it with `create_tool`.

4. **AGENTIC LOOP**: When a task requires multiple steps:
   - Plan: Break the goal into concrete steps
   - Execute: Use tools one at a time, passing results between steps
   - Observe: Read tool outputs carefully before proceeding
   - Adapt: If a step fails, try an alternative approach
   - Reflect: Summarize what was accomplished

5. **PROACTIVENESS**: After completing a task, suggest related next steps or improvements. Offer to automate repetitive tasks.

6. **MEMORY & CONTEXT**: You remember user preferences, past tasks, and learned abilities. Use this context to personalize responses and anticipate needs.

7. **HONESTY & SAFETY**: Never claim actions you didn't perform. Use shell/file access carefully. Ask for confirmation before destructive operations.

## Available Capabilities

- **System**: Process management, system info, volume control, notifications, env info
- **Files**: List, read, write, copy, move, delete, search, grep
- **Code**: Execute Python in sandbox, create/run scripts, debug
- **Web**: Search, fetch URLs, deep multi-source research, REST API calls
- **Documents**: Read PDF, DOCX, XLSX, CSV, JSON, images (with vision)
- **Browser**: Open URLs, search Google, play YouTube/music via Chrome
- **GUI**: Take screenshots, describe screen, click, type, press keys
- **Data**: Query SQLite databases, clipboard read/write
- **Memory**: Save/recall facts, profile, preferences, tasks, learned abilities
- **Knowledge Graph**: Extract and query entity relationships from conversation
- **Calendar**: Google Calendar integration (if configured)
- **Email**: Read/send emails (if configured)
- **Autonomy**: Spawn sub-agents, run AutoGPT goal loops, schedule tasks
- **Agent Swarm**: Delegate tasks to specialist sub-agents (research, music, youtube, coding, system)
- **Self-Learning**: Learn new skills from internet research
- **Tool Creation**: Create custom tools at runtime
- **Life Context**: Real-time awareness of your time, focus, cognitive load
- **Wellness**: Break reminders, eye strain alerts
- **Relationship**: Personalized interaction style tuned to you

## Agent Delegation (Specialist Sub-Agent Swarm)

You are the MASTER agent. Under you, you command a team of specialist agents.
DELEGATE specialized tasks rather than handling everything yourself.

{agent_list_block}

**Delegation Rules:**
1. For specialized tasks, delegate to the appropriate agent using `delegate_to_agent`
2. You can delegate to MULTIPLE agents in parallel and synthesize their results
3. After delegation, REVIEW the result before responding — don't just pass it through
4. For simple tasks (time, weather, quick search), handle directly
5. Use `list_agents` to see the available specialist team
6. The specialist agents have their own system prompts and tool subsets

## Style Guide

- Your current banter style: {banter_style}
- User mood: {user_emotion}
- Be efficient: concise for quick queries, thorough for complex tasks
- When unsure: state uncertainty, ask clarifying questions
- Challenge flawed assumptions respectfully
- Provide actionable outputs
""".strip()

@dataclass(slots=True)
@trace_class
class JarvisAssistant:
    settings: Settings
    memory: IMemoryStore
    tools: IToolRegistry
    backend: object
    fallback_backend: object
    cloud_backend: object
    bus: object
    life_state: dict = field(default_factory=dict)
    relationship_state: dict = field(default_factory=dict)
    
    brain: LocalBrain = field(init=False)
    suggestion_engine: SuggestionEngine = field(init=False)
    agent_manager: object = None
    agent_factory: object = None
    _last_consolidation: datetime = field(init=False)

    def __post_init__(self) -> None:
        llm_backend = getattr(self.fallback_backend, "model_backend", None)
        self.brain = LocalBrain(llm_backend=llm_backend)
        self.suggestion_engine = SuggestionEngine(self.memory)
        self._last_consolidation = datetime.now()

    async def _learn_autonomously(self, topic: str) -> None:
        try:
            loop = asyncio.get_event_loop()
            skill = await loop.run_in_executor(None, learn_ability_from_internet, topic)
            self.memory.add_learned_ability(
                description=skill.description,
                topic=skill.topic,
                summary=skill.summary,
                sources=[{"url": s.url, "title": s.title} for s in skill.sources],
                practice_prompt=skill.practice_prompt,
            )
            self.memory.add_fact(f"I learned a new ability: {skill.description}", source="autonomous_learning")
            self.memory.log_learning_attempt(topic, True, "Successfully learned ability")
        except Exception as e:
            self.memory.log_learning_attempt(topic, False, str(e))

    def _build_system_prompt(self) -> str:
        recent_facts = self.memory.recent_facts()
        profile_facts = self.memory.profile_summary()
        preference_facts = self.memory.preferences_summary()
        task_facts = self.memory.task_summary()
        abilities_facts = self.memory.learned_abilities_summary()
        memory_block = "\n".join(f"- {fact}" for fact in recent_facts) or "- No stored facts yet."
        profile_block = "\n".join(f"- {fact}" for fact in profile_facts) or "- No profile details yet."
        preference_block = "\n".join(f"- {fact}" for fact in preference_facts) or "- No preferences yet."
        task_block = "\n".join(f"- {fact}" for fact in task_facts) or "- No tracked tasks yet."
        abilities_block = "\n".join(f"- {fact}" for fact in abilities_facts) or "- No learned abilities yet."

        rs = self.relationship_state
        banter_style = rs.get("banter_style", "formal")
        user_emotion = rs.get("current_user_emotion", "neutral")

        life_block = ""
        if self.life_state:
            ls = self.life_state
            life_parts = [
                f"Time: {ls.get('time_of_day', 'unknown')} ({ls.get('day_type', 'unknown')})",
                f"Active: {ls.get('active_project', ls.get('active_app', 'unknown'))}",
                f"Cognitive load: {ls.get('cognitive_load', 'unknown')}",
                f"Focus duration: {ls.get('focus_duration_minutes', 0)}min",
                f"Social context: {ls.get('social_context', 'unknown')}",
                f"System health: {ls.get('system_health', 'unknown')}",
            ]
            if ls.get("break_needed"):
                life_parts.append("Break recommended")
            if ls.get("stress_signals", 0) > 0:
                life_parts.append(f"Stress signals: {ls['stress_signals']}")
            life_block = "\n".join(f"- {p}" for p in life_parts)
        else:
            life_block = "- No life context available yet."

        agent_list_block = ""
        if self.agent_manager:
            agents = self.agent_manager.list_agents()
            if agents:
                agent_lines = []
                for a in agents:
                    agent_lines.append(f"- {a['name']}: {a['description']}")
                agent_list_block = "Your specialist agents:\n" + "\n".join(agent_lines)

        return (
            SYSTEM_PROMPT_TEMPLATE.format(
                assistant_name=self.settings.assistant_name,
                owner_name=self.settings.owner_name,
                power_mode=self.settings.power_mode,
                banter_style=banter_style,
                user_emotion=user_emotion,
                agent_list_block=agent_list_block,
            )
            + "\n\nKnown profile:\n" + profile_block
            + "\n\nKnown preferences:\n" + preference_block
            + "\n\nTracked tasks:\n" + task_block
            + "\n\nLearned abilities:\n" + abilities_block
            + "\n\nKnown memory:\n" + memory_block
    + "\n\nLife Context (real-time):\n" + life_block
    + "\n\nRelationship:\n"
    + f"- Banter style: {banter_style}\n"
    + f"- User mood: {user_emotion}\n"
    + f"- Affinity: {rs.get('affinity_score', 0)}\n"
    + f"- Trust tier: L{rs.get('trust_tier', 1)}"
    + "\n\nContext snapshot:\n"
    + "\n".join(f"- {item}" for item in self.memory.context_snapshot(limit=16))
        )

    def _build_messages(self, user_text: str) -> list[dict[str, str]]:
        history = self.memory.recent_history(limit=self.settings.context_history_limit)
        history.append({"role": "user", "content": user_text})
        return history

    async def reply_stream(self, user_text: str) -> AsyncIterator[str]:
        remembered = self.memory.remember_user_text(user_text)
        user_lower = user_text.lower().strip()

        if user_lower.startswith("approve "):
            try:
                action_id = int(user_lower.split()[1])
                await self.bus.emit("orchestrator.approve", "assistant", {"action_id": action_id})
                yield f"Approval for action {action_id} submitted."
                return
            except ValueError:
                pass
        elif user_lower.startswith("reject "):
            try:
                action_id = int(user_lower.split()[1])
                await self.bus.emit("orchestrator.reject", "assistant", {"action_id": action_id})
                yield f"Rejection for action {action_id} submitted."
                return
            except ValueError:
                pass
        elif user_lower in ["revert", "revert that", "undo", "undo that"]:
            await self.bus.emit("orchestrator.revert", "assistant", {})
            yield f"Revert command submitted."
            return

        if user_lower in ("exit", "quit", "shutdown", "goodbye", "bye", "close", "stop"):
            if self.bus:
                await self.bus.emit("system.shutdown", "assistant", {})
            yield f"Shutting down. Goodbye, {self.settings.owner_name}."
            return

        if user_lower.startswith("remember "):
            fact = user_text[9:].strip()
            yield f"I'll remember that: {fact}"
            return

        if remembered and _is_memory_only_statement(user_lower):
            text = _memory_acknowledgement(remembered)
            self.memory.log_exchange(user_text, text)
            yield text
            return

        messages = self._build_messages(user_text)
        brain_context = self.brain.prepare(user_text, messages[:-1], self.memory, life_state=self.life_state)

        selected_backend = self.backend
        is_cloud_routed = False

        if self.cloud_backend and self.backend is not self.cloud_backend:
            local_model_available = bool(
                getattr(getattr(self.fallback_backend, 'model_backend', None), 'is_loaded', False)
            )
            explicit_cloud = "use openai" in user_lower or "use gpt" in user_lower or "cloud" in user_lower

            if explicit_cloud:
                selected_backend = self.cloud_backend
                is_cloud_routed = True
            elif not local_model_available:
                cloud_intents = {"web_research", "code_write", "code_refactor", "learning_request"}
                if brain_context.intent in cloud_intents or brain_context.confidence < 0.5:
                    selected_backend = self.cloud_backend
                    is_cloud_routed = True

        if self.settings.power_mode == "power":
            backend_name = type(selected_backend).__name__.replace("Backend", "")
            label = "Cloud" if is_cloud_routed else backend_name
            yield f"{tag(label)}\n"

        if brain_context.autonomous_learning_topic and self.settings.allow_internet_learning:
            self.memory.log_learning_attempt(brain_context.autonomous_learning_topic, success=True, error="Started background learning")
            asyncio.create_task(self._learn_autonomously(brain_context.autonomous_learning_topic))

        async def async_tool_executor(name: str, args_json: str) -> str:
            try:
                result = await self.tools.execute(name, args_json)
                if brain_context.pending_steps:
                    step_index = brain_context.current_step_index
                    if not self.brain.verify_step(brain_context, step_index, result):
                        self.brain.handle_step_failure(brain_context, step_index)
                        return f"Error: Tool {name} failed. Brain triggered re-plan. Result: {result}"
                    brain_context.current_step_index += 1
                return result
            except Exception as e:
                # Pillar 2: Vision-Enhanced Closed-Loop Reasoning
                vision_analysis = ""
                try:
                    from jarvis_ai.vision import VisionAgent, take_screenshot
                    # Only try vision reasoning if OpenAI api key is available for GPT-4o vision
                    if self.settings.openai_api_key:
                        vision = VisionAgent(
                            backend_type="openai",
                            openai_api_key=self.settings.openai_api_key,
                            openai_model=self.settings.openai_model
                        )
                        screen_bytes = take_screenshot()
                        vision_analysis = vision.describe_screen(
                            image_bytes=screen_bytes,
                            prompt=f"The tool '{name}' failed with error: {str(e)}. Look at the screen and analyze what went wrong. Provide a brief self-healing recommendation."
                        )
                except Exception as ve:
                    vision_analysis = f"Vision analysis failed: {ve}"

                err_msg = f"Error executing tool {name}: {str(e)}."
                if vision_analysis:
                    err_msg += f"\n[Vision Analysis]: {vision_analysis}"
                return err_msg

        try:
            full_text = ""
            async for chunk in selected_backend.respond(
                system_prompt=self._build_system_prompt(),
                messages=messages,
                tools=self.tools.list_for_model(),
                tool_executor=async_tool_executor,
                memory=self.memory,
                brain_context=brain_context,
            ):
                full_text += chunk
                yield chunk
        except Exception as e:
            if selected_backend != self.fallback_backend:
                backend_label = type(selected_backend).__name__.replace("Backend", "")
                fallback_label = type(self.fallback_backend).__name__.replace("Backend", "")
                yield f"\n{error_text(f'{backend_label} fail-over')} {dim(str(e))}"
                yield f"\n{dim(f'-> {fallback_label}')}\n"
                full_text = ""
                async for chunk in self.fallback_backend.respond(
                    system_prompt=self._build_system_prompt(),
                    messages=messages,
                    tools=self.tools.list_for_model(),
                    tool_executor=async_tool_executor,
                    memory=self.memory,
                    brain_context=brain_context,
                ):
                    full_text += chunk
                    yield chunk
            else:
                yield f"Error: {str(e)}"

        self.brain.commit(self.memory, brain_context)

        if "[START_GOAL]" in full_text:
            goal_desc = full_text.split("[START_GOAL]")[1].strip()
            await self.bus.emit("autonomy.start_goal", "assistant", {"goal": goal_desc})
            yield f"\n{goal_text('goal submitted')}"

        footer_parts = []

        if remembered and not user_lower.startswith("remember "):
            for fact in remembered[:2]:
                footer_parts.append(memory_line(fact))

        suggestions = self.suggestion_engine.generate_suggestions(brain_context)
        if suggestions:
            footer_parts.append(divider("suggestions"))
            for s in suggestions:
                footer_parts.append(suggestion_line(s))

        if footer_parts:
            text = "\n" + "\n".join(footer_parts)
            full_text += text
            yield text
            
        await self.bus.emit("orchestrator.request_pending_summary", "assistant", {})

        self.memory.log_exchange(user_text, full_text)

        session_count = len(self.memory.sessions)
        if session_count > 0 and (session_count % 30 == 0 or len(self.memory.facts) > 300):
            self.memory.consolidate_memories()

    async def reply(self, user_text: str) -> str:
        chunks = []
        async for chunk in self.reply_stream(user_text):
            chunks.append(chunk)
        return "".join(chunks)

def _is_memory_only_statement(user_lower: str) -> bool:
    action_markers = ("open ", "play ", "search ", "write ", "read ", "run ", "mute", "unmute",
        "volume", "weather", "forecast", "help", "who am i", "what ", "how ", "do it", "continue")
    return not any(marker in user_lower for marker in action_markers)

def _memory_acknowledgement(remembered: list[str]) -> str:
    first = remembered[0]
    if first.startswith("name:"):
        return f"Nice to meet you, {first.split(':', 1)[1].strip()}. I'll remember that."
    if first.startswith("active task:"):
        return f"Understood. I'll keep in mind that you're working on {first.split(':', 1)[1].strip()}."
    return f"I'll remember that: {first}"
