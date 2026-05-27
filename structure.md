# Jervis AI — Per-File Reference

> Full-stack autonomous AI assistant. Every file documented with purpose, key classes, and connections.

---

## Root Files

### `README.md`
Project overview — setup instructions for text mode, voice mode, Gmail, and Google Calendar integration. Lists features and quick-start commands.

### `CLAUDE.md`
Guidance document for Claude Code when editing this repo. Describes code architecture, dev commands (`python -m jarvis_ai.main`), code conventions, Gmail/Calendar setup steps. References `graphify-out/` knowledge graph.

### `GEMINI.md`
Equivalent guidance document for Gemini Code Assist. Same structure as CLAUDE.md.

### `opencode.json`
Configuration for the opencode AI CLI tool — plugin loading, rules, and agent configuration.

### `requirements.txt`
Python dependencies: `pip install -r requirements.txt`. Includes openai, chromadb, faster-whisper, torch, selenium, customtkinter, pyautogui, psutil, plyer, google-api-python-client, etc.

### `.env.example`
Template for all environment variables — backend selection, API keys, voice settings, Guardian, Autonomy, Email, Calendar, Wellness, LifeContext, Dashboard, Agent Swarm, error/timeout settings.

### `.gitignore`
Ignores `__pycache__/`, `.env`, `*.egg-info/`, `dist/`, `build/`, `graphify-out/`, `log/`, `local_models/`, `jarvis_ai/models/`.

### `.jervis_canary.json`
Guardian canary file — used by the security subsystem to detect unauthorized tampering. Contains an empty profile/preferences/facts structure for integrity checking.

### `secrets.json`
Guardian honeypot/decoy file — contains a fake `firebase_credentials` entry to trap unauthorized access attempts.

### `pytest.ini`
Pytest configuration: test path `extra/tests`, file pattern `test_*.py`, verbose mode, max 5 failures. Custom markers: `slow`, `integration`.

### `out.log`
Runtime log output file.

### `jervis_out.txt`
Runtime log output (text format).

### `structure.md`
This file — comprehensive per-file codebase documentation.

---

## `.opencode/`

### `.opencode/opencode.json`
OpenCode plugin configuration — loads the custom `graphify.js` plugin.

### `.opencode/package.json`
NPM dependency: `@opencode-ai/plugin` v1.15.1.

### `.opencode/plugins/graphify.js`
Custom OpenCode plugin (22 lines). Injects a knowledge graph reminder before bash commands. Checks if `graphify-out/graph.json` exists and prepends an echo to read `GRAPH_REPORT.md`. Fires once per session via a `reminded` flag.

---

## `.kiro/specs/agent-orchestration-enhancement/`

Kiro requirements-first feature specification for multi-agent orchestration enhancements.

### `.config.kiro`
JSON metadata identifying the spec by UUID as a `requirements-first` feature-type spec.

### `requirements.md`
590 lines — 35 numbered requirements (R1-R35) with user stories and acceptance criteria. Covers: inter-agent communication, peer-to-peer knowledge sharing, consensus, collaboration sessions, task decomposition, dynamic spawning, resource management, scheduling, health monitoring, auto-recovery, 7 specialist agents, analytics, prompt optimization, tool learning, failure patterns, capability expansion, validation, verification, confidence scoring, human-in-the-loop, hierarchical teams, agent selection, load balancing, capability registry, message parsing, shared memory, state persistence, metrics export.

### `design.md`
~2200 lines — technical architecture with ASCII and Mermaid diagrams. Full Python signatures for: `AgentCommunicationBus`, `SharedWorkingMemory` (TTL/LRU), `ConsensusMechanism`, `CollaborationSession`, `DynamicAgentSpawner`, `AgentResourceManager` (CircuitBreaker), `TaskScheduler`, `AgentHealthMonitor`, `AutoRecoverySystem`. All target `jarvis_ai/agents/`.

### `tasks.md`
~2000 lines — 42 phases, 85+ implementation sub-tasks with checkbox tracking. Phases 1-17 covering Communication Layer through Metrics Export.

---

## `graphify-out/`

Auto-generated knowledge graph from AST-based codebase analysis.

### `GRAPH_REPORT.md`
950+ lines — human-readable graph analysis. Stats: 10,229 nodes, 22,040 edges, 845 communities, 53% extracted / 47% inferred. God nodes: `Settings` (212 edges), `SpecialistAgent` (206), `MemoryStore` (196), `ToolSpec` (170). Lists communities with cohesion scores.

### `graph.json`
316,584 lines — full knowledge graph data (nodes, edges, hyperedges, communities) in JSON.

### `manifest.json`
746 lines — file manifest with MD5 hashes for every tracked source file.

### `cost.json`
Token cost tracking — AST-only, no API cost, 71-80 files processed per run.

### `.graphify_root`
Single line containing project root path.

### `_build_graph.py`, `_merge_extract.py`, `_merge_semantic.py`, `_run_ast.py`, `_split_chunks.py`, `_update_detect.py`, `_update_finish.py`, `_update_pipeline.py`
Internal graphify pipeline scripts — AST analysis, chunking, semantic merging, graph construction, incremental updates.

---

## `jarvis_ai/` — Core Package

### `__init__.py`
Package marker — empty.

### `main.py` — **Entry Point**
**597 lines.** CLI entry: parses `--voice` / `--wake-word`, boots `JarvisEngine`.

**Init sequence:**
1. `setup_logging()` + global `sys.excepthook`
2. `load_settings()` → `Settings`
3. `MemoryStore` creation + load
4. `build_default_tools()` + plugin loading + MCP tool loading
5. LLM backends: `LocalBackend`, `OpenAIBackend`
6. Optional `WorkspaceIndexer` (RAG)
7. `JarvisEngine` + `AgentManager` (swarm)
8. Register all 11+ `Actor`s: AssistantActor, GuardianActor, OrchestratorActor, AutonomyActor, KnowledgeGraphActor, LifeActor, WellnessActor, RelationshipActor, NotificationActor, WebDashboardActor, I/O Actor
9. Calendar + Email integrations
10. Ambient context monitoring (`EmailCalendarContext`)
11. Shutdown handler + engine start

