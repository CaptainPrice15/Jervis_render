from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import re
from dataclasses import dataclass, field
from typing import Any, List, Optional, Dict

from jarvis_ai.interfaces.memory import IMemoryStore

# Pre-compiled Regex Patterns for Performance
EXTRACT_CODE_FOCUS_PATTERN = re.compile(
    r"(?:write|create|make|generate)\s+(?:a\s+)?(?:python\s+)?code(?:\s+to|\s+for)?\s*(.*)",
    re.IGNORECASE,
)
EXTRACT_LEARNING_FOCUS_PATTERNS = [
    re.compile(r"\b(?:i\s+want\s+to\s+)?(?:learn|know)(?:ing)?(?:\s+(?:about|how\s+to|to))?\s+(.+)", re.IGNORECASE),
    re.compile(r"\bteach\s+me(?:\s+(?:about|how\s+to))?\s+(.+)", re.IGNORECASE),
    re.compile(r"\bstudy(?:ing)?\s+(.+)", re.IGNORECASE),
    re.compile(r"\bresearch(?:ing)?\s+(.+)", re.IGNORECASE),
    re.compile(r"\blook\s+up\s+(.+)", re.IGNORECASE),
    re.compile(r"\bexplain\s+(.+)", re.IGNORECASE),
    re.compile(r"\bwhat\s+(?:is|are)\s+(.+)", re.IGNORECASE),
    re.compile(r"\bhow\s+(?:to|does)\s+(.+)", re.IGNORECASE),
]
LEARNING_FOCUS_CLEANUP_PATTERN = re.compile(r"\s+(?:work|works|do|does|mean|meaning)$", re.IGNORECASE)
REFERENCE_PRONOUN_PATTERN = re.compile(r"\b(it|that|this|one)\b", re.IGNORECASE)
ENTITY_QUOTED_PATTERN = re.compile(r"['\"]([^'\"]+)['\"]")
ENTITY_WORDS_PATTERN = re.compile(r"\b[A-Z][a-zA-Z0-9]+\b")
TOKEN_PATTERN = re.compile(r"[a-zA-Z0-9']+")
ASSISTANT_ACTIVITY_PATTERN = re.compile(r"what(?: are)? (?:you|u) doing(?: now| right now)?|wyd|whats up|what's up|what is up", re.IGNORECASE)


@dataclass(slots=True)
@trace_class
class PlanEvaluation:
    """Meta-cognitive evaluation of a plan."""
    feasibility_score: float = 0.0
    risk_factors: list[str] = field(default_factory=list)
    alternative_approaches: list[str] = field(default_factory=list)
    resource_estimate: dict[str, Any] = field(default_factory=dict)
    recommended_strategy: str = "direct"
    estimated_steps: int = 1


@dataclass(slots=True)
@trace_class
class BrainContext:
    raw_user_text: str
    resolved_user_text: str
    topic: str
    intent: str
    entities: list[str] = field(default_factory=list)
    related_memories: list[str] = field(default_factory=list)
    context_snapshot: list[str] = field(default_factory=list)
    focus_candidates: list[str] = field(default_factory=list)
    current_focus: str = ""
    active_task: str = ""
    previous_user_message: str = ""
    resolved_reference: str = ""
    action_hint: str = ""
    confidence: float = 0.0
    recent_messages: list[dict[str, Any]] = field(default_factory=list)
    proactive_hint: str = ""
    autonomous_learning_topic: str = ""
    is_ambiguous: bool = False
    needs_clarification: bool = False
    core_directive: str = ""
    # Reasoning Loop additions
    thought_process: list[str] = field(default_factory=list)
    pending_steps: list[str] = field(default_factory=list)
    verification_status: str = "not_started"
    # Closed-Loop Additions
    step_results: Dict[str, Any] = field(default_factory=dict)
    current_step_index: int = 0
    is_replanning: bool = False
    life_state: dict = field(default_factory=dict)
    # Meta-cognitive additions
    plan_evaluation: Optional[PlanEvaluation] = None


