# Jervis AI

A Python-first, agentic personal assistant (Jarvis / Jervis) with autonomous capabilities, plugin system, vision, voice, and Actor-based architecture.

## Features

- Conversational assistant with a Jarvis-style persona
- Agent loop with planning, tool use, and memory
- Power-mode configuration for a more capable local assistant
- Hyper-context brain layer with contextual recall, focus candidates, topic tracking, and follow-up resolution
- Persistent tiered memory (episodes, compression, graph store, vector semantic recall)
- Live web research with source links (DuckDuckGo)
- Enhanced internet self-learning with cooldown + background learning
- Autonomous background learning with knowledge gap detection & cooldown
- Tool synthesis — dynamic tool creation & runtime plugin installation
- Plugin system — load user & bundled plugins via `ToolSpec`
- Vision-based screen analysis & GUI automation (screenshot, click, type, press key)
- Voice input/output with TTS
- Actor-based engine architecture (EventBus, AssistantActor, AutonomyActor, GuardianActor, etc.)
- Autonomous agents — Goal DAG executor with retry & progress tracking
- A2A (Agent-to-Agent) protocol for sub-agent spawning
- Reactive triggers (file watcher + event-driven)
- System Guardian — threat monitoring, tarpit/honeypot, canary files, defense actions
- Workspace RAG — ChromaDB workspace indexing & search
- Sandboxed Python code execution
- MCP client/server tool integration
- Structured generation & tool argument validation
- Suggestion engine
- Ambient monitor for OS context (active windows)
- Maintenance tasks — proactive idle codebase scanning & test healing
- Configurable backend (local / OpenAI / Ollama) via environment variables
- Clean modular structure for adding more skills

## Quick Start

1. Create a virtual environment.
2. Install dependencies:

```powershell
pip install -r requirements.txt
```

3. Copy the example environment file:

```powershell
Copy-Item .env.example .env
```

4. Choose a backend in `.env`.
5. For local mode, no API key is needed.
6. For OpenAI mode, add your API key to `.env`.
7. Run the assistant:

```powershell
python -m jarvis_ai.main
```

## Backend Modes

### Local mode

Runs with no API key and works out of the box:

```env
JARVIS_BACKEND=local
```

Local mode supports:

- Conversation with a built-in rule-based assistant
- Personal memory via `remember ...` and automatic profile learning
- Context tracking across follow-up prompts like `do it`, `continue`, and `what am i working on`
- Task tracking for current focus and active work
- Notes
- File read and write commands
- Directory listing
- Current time
- Weather lookup
- Live web research summaries
- Workspace inspection
- Opening common desktop apps and websites
- Windows URI apps like Microsoft Store and Settings
- Desktop audio controls like mute, unmute, and volume up/down
- Browser actions like YouTube, music, search, and email compose
- Safe shell command execution
- Internet self-learning for new abilities

Examples:

- `what can you do`
- `inspect workspace`
- `research FastAPI deployment`
- `open windows app store`
- `open youtube`
- `play music`
- `write e mail to test@example.com about meeting`
- `mute audio`
- `unmute audio`
- `volume up`
- `my name is Gourav`
- `i like python automation`
- `i am working on a jarvis desktop assistant`
- `what am i working on`
- `what do you know about me`
- `learn new skill to create QR codes`
- `test it`
- `do it`

### OpenAI mode

Uses the OpenAI Responses API:

```env
JARVIS_BACKEND=openai
OPENAI_API_KEY=your_key_here
```

### Ollama mode

Uses a local Ollama instance via OpenAI-compatible API:

```env
JARVIS_BACKEND=ollama
OLLAMA_BASE_URL=http://localhost:11434/v1
OLLAMA_MODEL=llama3.2
```

## Power Mode

Controls profile via environment variables:

```env
JARVIS_POWER_MODE=power
JARVIS_CONTEXT_HISTORY_LIMIT=12
JARVIS_INTERNET_SOURCE_LIMIT=5
JARVIS_SHELL_MODE=safe
JARVIS_ALLOW_DESTRUCTIVE_COMMANDS=false
JARVIS_WORKSPACE_ROOT=.
```

`power` mode gives more context and tool awareness. Shell access requires explicit command-style prompts; destructive commands stay blocked unless you deliberately enable trusted shell settings.

## Internet Self-Learning

Jervis can research a requested ability from public web results, save the learned skill in memory, and notify you:

```text
I learned new skill 'create qr codes' - test it.
```

Use:

```text
learn new skill to create QR codes
test it
```

Set `JARVIS_ALLOW_INTERNET_LEARNING=false` to disable this feature.

For one-off research without saving a new skill, use:

```text
research how to deploy FastAPI on Windows
```

### Autonomous Background Learning

Beyond explicit `learn` commands, Jervis detects knowledge gaps automatically during conversation:

- **Knowledge Gap Detection**: Low confidence scores (<0.3) with learning indicators, or follow-up questions indicating lack of understanding trigger autonomous learning
- **Cooldown Mechanism**: Prevents repetitive research on the same topic (1-hour cooldown per topic)
- **Background Execution**: Learning runs in the background without blocking the conversation
- **User Notification**: When background learning completes, a suggestion is added to the response

## Plugin System

Plugins are Python files exposing a `register(registry)` function or a `TOOL_SPEC` instance.

- **User plugins**: `~/.jarvis/plugins/`
- **Bundled plugins**: `jarvis_ai/plugins/`

Example bundled plugins: `joke_tool.py`, `calculator_tool.py`