**Key registrations:** GUI tools (`gui_click`, `gui_type`, `gui_press`), agent delegation tools (`delegate_to_agent`, `list_agents`, `delegate_parallel`, `reset_agent`), sub-agent tools (`spawn_agent`, `spawn_parallel_agents`), calendar/email tools.

### `README.md`
304 lines — comprehensive project README inside the package dir. Features list, quick start, backend modes (Local/OpenAI/Ollama), power mode, self-learning, plugin system, voice mode, vision, autonomous agents, guardian, actor table, tool synthesis, project layout (28+ modules).

### `assistant.py` — **JarvisAssistant**
**384 lines.** Master agent runtime. Manages system prompt, brain context, tool execution, reply streaming.

**`JarvisAssistant`:**
- `reply_stream()` — async generator yielding response chunks
- `_build_system_prompt()` — assembles from profile, preferences, tasks, learned abilities, life context, relationship state, agent list
- Cloud routing: complex intents auto-route to OpenAI backend
- Vision-Enhanced Error Recovery: on tool failure, screenshots + GPT-4o analysis
- Autonomous learning: background `_learn_autonomously()` on knowledge gaps
- Suggestion Engine: proactive follow-ups after responses
- Goal detection: `[START_GOAL]` → autonomy event
- Session compression: auto-consolidates every 30 exchanges

**`SYSTEM_PROMPT_TEMPLATE`** — 90-line system prompt covering autonomy, structured reasoning, tool mastery, agentic loop, proactiveness, delegation rules, style guide, and all capabilities.

### `brain.py` — **LocalBrain + BrainContext**
**694 lines.** Cognitive context processor. Analyzes raw input before LLM sees it.

**`LocalBrain.prepare()` pipeline:**
1. `_previous_user_message()` — last user message from history
2. `_infer_topic()` — classifies into: general, coding, research, learning, weather, email, media, system, identity, automation, assistant_status, system_status
3. `_infer_intent()` — fine-grained: code_write, code_refactor, code_run, web_research, learning_request, self_learning, identity_lookup, open, media_or_search, system_control, automation_create, etc.
4. `_extract_entities()` — capitalized words + quoted phrases
5. `_resolve_follow_up()` — pronoun resolution (it/that/this) + low-info follow-ups
6. `relevant_memories()` — vector + keyword + graph recall
7. `graph_search()` — multi-hop entity relationship traversal
8. `_detect_knowledge_gap()` — triggers autonomous learning
9. `PlanEvaluation` — feasibility, risks, alternatives, resource estimation
10. `commit()` — saves topic, intent, entities, focus to memory

**`BrainContext` dataclass** — 30+ fields: raw/resolved text, topic, intent, entities, memories, context_snapshot, focus, action_hint, confidence, proactive_hint, autonomous_learning_topic, is_ambiguous, core_directive, thought_process, pending_steps, step_results, plan_evaluation, life_state.

### `llm.py` — **LocalBackend + OpenAIBackend**
**1069 lines.** LLM response generation backends.