@trace_class
class LocalBrain:
    def __init__(self, llm_backend=None):
        self.llm_backend = llm_backend

    def prepare(self, user_text: str, messages: list[dict[str, Any]], memory: IMemoryStore, life_state: dict | None = None) -> BrainContext:
        """
        Phase 4: Cognitive Leap - Enhanced Brain with Reasoning Loop.
        Processes raw text into a structured context for the LLM.
        """
        previous_user_message = _previous_user_message(messages, current_user_text=user_text)
        current_focus = memory.current_focus()
        active_task = memory.active_task()
        resolved_user_text = _resolve_follow_up(user_text, previous_user_message, current_focus, active_task, messages, memory)
        
        topic = _infer_topic(resolved_user_text or user_text)
        intent = _infer_intent(resolved_user_text or user_text, topic)
        entities = _extract_entities(resolved_user_text or user_text)
        
        # Graph-based memory recall (from the new memory.py)
        related_memories = memory.relevant_memories(resolved_user_text or user_text)
        
        # New GraphRAG Context
        if entities:
            # Type ignore since we know it's a MemoryStore not just IMemoryStore
            graph_subgraph = memory.graph_search(entities, max_hops=2) # type: ignore
            graph_context_text = []
            for e in graph_subgraph.get("edges", []):
                graph_context_text.append(f"[{e['source']}] --({e['relation']})--> [{e['target']}]")
            
            if graph_context_text:
                # Add unique graph context blocks
                graph_str = "Graph Knowledge:\n" + "\n".join(list(dict.fromkeys(graph_context_text)))
                if graph_str not in related_memories:
                    related_memories.append(graph_str)
                    
        focus_candidates = _focus_candidates(user_text, previous_user_message, current_focus, active_task, messages)
        resolved_reference = _best_reference_for_follow_up(user_text.lower(), previous_user_message, current_focus, active_task, messages, memory)
        action_hint = _infer_action_hint(user_text)
        context_snapshot = memory.context_snapshot(limit=32)
        proactive_hint = self._infer_proactive_hint_llm(user_text, topic, intent, memory, messages, life_state=life_state)
        
        ctx_temp = BrainContext(
            raw_user_text=user_text,
            resolved_user_text=resolved_user_text,
            topic=topic,
            intent=intent,
            entities=entities,
            related_memories=related_memories,
            context_snapshot=context_snapshot,
            focus_candidates=focus_candidates,
            current_focus=current_focus,
            active_task=active_task,
            previous_user_message=previous_user_message,
            resolved_reference=resolved_reference,
            action_hint=action_hint,
            confidence=_context_confidence(user_text, resolved_user_text, related_memories, resolved_reference),
            recent_messages=messages[-8:] if messages else [],
            proactive_hint=proactive_hint,
            life_state=life_state or {},
        )
        autonomous_learning_topic = _detect_knowledge_gap(memory, ctx_temp)

        # Reasoning Loop: Initial Step Generation
        ctx_temp.thought_process = self._generate_initial_thought(user_text, topic, intent)
        ctx_temp.pending_steps = self._decompose_goal(user_text, topic, intent)

        # Core principles evaluation
        is_ambiguous = ctx_temp.confidence < 0.4 and intent == "unknown" and len(user_text.split()) < 5
        needs_clarification = is_ambiguous and not resolved_reference
        
        request_type = "ambiguous" if is_ambiguous else "incomplete" if len(user_text.split()) < 3 and not resolved_reference and intent == "unknown" else "explicit"

        core_directive = f"[Reasoning] Mode: {request_type}. {ctx_temp.thought_process[0] if ctx_temp.thought_process else ''}\n"
        core_directive += "[Intent Recognition] Goal: {intent}. Focus: {current_focus}. "
        core_directive += "If a multi-step plan is pending, execute the first step and verify before proceeding. "
        
        if needs_clarification:
            core_directive += "The user's query is unclear. Ask a targeted follow-up question. "

        # Meta-cognitive plan evaluation
        plan_evaluation = self.evaluate_plan_quality(
            user_text, ctx_temp.pending_steps, ctx_temp
        )

        return BrainContext(
            raw_user_text=user_text,
            resolved_user_text=resolved_user_text,
            topic=topic,
            intent=intent,
            entities=entities,
            related_memories=related_memories,
            context_snapshot=context_snapshot,
            focus_candidates=focus_candidates,
            current_focus=current_focus,
            active_task=active_task,
            previous_user_message=previous_user_message,
            resolved_reference=resolved_reference,
            action_hint=action_hint,
            confidence=ctx_temp.confidence,
            recent_messages=ctx_temp.recent_messages,
            proactive_hint=proactive_hint,
            autonomous_learning_topic=autonomous_learning_topic,
            is_ambiguous=is_ambiguous,
            needs_clarification=needs_clarification,
            core_directive=core_directive,
            thought_process=ctx_temp.thought_process,
            pending_steps=ctx_temp.pending_steps,
            life_state=life_state or {},
            plan_evaluation=plan_evaluation,
        )

    def _generate_initial_thought(self, text: str, topic: str, intent: str) -> list[str]:
        """Internal monologue to decide the approach."""
        if intent == "learning_request":
            return ["The user wants to acquire knowledge. I should identify the core concept and search for high-authority sources."]
        if intent == "web_research":
            return ["Complex research requested. I need to break this down into multiple queries to get a comprehensive answer."]
        if intent == "code_write":
            return ["Coding task. I must first verify if I have the necessary context/libraries, then plan the logic before writing."]
        return ["Standard interaction. I will match the intent to the available toolset."]

    def _decompose_goal(self, text: str, topic: str, intent: str) -> list[str]:
        """Decompose a complex request into a sequence of atomic steps."""
        if intent == "web_research":
            return ["Identify key search terms", "Execute multiple searches", "Synthesize findings", "Verify accuracy"]
        if intent == "code_write":
            return ["Define requirements", "Outline architecture", "Generate code", "Self-review for bugs"]
        return ["Process request", "Deliver response"]

    def evaluate_plan_quality(
        self,
        goal: str,
        steps: list[str],
        context: BrainContext,
    ) -> PlanEvaluation:
        """Meta-cognitive plan evaluation before execution.
        Uses rule-based heuristics; LLM-based evaluation is available
        via the async evaluate_plan_async() method when prepare() is made async."""
        feasibility = self._assess_feasibility(goal, steps, context)
        risks = self._identify_risks(steps)
        alternatives = self._suggest_alternatives(goal, context)
        resource_est = self._estimate_resources(steps)

        if feasibility > 0.8 and len(steps) <= 2:
            strategy = "direct"
        elif len(risks) == 0 and len(steps) > 2:
            strategy = "parallel"
        elif len(risks) > 1:
            strategy = "sequential"
        else:
            strategy = "dag"

        return PlanEvaluation(
            feasibility_score=feasibility,
            risk_factors=risks,
            alternative_approaches=alternatives,
            resource_estimate=resource_est,
            recommended_strategy=strategy,
            estimated_steps=len(steps),
        )

    async def evaluate_plan_async(
        self,
        goal: str,
        steps: list[str],
        context: BrainContext,
    ) -> PlanEvaluation:
        """Async LLM-based plan evaluation. Falls back to rules if LLM unavailable."""
        if not self.llm_backend or not getattr(self.llm_backend, "is_loaded", False):
            return self.evaluate_plan_quality(goal, steps, context)

        try:
            import json
            prompt = f"""Evaluate this plan and output ONLY valid JSON:

Goal: {goal}
Steps: {', '.join(steps)}
Intent: {context.intent}
Topic: {context.topic}

Output JSON with these fields:
- "feasibility_score": 0.0-1.0
- "risk_factors": list of strings
- "alternative_approaches": list (max 3)
- "recommended_strategy": "direct"/"parallel"/"sequential"/"dag"
- "estimated_steps": int
- "resource_estimate": {{"estimated_time_seconds": int, "llm_calls": int, "tool_calls": int, "memory_operations": int}}
"""

            result = await self.llm_backend.respond_full(
                "You are a plan evaluation AI. Output ONLY valid JSON.",
                [{"role": "user", "content": prompt}],
                [],
                None,
            )
            data = json.loads(result.text.strip())
            return PlanEvaluation(
                feasibility_score=data.get("feasibility_score", 0.5),
                risk_factors=data.get("risk_factors", []),
                alternative_approaches=data.get("alternative_approaches", []),
                resource_estimate=data.get("resource_estimate", {"estimated_time_seconds": 30, "llm_calls": 1, "tool_calls": 0, "memory_operations": 0}),
                recommended_strategy=data.get("recommended_strategy", "sequential"),
                estimated_steps=data.get("estimated_steps", len(steps)),
            )
        except Exception:
            return self.evaluate_plan_quality(goal, steps, context)

    def _assess_feasibility(
        self,
        goal: str,
        steps: list[str],
        context: BrainContext,
    ) -> float:
        """Assess how feasible the plan is given current context."""
        score = 0.5  # Base score
        
        # Boost for clear intent
        if context.intent != "unknown":
            score += 0.2
        
        # Boost for available context
        if context.related_memories:
            score += 0.1
        
        # Boost for resolved references
        if context.resolved_reference:
            score += 0.1
        
        # Penalty for ambiguity
        if context.is_ambiguous:
            score -= 0.2
        
        # Penalty for many steps without dependencies
        if len(steps) > 5:
            score -= 0.1
        
        return min(1.0, max(0.0, score))

    def _identify_risks(self, steps: list[str]) -> list[str]:
        """Identify potential risk factors in the plan."""
        risks = []
        
        risk_indicators = {
            "external_api": ["api", "fetch", "http", "request"],
            "file_operations": ["write", "delete", "move", "copy"],
            "shell_commands": ["shell", "execute", "run command"],
            "network": ["network", "internet", "download"],
            "authentication": ["login", "auth", "credential"],
        }
        
        for step in steps:
            step_lower = step.lower()
            for risk_type, indicators in risk_indicators.items():
                if any(ind in step_lower for ind in indicators):
                    risks.append(f"{risk_type}: {step[:50]}")
        
        return risks

    def _suggest_alternatives(
        self,
        goal: str,
        context: BrainContext,
    ) -> list[str]:
        """Suggest alternative approaches for the goal."""
        alternatives = []
        
        # If intent is web_research, suggest different sources
        if context.intent == "web_research":
            alternatives.append("Use cached/local documentation first")
            alternatives.append("Try multiple search queries with different keywords")
        
        # If intent is code_write, suggest verification
        if context.intent == "code_write":
            alternatives.append("Generate tests alongside code")
            alternatives.append("Use iterative refinement with user feedback")
        
        # If low confidence, suggest clarification
        if context.confidence < 0.5:
            alternatives.append("Ask clarifying questions before proceeding")
        
        return alternatives[:3]  # Limit to 3

    def _estimate_resources(self, steps: list[str]) -> dict[str, Any]:
        """Estimate resources needed for execution."""
        return {
            "estimated_time_seconds": len(steps) * 15,
            "llm_calls": len(steps),
            "tool_calls": sum(1 for s in steps if any(
                kw in s.lower() for kw in ["search", "fetch", "execute", "write", "read"]
            )),
            "memory_operations": len(steps) * 2,
        }

    def verify_step(self, context: BrainContext, step_index: int, output: Any) -> bool:
        """
        Path 1: Closed-Loop Verification.
        Analyzes the output of a specific step to determine if it succeeded.
        """
        if step_index >= len(context.pending_steps):
            return True
            
        step_desc = context.pending_steps[step_index]
        
        # Failure conditions
        if output is None or output == "":
            return False
        if isinstance(output, str) and ("error" in output.lower() or "no results found" in output.lower()):
            return False
            
        context.step_results[step_desc] = output
        return True

    def handle_step_failure(self, context: BrainContext, step_index: int) -> None:
        """Triggers a re-plan when a step fails."""
        failed_step = context.pending_steps[step_index]
        context.is_replanning = True
        context.thought_process.append(f"Step failed: {failed_step}. I need to adjust the plan.")
        
        # Dynamic re-planning logic
        if "search" in failed_step.lower():
            context.pending_steps.insert(step_index, "Refine search queries and try again")
        else:
            context.pending_steps.insert(step_index, "Find alternative method for this step")
            
        context.is_replanning = False

    def _infer_proactive_hint_llm(
        self,
        text: str,
        topic: str,
        intent: str,
        memory: MemoryStore,
        messages: list[dict[str, Any]],
        life_state: dict | None = None,
    ) -> str:
        """Generate a proactive hint using the local LLM when available.
        Falls back to template-based hints if no LLM is loaded."""
        if self.llm_backend and getattr(self.llm_backend, "is_loaded", False):
            try:
                prompt = f"""Given the conversation context, suggest ONE short proactive next step.

Current user intent: {intent}
Current topic: {topic}
Recent conversation: {messages[-3:] if messages else 'None'}
Life state: {life_state or {{}}}

Output just 1-2 sentences suggesting what to do next. Be concise and natural.
If nothing is needed, output an empty string.
"""
                import asyncio
                loop = asyncio.get_event_loop()
                result = loop.run_until_complete(
                    self.llm_backend.respond_full(
                        "You generate short proactive suggestions.",
                        [{"role": "user", "content": prompt}],
                        [],
                        None,
                    )
                )
                hint = result.text.strip().strip('"')
                if hint and len(hint) > 10:
                    return hint
            except Exception:
                pass
        return _infer_proactive_hint(text, topic, intent, memory, messages, life_state)

    def commit(self, memory: MemoryStore, context: BrainContext) -> None:
        memory.set_context_value("last_topic", context.topic)
        memory.set_context_value("last_intent", context.intent)
        memory.set_context_value("last_entities", context.entities[-5:])
        memory.set_context_value("last_user_text", context.raw_user_text)
        memory.set_context_value("last_resolved_user_text", context.resolved_user_text)
        memory.set_context_value("last_action_hint", context.action_hint)

        focus = _focus_from_context(context)
        if focus and context.intent not in {"identity_lookup", "identity"}:
            memory.set_context_value("current_focus", focus)

        if context.intent in {"code_write", "code_refactor", "code_run"} and focus:
            memory.upsert_task(focus, status="active", source="brain")


