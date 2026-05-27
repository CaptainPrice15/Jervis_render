import asyncio
import os
import shutil
import socket
from pathlib import Path
from jarvis_ai.config import load_settings
from jarvis_ai.guardian import SystemGuardian
from jarvis_ai.memory import MemoryStore
from jarvis_ai.tools import ToolRegistry
from jarvis_ai.orchestrator.manager import ActionOrchestrator

async def test_guardian():
    settings = load_settings()
    settings.guardian_monitor_interval = 2
    settings.guardian_auto_respond = True
    
    memory = MemoryStore(settings.memory_path)
    memory.load()
    
    orchestrator = ActionOrchestrator(memory)
    
    guardian = SystemGuardian(settings, ToolRegistry(), memory)
    guardian.orchestrator = orchestrator
    
    print("Starting Guardian...")
    asyncio.create_task(guardian.start_monitoring())
    
    # Wait for initialization
    await asyncio.sleep(2)
    
    # Test Process Detection
    print("\n[1/4] Testing Process Detection...")
    calc_path = "C:\\Windows\\System32\\calc.exe"
    test_nc = os.path.join(os.getcwd(), "nc.exe")
    shutil.copy(calc_path, test_nc)
    import subprocess
    proc = subprocess.Popen([test_nc], creationflags=subprocess.CREATE_NEW_CONSOLE)
    print("Wait for Jervis to detect and kill 'nc.exe'...")
    
    # Test Registry Persistence
    print("\n[2/4] Testing Registry Persistence...")
    import winreg
    run_key = r"Software\Microsoft\Windows\CurrentVersion\Run"
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, "JervisSafeTest2", 0, winreg.REG_SZ, "notepad.exe")
    
    # Wait for Guardian to poll
    await asyncio.sleep(5)
    
    # Verify Process
    print(f"Is nc.exe killed? Not proc.poll() is None -> {proc.poll() is not None}")
    
    # Verify Registry
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, "JervisSafeTest2")
        print(f"Registry Key JervisSafeTest2 still exists: {value}")
    except FileNotFoundError:
        print("Registry Key successfully removed!")
        
    # Stop
    await guardian.stop_monitoring()

if __name__ == "__main__":
    asyncio.run(test_guardian())