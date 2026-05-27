"""
Memory profiling script for Jervis.
Measures RSS at different stages to verify < 500MB target.

Usage: python -m jarvis_ai.memory_profile
"""
import sys
import os
import time

def get_rss_mb():
    """Get current process RSS in MB."""
    try:
        import psutil
        proc = psutil.Process(os.getpid())
        return proc.memory_info().rss / (1024 * 1024)
    except ImportError:
        # Fallback for Windows without psutil
        import ctypes
        from ctypes import wintypes
        
        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]
        
        pmc = PROCESS_MEMORY_COUNTERS()
        pmc.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
        handle = ctypes.windll.kernel32.GetCurrentProcess()
        ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(pmc), pmc.cb)
        return pmc.WorkingSetSize / (1024 * 1024)


def main():
    print("=" * 60)
    print("Jervis Memory Profile")
    print("=" * 60)

    # Stage 0: Baseline
    rss_baseline = get_rss_mb()
    print(f"\n[Stage 0] Python baseline:           {rss_baseline:>8.1f} MB")

    # Stage 1: Import config
    from jarvis_ai.config import load_settings
    rss_config = get_rss_mb()
    print(f"[Stage 1] After config import:       {rss_config:>8.1f} MB (+{rss_config - rss_baseline:.1f})")

    # Stage 2: Load settings
    settings = load_settings()
    rss_settings = get_rss_mb()
    print(f"[Stage 2] After load_settings():     {rss_settings:>8.1f} MB (+{rss_settings - rss_config:.1f})")

    # Stage 3: Import core modules
    from jarvis_ai.memory import MemoryStore
    from jarvis_ai.tools import build_default_tools
    from jarvis_ai.llm import create_local_backend

    # ...

    backend = create_local_backend(
        assistant_name="Jarvis",
        owner_name="User",
        power_mode="power",
    )
    rss_tools = get_rss_mb()
    print(f"[Stage 4] After tools & memory:      {rss_tools:>8.1f} MB (+{rss_tools - rss_core:.1f})")

    # Stage 5: LLM backend
    backend = create_local_backend(
        assistant_name=settings.assistant_name,
        owner_name=settings.owner_name,
        allow_internet_learning=settings.allow_internet_learning,
        power_mode=settings.power_mode,
    )
    rss_backend = get_rss_mb()
    print(f"[Stage 5] After LLM backend:         {rss_backend:>8.1f} MB (+{rss_backend - rss_tools:.1f})")

    # Stage 6: Import actors (no heavy deps)
    from jarvis_ai.actors.io import TextIOActor
    from jarvis_ai.actors.assistant import AssistantActor
    rss_actors = get_rss_mb()
    print(f"[Stage 6] After actor imports:       {rss_actors:>8.1f} MB (+{rss_actors - rss_backend:.1f})")

    # Stage 7: Agent manager (lazy)
    if settings.enable_agent_swarm:
        from jarvis_ai.agents.manager import AgentManager
        mgr = AgentManager(settings, memory, tools, backend)
        mgr.initialize()
        rss_agents = get_rss_mb()
        print(f"[Stage 7] After AgentManager init:   {rss_agents:>8.1f} MB (+{rss_agents - rss_actors:.1f})")
        print(f"          Agents loaded: {len(mgr.agents)} (lazy: {len(mgr._creators)})")
    else:
        rss_agents = rss_actors
        print(f"[Stage 7] Agent swarm disabled:      {rss_agents:>8.1f} MB")

    # Stage 8: Workspace RAG check
    if settings.enable_workspace_rag:
        print(f"[Stage 8] Workspace RAG: ENABLED (would load chromadb+torch)")
    else:
        print(f"[Stage 8] Workspace RAG: DISABLED (saving ~500MB)")

    # Stage 9: Guardian module import (psutil/wmi)
    rss_pre_guardian = get_rss_mb()
    if settings.enable_guardian:
        from jarvis_ai.actors.guardian import GuardianActor
        guardian = GuardianActor(settings, tools, memory, backend)
        rss_guardian = get_rss_mb()
        print(f"[Stage 9] After Guardian init:       {rss_guardian:>8.1f} MB (+{rss_guardian - rss_pre_guardian:.1f})")
    else:
        rss_guardian = rss_pre_guardian
        print(f"[Stage 9] Guardian disabled:          {rss_guardian:>8.1f} MB")
    # Stage 10: VoiceIO (TTS only, STT is lazy)
    rss_pre_voice = get_rss_mb()
    try:
        from jarvis_ai.voice import VoiceConfig, VoiceIO
        voice = VoiceIO(VoiceConfig(
            whisper_model=settings.voice_whisper_model,
        ))
        rss_voice = get_rss_mb()
        print(f"[Stage 10] After VoiceIO (TTS only): {rss_voice:>8.1f} MB (+{rss_voice - rss_pre_voice:.1f})")
        print(f"           can_speak={voice.can_speak}, can_listen={voice.can_listen}, stt_loaded={voice._stt_ready}")
        voice.shutdown()
    except Exception as e:
        rss_voice = rss_pre_voice
        print(f"[Stage 10] VoiceIO skipped: {e}")

    # GC pass
    import gc
    gc.collect()
    rss_final = get_rss_mb()

    print(f"\n{'=' * 60}")
    print(f"FINAL RSS after gc.collect():         {rss_final:>8.1f} MB")
    print(f"Total growth from baseline:           {rss_final - rss_baseline:>8.1f} MB")
    print(f"Target: < 500 MB")
    print(f"Status: {'PASS' if rss_final < 500 else 'FAIL'}")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