def _focus_from_context(context: BrainContext) -> Optional[str]:
    if context.entities:
        return context.entities[0]
    if context.resolved_reference:
        return context.resolved_reference
    return context.current_focus or ""


def _previous_user_message(messages: list[dict[str, Any]], current_user_text: str = "") -> str:
    normalized_current = current_user_text.strip()
    skipped_current = False
    for item in reversed(messages):
        if item.get("role") == "user":
            content = str(item.get("content", "")).strip()
            if normalized_current and not skipped_current and content == normalized_current:
                skipped_current = True
                continue
            return content
    return ""


try:
    from jarvis_ai.nlp import NLPClassifier, DependencyResolver
    _nlp_classifier = NLPClassifier()
    _dep_resolver = DependencyResolver()
except Exception:
    _nlp_classifier = None
    _dep_resolver = None


def _infer_topic(text: str) -> str:
    if _nlp_classifier:
        return _nlp_classifier.infer_topic(text)

    lower = text.lower()

    if _is_assistant_activity_question(lower):
        return "assistant_status"
    if any(token in lower for token in {"weather", "temperature", "forecast"}):
        return "weather"
    if any(token in lower for token in {"email", "mail", "gmail"}):
        return "email"
    if any(token in lower for token in {"youtube", "music", "song", "spotify", "video"}):
        return "media"
    if any(token in lower for token in {"automate", "automation", "workflow", "script", "task"}):
        return "automation"
    if any(token in lower for token in {"name", "who am i", "remember", "know about me", "identity"}):
        return "identity"
    if any(token in lower for token in {"system status", "guardian status", "threat status"}):
        return "system_status"
    if any(token in lower for token in {"volume", "mute", "audio", "sound"}):
        return "system"

    if len(text.split()) > 8 and _extract_entities(text):
        if any(token in lower for token in {"code", "library", "architecture", "python", "build", "project"}):
            return "coding"
        return "research"

    if any(token in lower for token in {"research", "look up", "find information", "internet"}):
        return "research"
    if any(token in lower for token in {"learn", "study", "teach", "tutorial", "how to", "what is", "explain"}):
        return "learning"
    if any(token in lower for token in {"python", "code", "refactor", "debug", "script", "function", "class", "algorithm"}):
        return "coding"
    if any(token in lower for token in {"file", "folder", "directory", "path"}):
        return "files"
    if any(token in lower for token in {"control", "settings", "preferences", "configure", "setup"}):
        return "system_control"
    return "general"


