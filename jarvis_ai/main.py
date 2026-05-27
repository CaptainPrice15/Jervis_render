from __future__ import annotations
import asyncio
import argparse
import os
import logging
import sys
import traceback
from pathlib import Path

from jarvis_ai.system_logger import setup_logging
from jarvis_ai.config import load_settings
from jarvis_ai.core.engine import JarvisEngine
from jarvis_ai.actors.io import TextIOActor, VoiceIOActor
from jarvis_ai.actors.assistant import AssistantActor
from jarvis_ai.actors.guardian import GuardianActor
from jarvis_ai.actors.orchestrator import OrchestratorActor
from jarvis_ai.actors.autonomy import AutonomyActor
from jarvis_ai.actors.knowledge import KnowledgeGraphActor
from jarvis_ai.actors.life import LifeActor
from jarvis_ai.actors.wellness import WellnessActor
from jarvis_ai.actors.relationship import RelationshipActor
from jarvis_ai.actors.notifier import NotificationActor
from jarvis_ai.actors.hotword import HotwordIOActor
from jarvis_ai.actors.web_dashboard import WebDashboardActor
from jarvis_ai.hotword import HotwordDetector
from jarvis_ai.bus import Event
from jarvis_ai.memory import MemoryStore
from jarvis_ai.tools import build_default_tools, ToolSpec
from jarvis_ai.llm import LocalBackend, OpenAIBackend, create_local_backend
from jarvis_ai.mcp_client import MCPToolManager, MCPServerConfig
from jarvis_ai.orchestrator.automation_actions import GUIInteractionAction

