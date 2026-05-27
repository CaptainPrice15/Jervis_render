## graphify

This project has a graphify knowledge graph at graphify-out/.

Rules:
- Before answering architecture or codebase questions, read graphify-out/GRAPH_REPORT.md for god nodes and community structure
- If graphify-out/wiki/index.md exists, navigate it instead of reading raw files
- After modifying code files in this session, run `graphify update .` to keep the graph current (AST-only, no API cost)

## Implementation Roadmap (completed)

Jarvis has been upgraded with the following major features:

### P0: Core Infrastructure
- **P0.1** `jarvis_ai/llm.py` — Ollama local LLM backend using OpenAI-compatible API
- **P0.2** `jarvis_ai/tools.py` — Web search (DuckDuckGo) + URL fetch tools

### P1: External Integration
- **P1.1** `jarvis_ai/mcp_client.py` — MCP client/server tool integration
- **P1.2** `jarvis_ai/workspace_rag.py` — ChromaDB workspace indexing & search
- **P1.3** `jarvis_ai/code_interpreter.py` — Sandboxed Python execution

### P2: Advanced Intelligence
- **P2.1** `jarvis_ai/memory.py` — Tiered memory with episodes + compression
- **P2.2** `jarvis_ai/vision.py` — Vision-based screen analysis & GUI automation
- **P2.3** `jarvis_ai/structured.py` — Structured generation & tool argument validation

### P3: Autonomous Agents
- **P3.1** `jarvis_ai/autonomy/executor.py` — Goal DAG executor with retry & progress tracking
- **P3.2** `jarvis_ai/autonomy/triggers.py` — Reactive triggers (file watcher + event-driven)
- **P3.3** `jarvis_ai/autonomy/a2a.py` — Agent-to-Agent protocol for sub-agent spawning

### P4: Self-Improvement
- **P4.1** `jarvis_ai/tool_synthesis.py` — Dynamic tool creation & runtime plugin installation

### P5: Life Companion & Proactive Intelligence
- **P5.1** `jarvis_ai/life_context.py` — LifeContext engine with real-time user state tracking
  - Time-of-day classification (morning_routine, deep_work, lunch, afternoon, evening, wind_down, night)
  - Cognitive load estimation from window-switch frequency
  - Focus session tracking with deep-work milestone detection
  - Stress signal aggregation from guardian threats and system events
  - Social context inference (meeting, call, presenting, collaborating, alone)
  - Break recommendation engine based on focus duration and session time
  - Emits `life.state_changed` events for reactive actors
- **P5.2** `jarvis_ai/actors/life.py` — LifeActor wrapping the engine, enriching events from guardian/ambient sources
- **P5.3** `jarvis_ai/wellness.py` — Wellness Guardian for health-aware monitoring
  - Session duration & continuous screen time tracking
  - Break scheduling (Pomodoro-style) with due alerts
  - Eye strain risk detection (20-20-20 rule compliance)
  - Sleep hygiene advisories (wind_down at 21:00, sleep_now at 23:00)
  - Stress & burnout risk detection (elevated stress signals + long sessions)
  - Wellness score (0.1–1.0) with multi-factor calculation
  - Emits `wellness.break_due`, `wellness.eye_strain_alert`, `wellness.sleep_advisory`, `wellness.stress_alert`
- **P5.4** `jarvis_ai/actors/wellness.py` — WellnessActor wrapping the monitor, consuming life state for enrichment
- **P5.5** `jarvis_ai/relationship.py` — RelationshipMemory for emotional intelligence
  - Rule-based emotion classification (happy, frustrated, curious, grateful, angry, etc.)
  - Affinity scoring (-5.0 to 5.0) that evolves with each interaction
  - Banter style evolution (formal → friendly → witty → sarcastic based on affinity)
  - Trust tier system (basic → elevated → trusted based on affinity + interaction count)
  - Emotion history timeline for dominant mood tracking
  - Emotional tagging of memory facts for higher recall of charged interactions
- **P5.6** `jarvis_ai/actors/relationship.py` — RelationshipActor enriching the bus with emotion data
- **P5.7** Brain + Assistant integration — Life state, wellness, and relationship state all injected into system prompts and proactive hints

### Tools Registered
- Vision: `take_screenshot`, `describe_screen`, `click_on_screen`, `type_text`, `press_key`
- A2A: `spawn_agent`, `spawn_parallel_agents`
- Synthesis: `create_tool`, `remove_tool`
- Autonomy: `start_goal` (via event bus), DAG executor

## Key Files
- `jarvis_ai/autonomy/a2a.py` — `A2AOrchestrator`, `AgentConversation`, `AgentMessage`
- `jarvis_ai/autonomy/triggers.py` — `ReactiveEngine`, `FileWatcherTrigger`, `EventDrivenTrigger`
- `jarvis_ai/autonomy/swarm.py` — Updated with A2A-powered `run_parallel`
- `jarvis_ai/tool_synthesis.py` — `ToolSynthesizer` with AST validation & safe import checking