def _infer_intent(text: str, topic: str) -> str:
    if _nlp_classifier:
        return _nlp_classifier.infer_intent(text, topic)

    lower = text.lower()

    if _is_assistant_activity_question(lower):
        return "assistant_status"
    if topic == "system_status":
        return "system_query"
    if "refactor" in lower or "refractor" in lower:
        return "code_refactor"
    if _looks_like_self_learning_request(lower):
        return "self_learning"
    if topic == "research":
        return "web_research"
    if topic == "learning":
        return "learning_request"
    if any(token in lower for token in {"who am i", "what is my name", "know about me", "remember about me"}):
        return "identity_lookup"
    if any(token in lower for token in {"open", "launch", "start"}):
        return "open"
    if any(token in lower for token in {"play", "search"}):
        return "media_or_search"
    if topic == "system_control":
        if any(token in lower for token in {"set", "change", "adjust", "modify"}):
            return "system_control_set"
        if any(token in lower for token in {"get", "read", "check", "view"}):
            return "system_control_get"
        return "system_control"
    if topic == "automation":
        if any(token in lower for token in {"create", "build", "make", "generate"}):
            return "automation_create"
        if any(token in lower for token in {"run", "execute", "start"}):
            return "automation_run"
        return "automation"

    if topic in {"research", "coding"} and len(text.split()) > 8:
        return "web_research"

    return "general"


