from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(override: bool = False) -> None:
        return None


load_dotenv(override=True)


def _as_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(slots=True)
@trace_class
class Settings:
    backend: str = os.getenv("JARVIS_BACKEND", "local")
    power_mode: str = os.getenv("JARVIS_POWER_MODE", "power")
    assistant_name: str = os.getenv("JARVIS_NAME", "Jarvis")
    owner_name: str = os.getenv("JARVIS_OWNER", "Boss")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    # ollama_host/ollama_model restored for backward compatibility and tests
    ollama_model: str = os.getenv("JARVIS_OLLAMA_MODEL", "gemma4:31b-cloud")
    ollama_host: str = os.getenv("JARVIS_OLLAMA_HOST", "http://localhost:11434")
    allow_shell: bool = _as_bool(os.getenv("JARVIS_ALLOW_SHELL"), True)
    shell_mode: str = os.getenv("JARVIS_SHELL_MODE", "safe")
    allow_destructive_commands: bool = _as_bool(os.getenv("JARVIS_ALLOW_DESTRUCTIVE_COMMANDS"), False)
    allow_internet_learning: bool = _as_bool(os.getenv("JARVIS_ALLOW_INTERNET_LEARNING"), True)
    context_history_limit: int = int(os.getenv("JARVIS_CONTEXT_HISTORY_LIMIT", "40"))
    internet_source_limit: int = int(os.getenv("JARVIS_INTERNET_SOURCE_LIMIT", "5"))
    voice_rate: int = int(os.getenv("JARVIS_VOICE_RATE", "180"))
    voice_id: str = os.getenv("JARVIS_VOICE_ID", "")
    voice_tts_engine: str = os.getenv("JARVIS_VOICE_TTS_ENGINE", "edge")
    # Upgraded STT settings for Indian accent support
    voice_whisper_model: str = os.getenv("JARVIS_VOICE_WHISPER_MODEL", "tiny")
    voice_language: str = os.getenv("JARVIS_VOICE_LANGUAGE", "auto")
    voice_noise_suppression: bool = _as_bool(os.getenv("JARVIS_VOICE_NOISE_SUPPRESSION"), True)
    voice_vad_threshold: float = float(os.getenv("JARVIS_VOICE_VAD_THRESHOLD", "0.35"))
    enable_voice_greeting: bool = _as_bool(os.getenv("JARVIS_ENABLE_VOICE_GREETING"), True)
    mcp_servers_path: Path = Path(os.getenv("JARVIS_MCP_SERVERS", str(Path.home() / ".jarvis" / "mcp_servers.json")))
    memory_path: Path = Path(os.getenv("JARVIS_MEMORY_PATH", "jarvis_ai/storage/memory.json"))
    notes_path: Path = Path(os.getenv("JARVIS_NOTES_PATH", "jarvis_ai/storage/notes.md"))
    workspace_root: Path = Path(os.getenv("JARVIS_WORKSPACE_ROOT", "."))
    # Vector memory (ChromaDB) - enabled by default for better recall
    enable_vector_memory: bool = _as_bool(os.getenv("JARVIS_ENABLE_VECTOR_MEMORY"), True)

    # Local LLM settings (llama-cpp-python / Ollama)
    enable_local_llm: bool = _as_bool(os.getenv("JARVIS_ENABLE_LOCAL_LLM"), True)
    local_llm_backend: str = os.getenv("JARVIS_LOCAL_LLM_BACKEND", "auto")  # "auto" | "llama_cpp" | "ollama" | "none"
    local_llm_path: str = os.getenv("JARVIS_LOCAL_LLM_PATH", "")
    local_llm_model_name: str = os.getenv("JARVIS_LOCAL_LLM_MODEL", "phi-3-mini-4k-instruct")
    local_llm_max_tokens: int = int(os.getenv("JARVIS_LOCAL_LLM_MAX_TOKENS", "2048"))
    local_llm_temperature: float = float(os.getenv("JARVIS_LOCAL_LLM_TEMPERATURE", "0.7"))
    local_llm_n_ctx: int = int(os.getenv("JARVIS_LOCAL_LLM_N_CTX", "4096"))
    local_llm_n_threads: int = int(os.getenv("JARVIS_LOCAL_LLM_N_THREADS", "0"))  # 0 = auto

    # Guardian settings - enabled by default for full agentic AI
    enable_guardian: bool = _as_bool(os.getenv("JARVIS_ENABLE_GUARDIAN"), True)
    guardian_monitor_interval: int = int(os.getenv("JARVIS_GUARDIAN_MONITOR_INTERVAL", "60"))
    guardian_sensitivity: str = os.getenv("JARVIS_GUARDIAN_SENSITIVITY", "high")
    guardian_auto_respond: bool = _as_bool(os.getenv("JARVIS_GUARDIAN_AUTO_RESPOND"), False)
    
    # Autonomy settings - enabled by default for full agentic AI
    enable_autonomy: bool = _as_bool(os.getenv("JARVIS_ENABLE_AUTONOMY"), True)
    enable_ambient_context: bool = _as_bool(os.getenv("JARVIS_ENABLE_AMBIENT_CONTEXT"), True)
    enable_scheduled_tasks: bool = _as_bool(os.getenv("JARVIS_ENABLE_SCHEDULED_TASKS"), True)
    enable_idle_maintenance: bool = _as_bool(os.getenv("JARVIS_ENABLE_IDLE_MAINTENANCE"), True)
    ambient_monitor_interval: int = int(os.getenv("JARVIS_AMBIENT_MONITOR_INTERVAL", "30"))
    autonomy_max_iterations: int = int(os.getenv("JARVIS_AUTONOMY_MAX_ITERATIONS", "25"))
    memory_limit_mb: int = int(os.getenv("JARVIS_MEMORY_LIMIT_MB", "1000"))
    enable_workspace_rag: bool = _as_bool(os.getenv("JARVIS_ENABLE_WORKSPACE_RAG"), False)

    # LifeContext settings
    enable_life_context: bool = _as_bool(os.getenv("JARVIS_ENABLE_LIFE_CONTEXT"), True)
    life_context_interval: int = int(os.getenv("JARVIS_LIFE_CONTEXT_INTERVAL", "15"))

    # Wellness settings
    enable_wellness: bool = _as_bool(os.getenv("JARVIS_ENABLE_WELLNESS"), True)
    wellness_monitor_interval: int = int(os.getenv("JARVIS_WELLNESS_MONITOR_INTERVAL", "60"))
    wellness_work_interval: int = int(os.getenv("JARVIS_WELLNESS_WORK_INTERVAL", "25"))

    # Relationship settings
    enable_relationship: bool = _as_bool(os.getenv("JARVIS_ENABLE_RELATIONSHIP"), True)



    # Email settings
    enable_email: bool = _as_bool(os.getenv("JARVIS_ENABLE_EMAIL"), False)
    email_imap_server: str = os.getenv("JARVIS_EMAIL_IMAP_SERVER", "")
    email_imap_port: int = int(os.getenv("JARVIS_EMAIL_IMAP_PORT", "993"))
    email_smtp_server: str = os.getenv("JARVIS_EMAIL_SMTP_SERVER", "")
    email_smtp_port: int = int(os.getenv("JARVIS_EMAIL_SMTP_PORT", "587"))
    email_username: str = os.getenv("JARVIS_EMAIL_USERNAME", "")
    email_password: str = os.getenv("JARVIS_EMAIL_PASSWORD", "")
    email_check_interval: int = int(os.getenv("JARVIS_EMAIL_CHECK_INTERVAL", "300"))
    email_notify_unread: bool = _as_bool(os.getenv("JARVIS_EMAIL_NOTIFY_UNREAD"), True)



    # Agent Swarm settings (Master + Specialist Agents)
    enable_agent_swarm: bool = _as_bool(os.getenv("JARVIS_ENABLE_AGENT_SWARM"), True)

    # Hierarchical Agent settings
    agent_max_depth: int = int(os.getenv("JARVIS_AGENT_MAX_DEPTH", "3"))
    agent_resource_budget_mb: float = float(os.getenv("JARVIS_AGENT_RESOURCE_BUDGET_MB", "256"))
    agent_max_children: int = int(os.getenv("JARVIS_AGENT_MAX_CHILDREN", "3"))

    # BDI (Belief-Desire-Intention) settings
    enable_bdi_brain: bool = _as_bool(os.getenv("JARVIS_ENABLE_BDI_BRAIN"), True)
    bdi_belief_confidence_threshold: float = float(os.getenv("JARVIS_BDI_BELIEF_CONFIDENCE_THRESHOLD", "0.5"))
    bdi_max_active_desires: int = int(os.getenv("JARVIS_BDI_MAX_ACTIVE_DESIRES", "5"))

    # Failure Learning settings
    enable_failure_learning: bool = _as_bool(os.getenv("JARVIS_ENABLE_FAILURE_LEARNING"), True)
    failure_pattern_retention_days: int = int(os.getenv("JARVIS_FAILURE_PATTERN_RETENTION_DAYS", "30"))

    # Enhanced Communication settings
    enable_enhanced_comm: bool = _as_bool(os.getenv("JARVIS_ENABLE_ENHANCED_COMM"), True)
    comm_max_message_history: int = int(os.getenv("JARVIS_COMM_MAX_MESSAGE_HISTORY", "1000"))
    comm_rate_limit_per_second: float = float(os.getenv("JARVIS_COMM_RATE_LIMIT_PER_SECOND", "10"))
    comm_rate_limit_per_minute: int = int(os.getenv("JARVIS_COMM_RATE_LIMIT_PER_MINUTE", "300"))

    # Web Dashboard Settings
    enable_dashboard: bool = _as_bool(os.getenv("JARVIS_ENABLE_DASHBOARD"), True)
    dashboard_port: int = int(os.getenv("JARVIS_DASHBOARD_PORT", "8080"))
    server_only: bool = _as_bool(os.getenv("JARVIS_SERVER_ONLY"), False)

    def ensure_storage(self) -> None:
        self.memory_path.parent.mkdir(parents=True, exist_ok=True)
        self.notes_path.parent.mkdir(parents=True, exist_ok=True)


def load_settings() -> Settings:
    settings = Settings()
    settings.ensure_storage()
    return settings