Plugins are loaded automatically at startup via the `ToolRegistry`.

## Voice Mode

If your microphone and speakers are available, start voice mode with:

```powershell
python -m jarvis_ai.main --voice
```

For microphone support on Windows, you may also need:

```powershell
pip install PyAudio
```

## Vision

Jervis can analyze screens and perform GUI automation:

- `take_screenshot` — Capture the screen
- `describe_screen` — Describe screen contents via LLM
- `click_on_screen` — Click at coordinates or on detected elements
- `type_text` — Type text at the current focus
- `press_key` — Send keyboard shortcuts

## Autonomous Agents

- **Goal DAG Executor** (`autonomy/executor.py`): Decomposes goals into a DAG of tasks with retry & progress tracking
- **Reactive Triggers** (`autonomy/triggers.py`): File watcher + event-driven triggers via the EventBus
- **A2A Protocol** (`autonomy/a2a.py`): Agent-to-Agent protocol for spawning sub-agents with structured communication
- **Swarm Orchestration** (`autonomy/swarm.py`): A2A-powered parallel agent execution
- **Ambient Monitor** (`autonomy/ambient.py`): Monitors OS environment (active windows) for ambient context
- **Maintenance Tasks** (`autonomy/maintenance.py`): Proactive idle codebase scanning & test auto-healing
- **Goal Loop** (`autonomy/loop.py`): Persistent goal execution lifecycle

## System Guardian

Security subsystem that protects the host:

- **Threat Monitoring**: Detects suspicious file/process/network activity
- **Tarpit/Honeypot**: Decoy files to trap unauthorized access
- **Canary Files**: Integrity-checked marker files
- **Defense Actions**: Terminate process, block IP, remove registry key, modify ACL
- **LLM Threat Assessment**: Uses the LLM to classify threats

## Actor Architecture

The engine uses an Actor pattern over an EventBus:

| Actor | Purpose |
|-------|---------|
| `AssistantActor` | Processes user input, generates responses |
| `AutonomyActor` | Manages autonomous goal execution |
| `GuardianActor` | Security threat monitoring & response |
| `KnowledgeGraphActor` | Extracts semantic triples from text |
| `TextIOActor` | Text-based UI input loop |
| `VoiceIOActor` | Voice-based UI input loop |
| `OrchestratorActor` | Routes actions & coordinates subsystems |

## Tool Synthesis

Jervis can dynamically create new tools at runtime:

- `create_tool` — Generate a new tool from a description using the LLM
- `remove_tool` — Remove a dynamically created tool

Includes AST validation and safe import checking.

## Workspace RAG

Index and search your workspace using ChromaDB:

- `index_workspace` — Index all code files in the workspace
- `search` — Semantic search over indexed codebase
- `WorkspaceWatcher` — Auto-reindex on file changes

## Code Interpreter

Sandboxed Python execution for data analysis, visualization, and computation:

- `execute_code` — Run Python code in a restricted sandbox
- `execute_code_with_data` — Pass data context to the sandbox

## Project Layout

- `jarvis_ai/main.py` — CLI entrypoint
- `jarvis_ai/assistant.py` — Main agent runtime (`JarvisAssistant`)
- `jarvis_ai/brain.py` — Local contextual brain, follow-up resolution, knowledge gap detection
- `jarvis_ai/llm.py` — LLM provider wrapper (Local, OpenAI, Ollama)
- `jarvis_ai/memory.py` — Tiered memory (episodes, compression, graph store)
- `jarvis_ai/tools.py` — Tool registry (`ToolRegistry`, `ToolSpec`) and default tool implementations
- `jarvis_ai/voice.py` — Voice input/output helpers
- `jarvis_ai/vision.py` — Screen analysis & GUI automation
- `jarvis_ai/config.py` — Environment-backed settings
- `jarvis_ai/bus.py` — EventBus for Actor communication
- `jarvis_ai/guardian.py` — System security & threat monitoring
- `jarvis_ai/gui.py` — Futuristic dark-theme GUI (CustomTkinter)
- `jarvis_ai/term.py` — Terminal UI helpers
- `jarvis_ai/suggestion.py` — Suggestion engine
- `jarvis_ai/structured.py` — Structured generation & tool argument validation
- `jarvis_ai/mcp_client.py` — MCP client/server tool integration
- `jarvis_ai/workspace_rag.py` — ChromaDB workspace indexing & search
- `jarvis_ai/code_interpreter.py` — Sandboxed Python execution
- `jarvis_ai/tool_synthesis.py` — Dynamic tool creation & runtime plugin installation
- `jarvis_ai/self_learning.py` — Internet self-learning pipeline
- `jarvis_ai/actors/` — Actor implementations for the EventBus architecture
- `jarvis_ai/autonomy/` — Autonomous agents subsystem (executor, triggers, A2A, swarm, ambient, loop, maintenance)
- `jarvis_ai/core/` — Core engine (`JarvisEngine`)
- `jarvis_ai/orchestrator/` — Action orchestrator
- `jarvis_ai/plugins/` — Bundled plugins (joke, calculator)
- `jarvis_ai/interfaces/` — Interface protocols
- `jarvis_ai/storage/` — Local persistent data

## Notes

- Shell access is intentionally restricted to a safe allowlist pattern.
- Voice features are optional and degrade gracefully if audio libraries are unavailable.
- Local mode is the default so the assistant can run without any API key.
- You can swap in your preferred model by changing `.env`.
- This project has a graphify knowledge graph at `graphify-out/`.