def _looks_like_self_learning_request(lower: str) -> bool:
    markers = {
        "self learn", "self-learn", "teach yourself", "learn new skill", 
        "learn a new skill", "learn new ability", "learn a new ability", 
        "add ability", "gain ability", "learn from internet", 
        "learn from the internet", "learn how to", "learn to", "learn ", "learn about",
    }
    return any(marker in lower for marker in markers)


def _extract_entities(text: str) -> list[str]:
    quoted = ENTITY_QUOTED_PATTERN.findall(text)
    words = ENTITY_WORDS_PATTERN.findall(text)
    entities = quoted + words
    return list(dict.fromkeys(entity for entity in entities if entity))


def _resolve_follow_up(user_text: str, previous_user_message: str, current_focus: str, active_task: str, messages: list[dict[str, Any]], memory: IMemoryStore) -> str:
    lower = user_text.lower().strip()
    if not lower: return user_text
    if _is_assistant_activity_question(lower): return user_text

    if _dep_resolver:
        resolved = _dep_resolver.resolve_follow_up(user_text, previous_user_message, current_focus, active_task)
        if resolved != user_text:
            return resolved
        reference = _best_reference_for_follow_up(lower, previous_user_message, current_focus, active_task, messages, memory)
        if reference:
            return f"{lower} (regarding {reference})"
        return user_text

    reference = _best_reference_for_follow_up(lower, previous_user_message, current_focus, active_task, messages, memory)
    if not reference: return user_text

    words = set(_word_tokens(lower))
    has_reference_pronoun = bool(words & {"it", "that", "this", "one"})

    if any(verb in lower for verb in {"run", "execute"}) and has_reference_pronoun:
        return f"run {reference}"
    if any(verb in lower for verb in {"refactor", "refractor", "improve", "fix"}) and has_reference_pronoun:
        return f"refactor {reference}"
    if "explain" in lower and has_reference_pronoun:
        return f"explain {reference}"

    if _is_low_information_follow_up(lower):
        if "do" in lower and has_reference_pronoun: return f"do {reference}"
        if "continue" in lower or "go ahead" in lower: return f"continue with {reference}"
        if "more" in lower or "elaborate" in lower: return f"tell me more about {reference}"

    if _is_enhanced_follow_up(lower, messages):
        if _looks_like_continuation(lower): return f"continue with {reference}"
        if _looks_like_elaboration(lower): return f"tell me more about {reference}"

    if has_reference_pronoun:
        resolved = REFERENCE_PRONOUN_PATTERN.sub(reference, user_text, count=1)
        if resolved != user_text: return resolved

    return user_text