**`LocalBackend`** — rule-based, no API key needed. Routing order:
1. Greetings → casual reply
2. Activity questions → status
3. Capability questions → feature list
4. Agent delegation routing (YouTube, Music, Coding, Research, Email)
5. Skill test/list → learned abilities
6. Self-learning / research topic
7. Workspace inspection / Guardian status
8. Time/date, weather, YouTube, music
9. Email compose, web search, notes
10. File ops, shell, volume
11. Agent swarm delegation (named agents)
12. Learned skill matching, auto-learning
13. Factual queries → deep research
14. Code generation (Python/C# snippets)
15. Code refactoring, execution
16. General fallback

**`OpenAIBackend`** — full streaming + tool-calling loop. Falls back to non-streaming when tool calls detected. Both backends share `_enhance_system_prompt_with_context()` for 100% contextual awareness.

Helper functions: `_extract_chrome_url()`, `_extract_weather_location()`, `_extract_time_location()`, `_extract_youtube_play_query()`, `_extract_music_query()`, `_extract_email_request()`, `_extract_search_query()`, `_build_memory_summary()`, `_generate_python_snippet()`, `_generate_csharp_snippet()`, `_looks_like_shell_command()`.

### `memory.py` — **MemoryStore + VectorMemory**
**611 lines.** Persistent memory layer. Stores everything in `jarvis_ai/storage/memory.json`.

**Data stores:** `profile`, `preferences`, `facts`, `tasks`, `learned_abilities`, `context`, `sessions`, `episodes`, `memory_capsules`, `recent_learning_attempts`.

**Graph Store:** `nodes: Dict[str, MemoryNode]`, `edges: List[MemoryEdge]`. Methods: `graph_search()` (BFS, multi-hop), `add_graph_triples()`, `prune_memory()` (decay stale edges, prune orphan nodes, weight reinforcement).

**`VectorMemory`** — optional ChromaDB semantic search. Methods: `add()`, `query()`.

**Key methods:** `relevant_memories()` (merges vector + keyword + graph), `remember_user_text()` (name extraction + "remember..." statements), `log_exchange()`, `consolidate_memories()` (dedup + prune + compress), `compress_sessions()`, `set_email_context()`, `set_calendar_context()`, `should_attempt_learning()` (1-hour cooldown).

### `config.py` — **Settings**
**141 lines.** Central config from env vars with `.env` support. 70+ settings across groups:
- Backend: `JARVIS_BACKEND`, `OPENAI_API_KEY`, `OPENAI_MODEL`
- Identity: `JARVIS_NAME`, `JARVIS_OWNER`
- Shell: `JARVIS_ALLOW_SHELL`, `JARVIS_SHELL_MODE`, `JARVIS_ALLOW_DESTRUCTIVE_COMMANDS`
- Voice: rate, TTS engine, whisper model, language, noise suppression, VAD, greeting
- Guardian: enable, interval, sensitivity, auto-respond
- Autonomy: enable, max_iterations, ambient context, scheduled tasks, idle maintenance
- LifeContext: enable, interval
- Wellness: enable, monitor_interval, work_interval
- Relationship: enable
- Memory: vector memory (opt-in), workspace RAG, memory limit
- Calendar: Google OAuth creds/token paths
- Email: IMAP/SMTP, ports, credentials, check_interval, notify
- Agent Swarm: enable, max_depth, resource_budget, max_children
- BDI: enable, confidence threshold, max desires
- Failure Learning: enable, retention days
- Enhanced Comm: enable, rate limits
- Dashboard: enable, port

### `tools.py` — **ToolRegistry + ToolSpec**
**1138+ lines (continued).** Tool system — 30+ built-in tools for the LLM and LocalBackend.

**`ToolSpec`** — name, description, input_schema, handler.

**`ToolRegistry`** — register, execute (async + sync support), load_plugins (dynamic .py import), list_for_model (OpenAI tool format), swarm blackboard caching.

**`build_default_tools()`** factory creates:

| Category | Tools |
|----------|-------|
| System | `current_time`, `get_weather`, `set_volume`, `get_system_info`, `list_processes`, `kill_process`, `send_notification`, `get_environment_info` |
| Files/Shell | `list_files`, `run_shell`, `search_files`, `grep_files`, `copy_file`, `move_file`, `delete_file` |
| Code | `execute_python` (sandboxed), `read_document`, `analyze_image` |
| Web | `web_search` (DuckDuckGo), `fetch_url`, `deep_research`, `http_request_tool`, `generate_text` |
| Browser/GUI | `browser_action` (open, search, play_music, play_youtube, compose_email), `open_target` (apps/URLs/files) |
| Vision | `take_screenshot`, `describe_screen`, `click_on_screen`, `type_text`, `press_key` |
| Memory | `save_note`, `read_notes` |
| Data | `query_database`, `list_db_tables`, `get_db_schema`, `copy_to_clipboard`, `read_clipboard` |
| Meta | `create_tool`, `remove_tool` |
| Agent | `delegate_to_agent`, `list_agents`, `delegate_parallel`, `reset_agent`, `spawn_agent`, `spawn_parallel_agents` |
| Context | `get_context_summary` |
| Calendar | `get_calendar_events`, `create_calendar_event` |
| Email | `get_emails`, `read_email`, `send_email` |

Timezone support: 20+ cities, US/EU/AU DST calculations. Security: high-risk shell commands diverted to mock tarpit sandbox.

### `bus.py` — **EventBus + Event**
**95 lines.** Internal async message bus for actor architecture.

- `Event(topic, source, data, timestamp)` — structured message
- `EventBus` — async pub/sub with wildcard `*`
- Methods: `subscribe()`, `unsubscribe()`, `emit()`, `start()`, `stop()`
- Topics: `system.shutdown`, `autonomy.start_goal`, `orchestrator.approve`, `context_update`, `THREAT_DETECTED`, `user.input`, `assistant.response`, `life.state_changed`, etc.

### `voice.py` — **VoiceIO + VoiceConfig**
**291 lines.** Voice I/O with lazy-loading for memory efficiency.

- `VoiceConfig(*, rate, voice_id, tts_engine, whisper_model, language, noise_suppression, vad_threshold)`
- `VoiceIO`: manages TTS (Piper, offline neural voice) + STT (Whisper with Indian accent support)
- Lazy STT: torch/whisper loaded only on first `listen()` → saves ~2GB RAM
- Barge-in: speech during TTS triggers interrupt
- Piper worker thread for zero-latency streaming
- Auto-downloads Piper model from HuggingFace
- `get_voice_instance()` — singleton pattern

### `hotword.py` — **HotwordDetector**
**133 lines.** Wake-word detection for "Hey Jarvis" mode.

- Dual engine: Porcupine (Picovoice, cloud) → OpenWakeWord (local ONNX) → disabled
- Thread-based audio stream processing
- `on_detected` callback when wake word heard
- Auto-fallback chain

### `vision.py` — **VisionAgent**
**112 lines.** Vision capabilities via GPT-4o.

- `take_screenshot()` — pyautogui
- `VisionAgent.describe_screen()`, `locate_and_click()`, `type_text()`, `press_key()`
- Used by tools.py for vision tools and assistant.py for error recovery

### `self_learning.py` — **learn_ability_from_internet()**
**454 lines.** Autonomous skill acquisition from web research.

- Searches DuckDuckGo for topic, crawls top sources, extracts structured `LearnedSkill`
- `LearnedSkill`: topic, description, summary, sources (list of InternetSource), practice_prompt
- `_search_duckduckgo()` — HTML scraping of DDG results
- `_http_get()` — download with size limit / timeout
- `_html_to_text()` — extract readable text from HTML
- Shared with `research_agent.py` and `tools.py`

### `code_interpreter.py` — **execute_code()**
**127 lines.** Sandboxed Python execution.

- AST validation: blocks ctypes, socket, multiprocessing, exec, eval, compile, __import__
- 30s timeout, 200MB memory limit, restricted filesystem, no network
- `execute_code_with_data()` — passes JSON data via stdin
- `install_deps()` — pip install within sandbox

### `system_logger.py`
**151 lines.** Structured logging with `@trace_class` / `@trace_call` decorators.

- Rotating file handler (50MB, 5 backups) + console handler
- Logs to `log/jervis_activity.log`
- `get_system_logger()` — singleton accessor

### `suggestion.py` — **SuggestionEngine**
**121 lines.** Proactive follow-up suggestions after each response.

- `generate_suggestions(brain_context)` → list of strings
- Categories: maintenance, wellness, learning, general
- Filters owner name and ignored terms

### `tool_synthesis.py` — **ToolSynthesizer**
**155 lines.** Runtime tool creation.

- `synthesize(name, desc, schema, handler_body)` — generates plugin file + registers
- AST-safe: restricted builtins, banned imports (os, subprocess, socket, etc.)
- `remove_tool()` — removes dynamically created tool
- Tools persisted in `jarvis_ai/plugins/`

### `agentic_loop.py` — **ReactAgent**
**231 lines.** ReAct (Reasoning + Acting) autonomous agent loop.

- `ReactAgent`: `execute_plan()`, `_decompose_goal()`, `_llm_think()`, `_parse_react_response()` (THOUGHT/ACTION/ACTION_INPUT/FINAL parsing)
- `AgentStep` dataclass: thought, action, action_input, observation, success
- `AgentPlan` dataclass: goal, steps, completed steps, context
- Constants: `MAX_PLAN_STEPS = 12`, `MAX_TOOL_RETRIES = 2`

### `email_client.py` — **EmailClient + EmailConfig**
**168 lines.** Gmail IMAP/SMTP integration.

- `EmailConfig`: IMAP/SMTP server, port, credentials
- `EmailClient`: `get_inbox(folder, limit, unread_only)`, `send_email(to, subject, body)`
- MIME decoding with charset fallback
- `format_email_list()`, `format_email()` — human-readable

### `jarvis_calendar.py` — **CalendarClient**
**129 lines.** Google Calendar API integration.

- OAuth 2.0 flow (auto browser, pickle token persistence)
- `get_upcoming_events()`, `get_events_for_date()`, `get_today_events()`, `get_tomorrow_events()`
- `create_event(summary, start_time, end_time, description, location)`
- `format_event_list()`, `format_event()` — human-readable

### `email_calendar_context.py` — **EmailCalendarContext**
**186 lines.** Ambient context monitoring for proactive awareness.

- Background thread checks emails + calendar every N seconds
- Detects new unread emails / new calendar events → emits `ContextUpdate`
- `get_current_context()` → email + calendar snapshot
- `format_context_summary()` → human-readable string

### `workspace_rag.py` — **WorkspaceIndexer**
ChromaDB-based RAG for workspace code files.

- `WorkspaceIndexer.initialize()` → connect ChromaDB
- `collect_files()` → walk workspace by code extensions, skip ignored dirs
- `chunk_file()` → split by function/class definitions
- `index_workspace()` → upsert chunks
- `search(query, limit=5)` → formatted results with scores

### `voice_recognition.py` — **IndianAccentRecognizer**
Advanced STT pipeline optimized for Indian accents.

- `AudioPreprocessor`: highpass filter, noise suppression, AGC, pre-emphasis
- `WhisperSTT`: faster-whisper wrapper with Indian-language optimization
- `GoogleFallbackSTT`: Google Speech for en-IN + Indian languages
- `IndianAccentRecognizer`: Silero VAD (tuned for Indian voice) + Whisper → Google fallback cascade
- `listen_stream()`: real-time streaming with partial callbacks

### `life_context.py` — **LifeContextEngine**
Anticipatory context engine. Continuously builds `LifeState` snapshot.

- `LifeState(*, time_of_day, day_type, active_app, active_project, cognitive_load, focus_duration_minutes, stress_signals, system_health, break_needed, social_context, ...)` + `to_dict()`, `summarize()`
- `LifeContextEngine`: continuous async loop evaluating every N seconds
- Monitors: active window (pygetwindow), window switch frequency (cognitive load), focus sessions, break intervals, system health (psutil), social context (meeting/call/presenting)
- Emits `life.state_changed` via EventBus

### `wellness.py` — **WellnessMonitor**
Health-focused metrics and proactive alerting.

- `WellnessState(*, session_duration, total_screen_today, break_count, eye_strain_risk, sleep_advisory, stress_level, burnout_risk, wellness_score)`
- `WellnessMonitor`: break reminders (Pomodoro), eye strain (20-20-20 rule), sleep advisory (21:00/23:00), stress/burnout detection, wellness score (0.1-1.0)
- Emits `wellness.break_due`, `wellness.eye_strain_alert`, `wellness.sleep_advisory`, `wellness.stress_alert`

### `relationship.py` — **RelationshipMemory**
Emotional graph / relationship tracking.

- `BanterStyle`: FORMAL, FRIENDLY, WITTY, SARCASTIC
- `TrustTier`: BASIC, ELEVATED, TRUSTED
- `UserEmotion`: 11 emotions (NEUTRAL, HAPPY, FRUSTRATED, etc.)
- `RelationshipState`: affinity_score (-5 to 5), banter_style, trust_tier, emotion, interaction counts
- `RelationshipMemory`: `classify_emotion()` (rule-based), `record_interaction()`, `_affinity_delta()`, `_evolve_banter_style()`, `_check_trust_tier()`

### `guardian.py` — **SystemGuardian**
Autonomous system security guardian.

- `SystemGuardian`: monitors processes (WMI + psutil + LLM assessment), network connections, registry (Run keys), memory injection (PAGE_EXECUTE_READWRITE), file system (canary files + ~/.ssh, ~/.aws), tarpit listeners (ports 2222, 4444, 33899)
- `enhance_tools_with_guardian_capabilities()` — registers `get_threat_status` and `get_guardian_status` tools
- Emits `THREAT_DETECTED` on EventBus

### `gui.py` — **JervisApp**
~1500 lines. Desktop GUI with customtkinter. Futuristic "Cognitive OS" interface.

- `JervisApp(ctk.CTk)`: Chat Interface tab (animated GIF background, chat bubbles, mic button, EXECUTE button), Cognitive Core tab (system metrics, BDI stats, failure stats), Agent Swarm tab (13 agent cards), Agent Hierarchy tab (tree visualization), Settings tab (dark mode, voice, auto-execution)
- `DetailedSystemMonitor`: progress bars for system metrics, agent orchestration, BDI state, failure learning
- Standalone `__main__` block wires up full stack

### `gui_backup.py`
Backup copy of gui.py — older version without hierarchical agent factory and advanced BDI/failure features.

### `gui_agentic.py`
Supplemental/instructional module — documents how to connect agentic features (BDI, Hierarchical Factory, Failure Learning, Enhanced Communication) to the GUI. Contains code snippets and integration instructions.

### `mcp_client.py` — **MCPToolManager**
Model Context Protocol client for external stdio-based MCP servers.

- `MCPServerConfig(name, command, args, env)`
- `MCPClient`: `connect()`, `list_tools()`, `call_tool()`, `close()`
- `MCPToolManager`: manages multiple servers, exposes `tool_specs_for()` as (name, description, schema, handler) tuples for the tool registry

### `api_client.py` — **http_request()**
Lightweight HTTP client using only stdlib.

- `http_request(method, url, headers, body, timeout)` → formatted response string
- Handles HTTP errors, URL errors, SSL, timeouts, JSON pretty-printing
- Used by `tools.py` as the `http_request_tool` tool

### `clipboard_utils.py`
Clipboard read/write with pyperclip + ctypes Win32 fallback.

- `get_clipboard()`, `set_clipboard(text)`
- Used by `tools.py`

### `db_client.py` — **SQLite query client**
Safe SQLite interface for the assistant.

- `query_sqlite(database_path, query, limit=50)` → pipe-separated table
- `list_tables_sqlite()`, `get_table_schema_sqlite()`
- Used by `tools.py`

### `document_reader.py`
Multi-format document reader.

- `read_document(file_path, max_chars=50000)` → dispatches by extension
- Format support: PDF (PyPDF2/pdfminer), DOCX (python-docx), XLSX (openpyxl), CSV, JSON, XML, TXT, MD, source code
- `analyze_image_with_llm()` → sends to VisionAgent
- Used by `tools.py`

### `research_agent.py` — **deep_research()**
Multi-source web research agent.

- `deep_research(query, max_sources=8)` → searches DuckDuckGo, fetches pages, extracts relevant excerpts, synthesizes via LLM or simple concatenation fallback
- `_extract_relevant(text, query)` → score sentences by query term overlap
- Used by `tools.py`

### `background_tasks.py` — **BackgroundTaskManager**
Scheduled async background task runner.

- `ScheduledTask(name, interval, callback, enabled, one_shot)`
- `BackgroundTaskManager`: `add_task()`, `remove_task()`, `start()`, `stop()`
- Supports sync and async callbacks
- Used by `main.py`

### `structured.py`
Utility for structured data extraction and formatting.

- `extract_json(text)` — parses JSON from LLM output (handles ```json fences)
- `format_as_table(data, max_rows=20)` — pipe-separated aligned table

### `notifications.py` — **Desktop notifications**
Dual backend: WinRT toast → Plyer fallback → log warning.

- `send_notification(title, message, app_id="Jervis AI")`
- Used by `actors/notifier.py`

### `memory_profile.py`
Memory profiling script. Measures RSS at each init stage of Jervis to verify < 500MB target.

- Stages: Python baseline → config → core imports → tools → LLM → actors → swarm → RAG → guardian → voice
- `python -m jarvis_ai.memory_profile`

---

## `jarvis_ai/actors/` — EventBus Actors

### `__init__.py`
Package marker — empty.

### `assistant.py` — **AssistantActor**
Wraps `JarvisAssistant` into an actor on the EventBus.

- **Subscribes to:** `user.input` (main trigger → streams response chunks), `system.startup` (emits greeting), `life.state_changed`, `relationship.state_changed`, `wellness.break_due`, `wellness.eye_strain_alert`, `wellness.sleep_advisory`, `wellness.stress_alert`
- **Emits:** `assistant.response` (text chunks), `assistant.response_completed`, `greeting.ready`
- Greeting logic: time-of-day awareness, banter style, cooldown, optional voice greeting
- Life/Relationship states injected into assistant on every change

### `autonomy.py` — **AutonomyActor**
Wraps `AutonomyManager` for autonomous goal execution.

- **Subscribes to:** `autonomy.start_goal`
- **Emits:** `assistant.response`
- Exposes `self.swarm` for sub-agent spawning

### `guardian.py` — **GuardianActor**
Wraps `SystemGuardian` for security monitoring.

- Conditionally creates `SystemGuardian` (if `settings.enable_guardian`)
- Calls `enhance_tools_with_guardian_capabilities()` to register guardian tools
- Guardian runs its own monitoring loops internally

### `hotword.py` — **HotwordIOActor**
Always-on "Hey Jarvis" mode.

- **Subscribes to:** `assistant.response`, `assistant.response_completed`, `greeting.ready`
- **Emits:** `hotword.detected`, `user.input`, `system.shutdown`
- Manages response gate to prevent overlapping I/O
- Supports partial transcription display, exit commands, voice acknowledgements

### `io.py` — **TextIOActor + VoiceIOActor**
Two I/O modes for user interaction.

- **TextIOActor:** CLI input with readline history, persistent command history file, optional TTS
- **VoiceIOActor:** Voice-first input, always speaks responses via TTS
- **Both subscribe to:** `assistant.response`, `assistant.response_completed`, `greeting.ready`
- **Both emit:** `user.input`, `system.shutdown`

### `knowledge.py` — **KnowledgeGraphActor**
Background knowledge graph builder.

- Extracts semantic triples (subject-relation-object) from user input using LLM
- **Subscribes to:** `user.input` (min 3 words), `memory.new_fact`
- Calls `memory.add_graph_triples(triples)`

### `life.py` — **LifeActor**
Wraps `LifeContextEngine` for ambient context.

- **Subscribes to:** `guardian.threat_detected` (stress signals), `ambient.context_changed`, `user.input` (break acknowledgement), `system.startup`, `life.acknowledge_break`
- **Emits:** `life.state_changed` with full LifeState dict

### `wellness.py` — **WellnessActor**
Wraps `WellnessMonitor` for health metrics.

- **Subscribes to:** `life.state_changed`, `system.startup`, `wellness.acknowledge_break`
- **Emits:** `wellness.initialized`
- Underlying monitor emits: `wellness.break_due`, `wellness.eye_strain_alert`, `wellness.sleep_advisory`, `wellness.stress_alert`

### `relationship.py` — **RelationshipActor**
Wraps `RelationshipMemory` for emotion/trust tracking.

- **Subscribes to:** `user.input`, `system.startup`
- **Emits:** `relationship.state_changed`

### `notifier.py` — **NotificationActor**
Bridges internal events to OS desktop notifications.

- **Subscribes to:** `wellness.break_due`, `wellness.eye_strain_alert`, `wellness.sleep_advisory`, `wellness.stress_alert`, `guardian.threat_detected`
- Converts each to a native notification via `notifications.send_notification()`

### `orchestrator.py` — **OrchestratorActor**
Wraps `ActionOrchestrator` for action approval pipeline.

- **Subscribes to:** `THREAT_DETECTED`, `action.submit`, `orchestrator.approve`, `orchestrator.reject`, `orchestrator.revert`, `orchestrator.request_pending_summary`
- **Emits:** `assistant.response` (action results)

### `web_dashboard.py` — **WebDashboardActor**
Async HTTP server on port 8080 with SSE stream.

- **Subscribes to:** `*` (all events → forwarded to SSE clients)
- **Emits:** `user.input`, `orchestrator.approve`, `orchestrator.reject`
- Routes: `/api/events` (SSE), `/api/state` (JSON), `/api/memory`, `/api/action/approve`, `/api/action/reject`, `/api/chat` (POST), static file serving

---

## `jarvis_ai/agents/` — Specialist Sub-Agent Swarm

### `__init__.py`
Package marker — exports `AgentManager`, `SpecialistAgent`, `BaseAgent`, etc.

### `README.md`
Documentation for the agent system architecture.

### `manager.py` — **AgentManager**
Master agent manager. Registers and delegates to specialist agents.

- Lazy initialization: agents created on first delegation
- `delegate(agent_name, task, context)` → delegates to named agent
- `delegate_parallel(task_list, context)` → concurrent delegation
- `list_agents()` → roster with task counts
- `reset_agent(name)` → clears conversation history

### `base.py` — **BaseAgent**
Base class for all specialist agents.

- Common lifecycle: system prompt, message handling, tool access subset
- `_build_messages()`, `reply()`, `reply_stream()`

### `factory.py` — **AgentFactory**
Factory for creating agent instances with correct system prompts and tool subsets.

### `research_agent.py` — **ResearchAgent**
Multi-source deep research specialist. Generates search queries, fetches sources, synthesizes findings.

### `coding_agent.py` — **CodingAgent**
Code generation, review, and debugging specialist.

### `youtube_agent.py` — **YouTubeAgent**
YouTube search and playback specialist.

### `music_agent.py` — **MusicAgent**
Music streaming specialist (YouTube Music).

### `email_agent.py` — **EmailAgent**
Email reading, sending, and management specialist.

### `system_agent.py` — **SystemAgent**
System administration and monitoring specialist.

### `data_analyst_agent.py` — **DataAnalystAgent**
Data analysis, statistics, and visualization specialist.

### `automation_agent.py` — **AutomationAgent**
Workflow automation specialist.

### `documentation_agent.py` — **DocumentationAgent**
Documentation generation specialist.

### `security_agent.py` — **SecurityAgent**
Security analysis specialist.

### `testing_agent.py` — **TestingAgent**
Code testing and QA specialist.

### `planner_agent.py` — **PlannerAgent**
Task planning and decomposition specialist.

### `learning_agent.py` / `learning.py` — **LearningAgent**
Self-learning and knowledge acquisition specialist.

### `prompts/`
Directory of system prompt templates for each specialist agent.

### `agent_selector.py`
Context-aware agent selection logic — picks best agent for a given task based on capability matching.

### `agent_state_persistence.py`
Persists and restores agent conversation state across sessions.

### `analytics.py`
Performance analytics for agent execution (response times, success rates, etc.).

### `bdi.py`
Belief-Desire-Intention architecture for cognitive state modeling.

### `bdi_integration.py`
Integration layer connecting BDI brain to the agent system.

### `capability_expander.py`
Dynamic capability expansion — agents can discover and acquire new capabilities.

### `capability_registry.py`
Registry of all agent capabilities with descriptions and input schemas.

### `collaboration.py`
Agent collaboration session management — multi-agent task coordination.

### `confidence.py`
Confidence scoring for agent outputs.

### `consensus.py`
Multi-agent consensus mechanism — voting, negotiation, escalation.

### `failure.py`
Failure pattern tracking at the agent level.

### `failure_learning.py`
Learning from failure patterns to improve future behavior.

### `health.py`
Agent health monitoring — responsive checks, heartbeat, status reporting.

### `hierarchical_factory.py`
Factory for creating hierarchical agent teams (parent/child agent trees).

### `hierarchy.py`
Hierarchical agent team management — tree structures, delegation chains, resource allocation.

### `human_loop.py`
Human-in-the-loop checkpoint integration — pause execution for user approval.

### `lifecycle.py`
Agent lifecycle management — creation, initialization, active, suspension, destruction.

### `load_balancer.py`
Load balancing across agents — distributes tasks based on current capacity.

### `message_parser.py`
Structured message parser for inter-agent communication.

### `metrics_exporter.py`
Exports agent performance metrics for monitoring and dashboards.

### `orchestration.py`
Agent orchestration — coordinates multi-step workflows across agents.

### `prompt_optimizer.py`
Optimizes LLM prompts for better agent performance (compression, relevance scoring).

### `protocol.py`
Inter-agent communication protocol definition.

### `protocol_v2.py`
Enhanced protocol v2 with priority queues, correlation IDs, broadcast support.

### `recovery.py`
Agent auto-recovery system — restarts crashed agents, replays failed tasks.

### `resource_manager.py`
Agent resource management — CPU, memory, and tool allocation with CircuitBreaker.

### `scheduler.py`
Time-based agent task scheduling.

### `shared_memory.py`
Shared working memory across agents — knowledge sharing with TTL/LRU.

### `specialization_manager.py`
Manages agent specialization profiles and capability matching.

### `supervisor.py`
Agent supervisor — monitors subordinate agents, escalates failures.

### `tool_learner.py`
Tool usage learning — agents learn optimal tool selection from experience.

### `tool_negotiation.py`
Tool access negotiation between agents.

### `validation.py`
Output validation — schema checking, format verification, correctness scoring.

### `verification.py`
Cross-agent verification — independent verification of agent outputs.

### `agent_state_persistence.py`
Serializes/deserializes agent state for persistence and recovery.

### `health_test.py`, `lifecycle_test.py`, `recovery_test.py`, `test_hierarchy.py`, `test_lifecycle.py`, `data_analyst_agent_test.py`
Unit tests for individual agent subsystems.

---

## `jarvis_ai/autonomy/` — Autonomous Systems

### `__init__.py`
Exports: `A2AOrchestrator`, `AgentConversation`, `AgentMessage`, `AutonomyManager`, `ReactiveEngine`, `FileWatcherTrigger`, `EventDrivenTrigger`, `SelfCorrectingExecutor`, `FailureAnalysis`, `RecoveryAction`.

### `manager.py` — **AutonomyManager**
Top-level orchestrator for all background autonomous loops.

- On `start()`: starts `AmbientMonitor`, `AutonomyScheduler`, `ResourceOptimizer`, `ReactiveEngine`
- Holds `DAGExecutor` and `SwarmOrchestrator` as on-demand modules

### `a2a.py` — **A2AOrchestrator**
Agent-to-Agent protocol for spawning and communicating with sub-agents.

- `AgentMessage`, `AgentConversation` dataclasses
- `A2AOrchestrator.spawn_agent()` — creates sub-agent with role/goal, calls LLM, awaits `[RESULT: ...]` termination
- `await_agent()` — polling with timeout
- Emits `a2a.completed` / `a2a.failed`

### `swarm.py` — **SwarmOrchestrator**
Manages specialized sub-agents via A2A protocol.

- `delegate_task()`, `delegate_task_with_context()`, `delegate_to_specialist()`, `delegate_parallel_specialists()`, `run_parallel()`

### `dag.py` — **TaskDAG**
Directed Acyclic Graph for task decomposition with dependencies.

- `TaskNode(id, description, dependencies, status, assigned_role)`
- `TaskDAG`: `add_node()`, `get_ready_tasks()`, `mark_running/completed/failed()`, `is_complete()`, `get_parent_outputs()`

### `executor.py` — **DAGExecutor**
Takes a goal, uses LLM to plan a DAG, executes concurrently via `SwarmOrchestrator`.

- `start_goal()` → `_plan_and_execute()`: LLM generates JSON task array → parsed into `TaskDAG` → concurrent execution with retries + deadlock detection
- `PLANNING_PROMPT` constant

### `loop.py` — **GoalLoop**
AutoGPT-style goal loop. LLM self-prompts until `[GOAL_COMPLETE]` or `[GOAL_FAILED]`.

- Caps iterations at `settings.autonomy_max_iterations`

### `self_correction.py` — **SelfCorrectingExecutor**
Failure analysis and recovery.

- `FailureAnalysis`: error classification (timeout, tool_error, validation, resource, network), recoverability
- `RecoveryAction`: retry, retry_modified, redelegate, skip, abort
- `SelfCorrectingExecutor.analyze_failure()`, `get_recovery_action()`, `generate_alternative()`

### `triggers.py` — **ReactiveEngine**
Reactive trigger system.

- `FileWatcherTrigger`: polls file mtime changes → emits `file.changed`
- `EventDrivenTrigger`: registers handlers on event topics → emits `trigger.fired`
- `ReactiveEngine`: manages both

### `ambient.py` — **AmbientMonitor**
Monitors active window title via pygetwindow.

- Extracts focus string (heuristics for VS Code, Chrome, terminal)
- Updates memory context via `set_context_value("current_focus", ...)`

### `scheduler.py` — **AutonomyScheduler**
Time-based background scheduling via `schedule` library.

- Daily consolidation at 23:00, hourly maintenance
- Runs `schedule.run_pending()` in a thread every 60s

### `maintenance.py` — **MaintenanceTask + ResourceOptimizer**
Two background maintenance subsystems.

- `MaintenanceTask`: runs pytest, passes failures to LLM for root cause analysis
- `ResourceOptimizer`: polls RSS memory, triggers GC + consolidation if over limit

### `blackboard.py` — **SwarmBlackboard**
Thread-safe singleton cache for expensive results (web searches, RAG).

- `get(key)`, `set(key, value)` with logging

---

## `jarvis_ai/core/`

### `__init__.py`
Package marker — empty.

### `engine.py` — **JarvisEngine**
Headless core engine that boots the entire system.

- `JarvisEngine`: holds `EventBus` + actor list
- `register_actor()`, `start()` (boots bus, starts actors, emits `system.startup`), `stop()` (reverse)

---

## `jarvis_ai/interfaces/`

### `__init__.py`
Package marker — empty.

### `actor.py` — **IActor**
`@runtime_checkable` Protocol requiring: `name` property, `async start(bus)`, `async stop()`.

### `memory.py` — **IMemoryStore**
Abstract base class (abc.ABC) with all memory operations: load/save, facts, profile, preferences, context, tasks, learned abilities, graph, sessions, consolidation.

### `tools.py` — **IToolSpec + IToolRegistry**
Abstract interfaces: `IToolSpec` (name, description, input_schema, handler), `IToolRegistry` (register, load_plugins, list_for_model, execute).

---

## `jarvis_ai/orchestrator/`

### `__init__.py`
Exports: `JarvisAction`, `ActionOrchestrator`.

### `action.py` — **JarvisAction**
Command Pattern base class.

- `async execute()`, `async revert()`, `describe()`, `requires_approval()` (True if priority >= 8)

### `automation_actions.py` — **GUIInteractionAction**
Mouse/keyboard automation via pyautogui.

- Action types: `click`, `type`, `press`
- Always requires approval. Revert returns warning (GUI actions cannot be auto-reverted).

### `defense_actions.py`
Four high-priority defense actions (priority=9):

- `TerminateProcessAction` — psutil terminate + exe path for revert (restart)
- `BlockIPAction` — Windows Firewall netsh advfirewall
- `RemoveRegistryKeyAction` — winreg delete/restore HKCU values
- `ModifyACLAction` — icacls directory lockdown

### `manager.py` — **ActionOrchestrator**
Central action lifecycle manager.

- `submit_action()` → auto-execute low priority, queue high priority (backpressure at 10)
- `approve_action()`, `reject_action()`, `revert_last_action()`
- `handle_threat_event()` → dispatches to defense actions
- `get_pending_summary()` → formatted list of pending actions

---

## `jarvis_ai/plugins/`

### `__init__.py`
Package marker — empty.

### `calculator_tool.py`
Safe math expression evaluator plugin.

- `safe_eval(expression)` — regex-stripped, restricted globals (only math module)
- Exports `CALCULATOR_TOOL_SPEC` (name: `"calculate"`) + `register()` function

### `joke_tool.py`
Random joke generator plugin.

- Exports `JOKE_TOOL_SPEC` (name: `"get_joke"`) + `register()` function
- 10+ hardcoded jokes

---

## `jarvis_ai/storage/`

### `memory.json`
Persistent memory store (auto-generated). Contains all profile, preferences, facts, tasks, context, sessions, learned abilities, episodes, graph data.

### `notes.md`
Persistent notes file (auto-generated).

### `vector_db/`
ChromaDB persistent vector store (optional, created when `JARVIS_ENABLE_VECTOR_MEMORY=true`).

### `.gitkeep`
Ensures storage directory exists in version control.

### `test_*.json`
Various test memory files used by test suites.

### `cli_history.txt`, `gui_history.txt`
Persistent command history for CLI and GUI modes.

### `.aws_credentials_backup.json`, `.jervis_canary.json`
Guardian-related files for security subsystem.

---

## `jarvis_ai/web/`

### `index.html`
Single-page application HTML for the Web Dashboard served on port 8080.

---

## `jarvis_ai/models/`

### `en_US-lessac-medium.onnx.json`
Piper TTS model configuration file. The actual model binary is downloaded at runtime from HuggingFace.

---

## `extra/`

### `AGENTS.md`
Implementation roadmap — P0-P5 tiers of completed features. Covers: Ollama backend, web tools, MCP, RAG, code interpreter, tiered memory, vision, DAG executor, reactive triggers, A2A, tool synthesis, LifeContext, Wellness, RelationshipMemory, Brain/Assistant integration.

### `IMPLEMENTATION_SUMMARY.md`
Summary of follow-up handling and 100% contextual awareness enhancements to `brain.py` and `llm.py`. Shows before/after examples of pronoun resolution and continuation understanding.

### `PLUGIN_SYSTEM_SUMMARY.md`
Plugin system implementation — auto-loading from `~/.jarvis/plugins/` and `jarvis_ai/plugins/`, interface (register function / TOOL_SPEC), bundled examples.

### `SUMMARY_OF_ENHANCEMENTS.md`
Autonomous self-learning and knowledge gap detection enhancements across `memory.py`, `brain.py`, `llm.py`, `suggestion.py`, `assistant.py`.

### `final_demo.py`
135-line demo script. Runs 8 scenarios: learning request, pronoun resolution, code generation, continuation follow-up, clarification, application example, name storage, contextual recall.

### `interactive_test.py`
93-line interactive test with live streaming. 9 test inputs with async output, debug info (resolved text, topic, intent, focus).

### `jarvis_watchdog.py`
61-line process watchdog. Monitors Jervis by PID with psutil. Auto-restarts on crash or >550MB RSS.

### `test_*.py` (various)
Individual test scripts: `test_brain.py`, `test_contextual_awareness.py`, `test_enhanced_brain.py`, `test_graph_rag.py`, `test_guardian_direct.py`, `test_power_assistant.py`, `test_suggestion.py`, etc.

### `tests/`
Organized test suite:

| File | Tests |
|------|-------|
| `conftest.py` | Pytest fixtures (memory, brain, tools, bus, settings) |
| `test_01_config_structured_utils.py` | Config loading, structured data utils |
| `test_02_memory.py` | MemoryStore CRUD, graph, vector |
| `test_03_brain.py` | BrainContext generation, topic/intent/entity extraction, follow-up resolution |
| `test_04_llm_backends.py` | LocalBackend and OpenAIBackend response generation |
| `test_05_tools.py` | All tool registrations and executions |
| `test_06_bus_engine_actors.py` | EventBus, JarvisEngine, Actor lifecycle |
| `test_07_autonomy_swarm_dag.py` | Autonomy manager, swarm, DAG executor, A2A |
| `test_08_life_wellness_relationship_guardian.py` | Context engines, health monitors, security |
| `test_09_self_learning_research_code_docs.py` | Self-learning, deep research, code interpreter, document reader, workspace RAG |
| `test_10_io_plugins_assistant_integration.py` | Voice I/O, plugins, full assistant integration |
| `test_agent_orchestration.py` | Agent orchestration tests |
| `test_storage/` | Test-generated memory JSON files |

---

## `log/`

### `jervis_activity.log`
Runtime log file (auto-generated, rotated at 50MB with 5 backups).

---

## Architecture Summary

```
User Input ──► TextIOActor / VoiceIOActor / HotwordIOActor
                    │  (user.input)
                    ▼
            AssistantActor ──► JarvisAssistant ──► LLM Backend
                    │              │                     │
                    │         ┌────┴────┐           LocalBackend
                    │         │  Brain  │           OpenAIBackend
                    │         │ Memory  │
                    │         │  Tools  │
                    │         └─────────┘
                    │
     ┌──────────────┼──────────────┬──────────────┐
     ▼              ▼              ▼              ▼
 LifeActor   RelationshipActor  KGActor    OrchestratorActor
     │              │              │              │
     ▼              ▼              ▼              ▼
WellnessActor  (state consumed   (graph triples  (action approval
Notifier         by Assistant)     extraction)     pipeline)
     │                                              │
     ▼                                              ▼
 (OS notifications)                        WebDashboardActor
                                                   │
                                            (SSE + REST API)
```