async def async_main() -> None:
    parser = argparse.ArgumentParser(description="Jarvis-style agentic AI assistant")
    parser.add_argument("--voice", action="store_true", help="Enable voice mode")
    parser.add_argument("--wake-word", action="store_true", help="Enable 'Hey Jarvis' always-listening mode")
    args = parser.parse_args()

    setup_logging()

    # Global hook: any unhandled exception gets logged with full traceback
    def global_excepthook(exc_type, exc_value, exc_tb):
        logging.critical("Unhandled exception: %s", traceback.format_exception(exc_type, exc_value, exc_tb))
        sys.__excepthook__(exc_type, exc_value, exc_tb)
    sys.excepthook = global_excepthook

    settings = load_settings()
    
    # 1. Initialize Shared Resources
    memory = MemoryStore(settings.memory_path)
    memory.load()

    # Add startup milestone to memory
    from datetime import datetime
    memory.add_fact(f"Jervis started at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", source="system")
    memory.set_context_value("last_startup", datetime.now().isoformat())

    tools = build_default_tools(
        settings.notes_path,
        settings.allow_shell,
        memory=memory,
        allow_internet_learning=settings.allow_internet_learning,
        shell_mode=settings.shell_mode,
        allow_destructive_commands=settings.allow_destructive_commands,
        workspace_root=settings.workspace_root,
        internet_source_limit=settings.internet_source_limit,
    )
    plugins_dir = Path(__file__).parent / "plugins"
    tools.load_plugins(plugins_dir)

    # Load MCP servers
    mcp_manager = MCPToolManager()
    mcp_config_path = settings.mcp_servers_path
    if mcp_config_path.exists():
        try:
            import json
            mcp_configs = json.loads(mcp_config_path.read_text(encoding="utf-8"))
            for cfg in mcp_configs:
                server_cfg = MCPServerConfig(**cfg)
                ok = await mcp_manager.add_server(server_cfg)
                if ok:
                    for name, desc, schema, handler in mcp_manager.tool_specs_for(server_cfg.name):
                        tools.register(ToolSpec(name, desc, schema, handler))
                    logging.info(f"Loaded MCP tools from '{server_cfg.name}'")
        except Exception as e:
            logging.warning(f"Failed to load MCP servers: {e}")

    fallback_backend = create_local_backend(
        assistant_name=settings.assistant_name,
        owner_name=settings.owner_name,
        allow_internet_learning=settings.allow_internet_learning,
        power_mode=settings.power_mode,
        enable_local_llm=settings.enable_local_llm,
        backend=settings.local_llm_backend,
        model_path=settings.local_llm_path,
        model_name=settings.local_llm_model_name,
        max_tokens=settings.local_llm_max_tokens,
        temperature=settings.local_llm_temperature,
        n_ctx=settings.local_llm_n_ctx,
        n_threads=settings.local_llm_n_threads,
    )
    cloud_backend = None
    if settings.openai_api_key:
        cloud_backend = OpenAIBackend(
            api_key=settings.openai_api_key,
            model=settings.openai_model,
        )
    elif settings.backend == "openai":
        logging.warning("OPENAI_API_KEY not set. Falling back to local backend.")

    primary_backend = cloud_backend if cloud_backend else fallback_backend

    # Initialize Workspace RAG (only import if enabled to save ~500MB)
    workspace_indexer = None
    if settings.enable_workspace_rag:
        from jarvis_ai.workspace_rag import WorkspaceIndexer
        rag_db = settings.memory_path.parent / "vector_db"
        indexer = WorkspaceIndexer(settings.workspace_root, rag_db)
        ok = await indexer.initialize()
        if ok:
            workspace_indexer = indexer
            indexed = await indexer.index_workspace()
            logging.info(f"WorkspaceRAG: {indexed} chunks indexed from '{settings.workspace_root}'")
            # Free indexing overhead
            import gc
            gc.collect()
            async def query_workspace_async(args: dict) -> str:
                return await indexer.search(args.get("query", ""), int(args.get("limit", 5)))
            tools.register(ToolSpec(
                "query_workspace",
                "Search indexed workspace files for relevant code or documentation.",
                {"type": "object", "properties": {
                    "query": {"type": "string", "description": "What to search for"},
                    "limit": {"type": "integer", "description": "Max results", "default": 5}
                }, "required": ["query"]},
                query_workspace_async,
            ))
        else:
            logging.warning("WorkspaceRAG initialization failed. chromadb+sentence-transformers required.")

    # 2. Initialize Engine
    engine = JarvisEngine()

    # Initialize Agent Swarm (Master + Specialist Agents)
    agent_manager = None
    if settings.enable_agent_swarm:
        from jarvis_ai.agents.manager import AgentManager
        agent_manager = AgentManager(settings, memory, tools, primary_backend, bus=engine.bus)
        agent_manager.initialize()
        logging.info(f"Agent Swarm: {len(agent_manager.list_agents())} specialist agents registered (lazy)")

        # Register delegation tools for the master assistant
        async def delegate_to_agent(tool_args: dict) -> str:
            nonlocal agent_manager
            agent_name = tool_args.get("agent_name", "")
            task = tool_args.get("task", "")
            context = tool_args.get("context", "")
            if not agent_name or not task:
                return "Both 'agent_name' and 'task' are required."
            return await agent_manager.delegate(agent_name, task, context=context)

        async def list_agents_tool(tool_args: dict) -> str:
            nonlocal agent_manager
            agents = agent_manager.list_agents()
            if not agents:
                return "No specialist agents are available."
            lines = ["Available specialist agents under Jervis:"]
            for a in agents:
                lines.append(f"  - {a['name']}: {a['description']} (tasks completed: {a['task_count']})")
            return "\n".join(lines)

        async def delegate_parallel_tool(tool_args: dict) -> str:
            nonlocal agent_manager
            tasks = tool_args.get("tasks", [])
            if not tasks:
                return "Provide a list of tasks with 'agent_name' and 'task' fields."
            task_list = [(t["agent_name"], t["task"]) for t in tasks]
            context = tool_args.get("context", "")
            results = await agent_manager.delegate_parallel(task_list, context=context)
            lines = []
            for agent_name, result in results.items():
                lines.append(f"--- {agent_name} ---\n{result[:500]}")
            return "\n\n".join(lines)

        async def reset_agent_tool(tool_args: dict) -> str:
            nonlocal agent_manager
            agent_name = tool_args.get("agent_name", "")
            return agent_manager.reset_agent(agent_name)

        tools.register(ToolSpec(
            "delegate_to_agent",
            "Delegate a specialized task to a named specialist sub-agent (research_agent, music_agent, youtube_agent, coding_agent, system_agent, email_agent). Use list_agents to see available agents.",
            {"type": "object", "properties": {
                "agent_name": {"type": "string", "description": "Name of the specialist agent"},
                "task": {"type": "string", "description": "Task description for the agent"},
                "context": {"type": "string", "description": "Optional context from previous conversation"},
            }, "required": ["agent_name", "task"]},
            delegate_to_agent,
        ))
        tools.register(ToolSpec(
            "list_agents",
            "List all available specialist sub-agents under Jervis with their descriptions and status.",
            {"type": "object", "properties": {}},
            list_agents_tool,
        ))
        tools.register(ToolSpec(
            "delegate_parallel",
            "Delegate multiple tasks to multiple specialist agents in parallel. Provide a list of agent_name/task pairs.",
            {"type": "object", "properties": {
                "tasks": {
                    "type": "array",
                    "description": "List of tasks, each with agent_name and task fields",
                    "items": {
                        "type": "object",
                        "properties": {
                            "agent_name": {"type": "string"},
                            "task": {"type": "string"},
                        },
                        "required": ["agent_name", "task"],
                    },
                },
                "context": {"type": "string", "description": "Optional shared context"},
            }, "required": ["tasks"]},
            delegate_parallel_tool,
        ))
        tools.register(ToolSpec(
            "reset_agent",
            "Reset a specialist agent's conversation history.",
            {"type": "object", "properties": {
                "agent_name": {"type": "string", "description": "Name of the agent to reset"},
            }, "required": ["agent_name"]},
            reset_agent_tool,
        ))

    # Register GUI Tools (Emitting events to Orchestrator)
    async def gui_click(tool_args: dict) -> str:
        action = GUIInteractionAction('click', x=tool_args.get('x'), y=tool_args.get('y'))
        await engine.bus.emit("action.submit", "system", {"action": action})
        return "GUI click action submitted for approval."

    async def gui_type(tool_args: dict) -> str:
        action = GUIInteractionAction('type', text=tool_args.get('text'))
        await engine.bus.emit("action.submit", "system", {"action": action})
        return "GUI type action submitted for approval."

    async def gui_press(tool_args: dict) -> str:
        action = GUIInteractionAction('press', key=tool_args.get('key'))
        await engine.bus.emit("action.submit", "system", {"action": action})
        return "GUI press action submitted for approval."

    tools.register(ToolSpec(
        "gui_click", "Click the mouse at specific x,y coordinates or current position. REQUIRES PRE-APPROVAL.",
        {"type": "object", "properties": {"x": {"type": "integer"}, "y": {"type": "integer"}}}, gui_click
    ))
    tools.register(ToolSpec(
        "gui_type", "Type text using the keyboard. REQUIRES PRE-APPROVAL.",
        {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}, gui_type
    ))
    tools.register(ToolSpec(
        "gui_press", "Press a specific keyboard key (e.g., 'enter', 'tab', 'esc'). REQUIRES PRE-APPROVAL.",
        {"type": "object", "properties": {"key": {"type": "string"}}, "required": ["key"]}, gui_press
    ))



    # Email Integration
    email_client = None
    if settings.enable_email:
        from jarvis_ai.email_client import EmailClient, EmailConfig
        ec = EmailConfig(
            imap_server=settings.email_imap_server,
            imap_port=settings.email_imap_port,
            smtp_server=settings.email_smtp_server,
            smtp_port=settings.email_smtp_port,
            username=settings.email_username,
            password=settings.email_password,
        )
        mail = EmailClient(ec)
        if mail.available:
            email_client = mail
            async def get_emails(tool_args: dict) -> str:
                from jarvis_ai.email_client import EmailClient, EmailConfig
                ec = EmailConfig(
                    imap_server=settings.email_imap_server,
                    imap_port=settings.email_imap_port,
                    smtp_server=settings.email_smtp_server,
                    smtp_port=settings.email_smtp_port,
                    username=settings.email_username,
                    password=settings.email_password,
                )
                client = EmailClient(ec)
                unread_only = tool_args.get("unread_only", False)
                limit = int(tool_args.get("limit", 10))
                emails = client.get_inbox(limit=limit, unread_only=unread_only)
                return client.format_email_list(emails)

            async def read_email(tool_args: dict) -> str:
                from jarvis_ai.email_client import EmailClient, EmailConfig
                ec = EmailConfig(
                    imap_server=settings.email_imap_server,
                    imap_port=settings.email_imap_port,
                    smtp_server=settings.email_smtp_server,
                    smtp_port=settings.email_smtp_port,
                    username=settings.email_username,
                    password=settings.email_password,
                )
                client = EmailClient(ec)
                emails = client.get_inbox(limit=1, unread_only=False)
                if not emails:
                    return "No emails found."
                return client.format_email(emails[0])

            async def send_email(tool_args: dict) -> str:
                from jarvis_ai.email_client import EmailClient, EmailConfig
                ec = EmailConfig(
                    imap_server=settings.email_imap_server,
                    imap_port=settings.email_imap_port,
                    smtp_server=settings.email_smtp_server,
                    smtp_port=settings.email_smtp_port,
                    username=settings.email_username,
                    password=settings.email_password,
                )
                client = EmailClient(ec)
                ok = client.send_email(
                    to=tool_args["to"],
                    subject=tool_args["subject"],
                    body=tool_args["body"],
                )
                return "Email sent." if ok else "Failed to send email."

            tools.register(ToolSpec(
                "get_emails",
                "List recent emails from inbox.",
                {"type": "object", "properties": {
                    "unread_only": {"type": "boolean", "description": "Only unread emails", "default": True},
                    "limit": {"type": "integer", "description": "Max emails", "default": 10},
                }},
                get_emails,
            ))
            tools.register(ToolSpec(
                "read_email",
                "Read the most recent email from inbox.",
                {"type": "object", "properties": {}},
                read_email,
            ))
            tools.register(ToolSpec(
                "send_email",
                "Send an email.",
                {"type": "object", "properties": {
                    "to": {"type": "string", "description": "Recipient email address"},
                    "subject": {"type": "string", "description": "Email subject"},
                    "body": {"type": "string", "description": "Email body text"},
                }, "required": ["to", "subject", "body"]},
                send_email,
            ))
            logging.info("Email tools registered")

    # 4. Initialize Email ambient context for proactive awareness
    email_calendar_context = None
    if settings.enable_email:
        from jarvis_ai.email_calendar_context import EmailCalendarContext
        from jarvis_ai.bus import Event

        def on_context_update(update):
            if settings.enable_ambient_context:
                engine.bus.publish(Event(
                    type="context_update",
                    data={"source": update.source, "summary": update.summary, "details": update.details}
                ))
            if update.source == "email" and settings.email_notify_unread:
                memory.set_context_value("email_notification", update.summary)

        email_calendar_context = EmailCalendarContext(settings, on_update=on_context_update)
        if email_calendar_context.available:
            email_calendar_context.start()
            memory.set_context_value("email_calendar_active", True)

            def sync_context_to_memory():
                if email_calendar_context and email_calendar_context.available:
                    ctx = email_calendar_context.get_current_context()
                    if ctx.get("email"):
                        memory.set_email_context(
                            ctx["email"].get("unread_count", 0),
                            ctx["email"]["recent"][0]["subject"] if ctx["email"].get("recent") else "",
                            ctx["email"]["recent"][0]["from"] if ctx["email"].get("recent") else ""
                        )

            import threading, time
            def context_sync_loop():
                while email_calendar_context and email_calendar_context.available:
                    sync_context_to_memory()
                    time.sleep(300)
            sync_thread = threading.Thread(target=context_sync_loop, daemon=True)
            sync_thread.start()

            async def get_context_summary(_: dict) -> str:
                return email_calendar_context.format_context_summary()

            tools.register(ToolSpec(
                "get_context_summary",
                "Get current email context summary.",
                {"type": "object", "properties": {}},
                get_context_summary,
            ))
            logging.info("Email context monitoring enabled")

    # 3. Register All Actors (full agentic AI: all features enabled)
    assistant_actor = AssistantActor(settings, memory, tools, primary_backend, fallback_backend, cloud_backend, agent_manager=agent_manager)
    engine.register_actor(assistant_actor)
    engine.register_actor(GuardianActor(settings, tools, memory, primary_backend))
    engine.register_actor(OrchestratorActor(memory))
    autonomy_actor = AutonomyActor(settings, memory, tools, primary_backend, agent_manager=agent_manager)
    engine.register_actor(autonomy_actor)
    engine.register_actor(KnowledgeGraphActor(memory, primary_backend))
    engine.register_actor(LifeActor(settings, memory))
    engine.register_actor(WellnessActor(settings, memory))
    engine.register_actor(RelationshipActor(settings, memory))
    engine.register_actor(NotificationActor())

    if settings.enable_dashboard:
        engine.register_actor(WebDashboardActor(settings, memory, assistant=assistant_actor))

    # Initialize background task manager
    from jarvis_ai.background_tasks import BackgroundTaskManager
    bg_tasks = BackgroundTaskManager(bus=engine.bus)
    engine._bg_tasks = bg_tasks  # keep reference for lifecycle

    if settings.server_only:
        logging.info("Running in server-only (headless daemon) mode. Stdin interactive I/O actors bypassed.")
    elif args.wake_word:
        from jarvis_ai.voice import VoiceConfig, get_voice_instance
        voice = get_voice_instance(VoiceConfig(
            rate=settings.voice_rate,
            voice_id=settings.voice_id,
            tts_engine=settings.voice_tts_engine,
            whisper_model=settings.voice_whisper_model,
            language=settings.voice_language,
            noise_suppression=settings.voice_noise_suppression,
            vad_threshold=settings.voice_vad_threshold,
        ))
        porcupine_key = os.getenv("JARVIS_PORCUPINE_KEY", "")
        detector = HotwordDetector(porcupine_key=porcupine_key)
        if not voice or not voice.can_listen or not voice.can_speak or not detector.supported:
            print("Wake-word mode unavailable (missing microphone, speaker, or detector). Falling back to text mode.")
            engine.register_actor(TextIOActor(settings))
        else:
            engine.register_actor(HotwordIOActor(voice, detector, settings))
    elif args.voice:
        from jarvis_ai.voice import VoiceConfig, get_voice_instance
        voice = get_voice_instance(VoiceConfig(
            rate=settings.voice_rate,
            voice_id=settings.voice_id,
            tts_engine=settings.voice_tts_engine,
            whisper_model=settings.voice_whisper_model,
            language=settings.voice_language,
            noise_suppression=settings.voice_noise_suppression,
            vad_threshold=settings.voice_vad_threshold,
        ))
        if not voice or not voice.can_speak:
            print("Voice output unavailable. Falling back to text mode.")
            engine.register_actor(TextIOActor(settings))
        else:
            engine.register_actor(VoiceIOActor(voice, settings))
    else:
        engine.register_actor(TextIOActor(settings))

    # Register A2A multi-agent tools
    async def spawn_sub_agent(tool_args: dict) -> str:
        nonlocal autonomy_actor
        swarm = autonomy_actor.swarm
        if not swarm:
            return "Autonomy not initialized yet."
        return await swarm.delegate_task(
            tool_args.get("role", "generalist"),
            tool_args.get("task", ""),
        )

    async def spawn_parallel_agents(tool_args: dict) -> str:
        nonlocal autonomy_actor
        swarm = autonomy_actor.swarm
        if not swarm:
            return "Autonomy not initialized yet."
        tasks = tool_args.get("tasks", [])
        results = await swarm.run_parallel(
            [(t.get("role", "generalist"), t.get("task", "")) for t in tasks]
        )
        return "\n---\n".join(f"Agent {i+1}: {r}" for i, r in enumerate(results))

    tools.register(ToolSpec(
        "spawn_agent",
        "Spawn a sub-agent with a specific role (researcher, coder, writer, reviewer) to accomplish a task in the background.",
        {"type": "object", "properties": {
            "role": {"type": "string", "description": "Role: researcher, coder, writer, reviewer, generalist"},
            "task": {"type": "string", "description": "Task description for the sub-agent"},
        }, "required": ["role", "task"]},
        spawn_sub_agent,
    ))
    tools.register(ToolSpec(
        "spawn_parallel_agents",
        "Spawn multiple sub-agents that execute in parallel and return their combined results.",
        {"type": "object", "properties": {
            "tasks": {
                "type": "array",
                "description": "List of tasks, each with role and task fields",
                "items": {
                    "type": "object",
                    "properties": {
                        "role": {"type": "string"},
                        "task": {"type": "string"},
                    },
                    "required": ["role", "task"]
                }
            }
        }, "required": ["tasks"]},
        spawn_parallel_agents,
    ))

    async def shutdown_handler(event: Event):
        logging.info("Shutdown requested.")
        
        # Wait for any pending voice output to complete before shutdown
        from jarvis_ai.voice import get_voice_instance
        voice = get_voice_instance()
        if voice and voice.can_speak:
            import time
            start_time = time.time()
            while (not voice._speech_queue.empty() or voice._is_speaking) and (time.time() - start_time < 5.0):
                await asyncio.sleep(0.05)

        await mcp_manager.close_all()
        if email_calendar_context:
            email_calendar_context.stop()
        if hasattr(engine, '_bg_tasks'):
            await engine._bg_tasks.stop()
        await engine.stop()
        
    engine.bus.subscribe("system.shutdown", shutdown_handler)

    # Start background task manager
    if hasattr(engine, '_bg_tasks'):
        await engine._bg_tasks.start()

    # Start the engine
    await engine.start()

def main() -> None:
    try:
        asyncio.run(async_main())
    except KeyboardInterrupt:
        pass

if __name__ == "__main__":
    main()