def _word_tokens(text: str) -> list[str]:
    return TOKEN_PATTERN.findall(text.lower())


def _best_reference_for_follow_up(lower_text: str, previous_user_message: str, current_focus: str, active_task: str, messages: list[dict[str, Any]], memory: MemoryStore) -> str:
    if _is_assistant_activity_question(lower_text): return ""
    candidates = _focus_candidates(lower_text, previous_user_message, current_focus, active_task, messages)
    
    last_resolved = str(memory.context.get("last_resolved_user_text", "")).strip()
    if last_resolved and last_resolved not in candidates:
        _append_unique_candidate(candidates, last_resolved)
        
    last_entities = memory.context.get("last_entities", [])
    if last_entities:
        for entity in last_entities:
            _append_unique_candidate(candidates, entity)
            
    if not candidates: return ""
    if _is_low_information_follow_up(lower_text):
        if lower_text.strip() in {"do it", "do that", "okay", "ok", "go ahead"}:
            return current_focus or active_task or candidates[0]
        return candidates[0]
    return candidates[0]


def _focus_candidates(user_text: str, previous_user_message: str, current_focus: str, active_task: str, messages: list[dict[str, Any]]) -> list[str]:
    candidates = []
    if current_focus: candidates.append(current_focus)
    if active_task: candidates.append(active_task)
    
    # Extract from current text
    entities = _extract_entities(user_text)
    candidates.extend(entities)
    
    # Extract from previous message
    if previous_user_message:
        prev_entities = _extract_entities(previous_user_message)
        candidates.extend(prev_entities)
        
    return list(dict.fromkeys(candidates))


def _append_unique_candidate(candidates: list[str], candidate: str) -> None:
    if candidate and candidate not in candidates:
        candidates.append(candidate)


def _is_low_information_follow_up(lower_text: str) -> bool:
    return len(lower_text.split()) < 4 and any(token in lower_text for token in {"it", "that", "this", "do", "ok", "okay", "yes", "go", "more"})


def _is_enhanced_follow_up(lower_text: str, messages: list[dict[str, Any]]) -> bool:
    return len(lower_text.split()) < 5 and len(messages) > 0


def _looks_like_continuation(lower_text: str) -> bool:
    return any(p in lower_text for p in {"continue", "go ahead", "keep going", "next"})


def _looks_like_elaboration(lower_text: str) -> bool:
    return any(p in lower_text for p in {"more", "elaborate", "detail", "explain further"})


def _infer_action_hint(text: str) -> str:
    lower = text.lower()
    if "search" in lower: return "web_research"
    if "write" in lower or "code" in lower: return "code_write"
    if "learn" in lower: return learn_request_hint(lower)
    return "general_response"


def learn_request_hint(lower: str) -> str:
    if "internet" in lower: return "autonomous_learning"
    return "knowledge_retrieval"


def _context_confidence(user_text: str, resolved_text: str, memories: list[str], reference: str) -> float:
    score = 0.2
    if resolved_text != user_text: score += 0.3
    if memories: score += 0.2
    if reference: score += 0.3
    return min(1.0, score)


def _is_assistant_activity_question(lower_text: str) -> bool:
    return bool(ASSISTANT_ACTIVITY_PATTERN.search(lower_text))


def _detect_knowledge_gap(memory: MemoryStore, ctx: BrainContext) -> str:
    """Identify when autonomous learning would be beneficial."""
    # 1. Skip for assistant status or identity questions
    if ctx.topic in {"assistant_status", "identity"}:
        return ""
    
    # 2. Extract potential topic
    topic = ""
    if ctx.entities:
        topic = ctx.entities[0]
    elif ctx.resolved_reference:
        topic = ctx.resolved_reference
    else:
        topic = ctx.current_focus or ""
        
    if not topic:
        return ""

    topic_lower = topic.lower()
    
    # Skip internal system status queries
    if topic_lower in {"system status", "guardian status", "threat status", "status"}:
        return ""

    # 3. Decision: Should we learn?
    # A gap exists if:
    # - It's an explicit learning request AND we don't know it
    # - OR Confidence is very low (< 0.4) AND it's a topic we haven't researched
    # - OR User is asking "what", "how", "why" about an unknown entity
    
    is_learning_request = ctx.intent == "learning_request"
    is_unknown = topic_lower not in memory.nodes
    low_confidence = ctx.confidence < 0.4
    
    clarification_markers = {"what", "how", "why", "tell me about", "explain"}
    is_asking_clarification = any(m in ctx.raw_user_text.lower() for m in clarification_markers)

    if (is_learning_request or (low_confidence and is_asking_clarification)) and is_unknown:
        # Prevent repetitive attempts
        if memory.should_attempt_learning(topic):
            return topic
            
    return ""


def _infer_proactive_hint(text: str, topic: str, intent: str, memory: MemoryStore, messages: list[dict[str, Any]], life_state: dict | None = None) -> str:
    """Suggest the next logical step based on the current state of the conversation and life context."""
    lower = text.lower()
    focus = memory.current_focus()
    ls = life_state or {}

    # Life-context-aware proactive hints take priority
    if ls.get("break_needed") and topic not in {"assistant_status", "identity"}:
        return "You've been at it for a while. Would you like to take a break? I can hold your place."

    if ls.get("stress_signals", 0) > 0 and topic == "coding":
        return "I notice some system stress. Shall I simplify the current task or run diagnostics?"

    if ls.get("focus_duration_minutes", 0) > 45 and intent == "code_write":
        return "You've been in deep focus for a while. Shall I commit a checkpoint or run tests?"

    if intent == "learning_request" and focus:
        return f"Would you like me to find a practical example of how to apply {focus} in a real project?"

    if topic == "coding" and "error" in lower:
        return "I can analyze the stack trace if you paste it here, or check the related files in your workspace."

    if intent == "web_research" and len(messages) > 2:
        return "I've gathered some initial data. Should I dive deeper into a specific source or summarize the findings now?"

    if intent == "code_write" and focus:
        return f"Once the {focus} code is ready, I can run tests or create documentation for it."

    return ""
