from jarvis_ai.system_logger import trace_class
import os
import subprocess
import asyncio
from .action import JarvisAction

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

try:
    import winreg
    WINREG_AVAILABLE = True
except ImportError:
    WINREG_AVAILABLE = False

@trace_class
class TerminateProcessAction(JarvisAction):
    def __init__(self, pid: int, process_name: str, cmdline: str = ""):
        super().__init__(priority=9)  # High priority - requires approval
        self.pid = pid
        self.process_name = process_name
        self.cmdline = cmdline
        self._executable_path = ""

    async def execute(self) -> str:
        if not PSUTIL_AVAILABLE:
            return "Failed: psutil not available."
        try:
            proc = psutil.Process(self.pid)
            self._executable_path = proc.exe()
            proc.terminate()
            await asyncio.sleep(1)
            if proc.is_running():
                proc.kill()
            return f"Terminated PID {self.pid} ({self.process_name})."
        except Exception as e:
            return f"Failed to terminate: {str(e)}"

    async def revert(self) -> str:
        if not self._executable_path:
            return "Cannot revert: executable path was not captured."
        try:
            # We attempt to restart it, but without exact original environment/user context it might fail or behave differently
            if self.cmdline:
                subprocess.Popen(self.cmdline, shell=True)
            else:
                subprocess.Popen([self._executable_path])
            return f"Restarted {self.process_name}."
        except Exception as e:
            return f"Failed to restart: {str(e)}"

    def describe(self) -> str:
        return f"Terminate malicious process: {self.process_name} (PID: {self.pid})"


@trace_class
class BlockIPAction(JarvisAction):
    def __init__(self, ip_address: str):
        super().__init__(priority=9)  # High priority - requires approval
        self.ip_address = ip_address
        self.rule_name = f"JervisBlock_{self.ip_address}"

    async def execute(self) -> str:
        try:
            result = await asyncio.to_thread(
                subprocess.run,
                ["netsh", "advfirewall", "firewall", "add", "rule", 
                 f"name={self.rule_name}", "dir=out", "action=block", f"remoteip={self.ip_address}"],
                check=True, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            )
            return f"Blocked IP {self.ip_address} in Windows Firewall."
        except Exception as e:
            return f"Failed to add firewall rule: {str(e)}"

    async def revert(self) -> str:
        try:
            result = await asyncio.to_thread(
                subprocess.run,
                ["netsh", "advfirewall", "firewall", "delete", "rule", f"name={self.rule_name}"],
                check=True, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            )
            return f"Unblocked IP {self.ip_address}."
        except Exception as e:
            return f"Failed to remove firewall rule: {str(e)}"

    def describe(self) -> str:
        return f"Block outbound network traffic to malicious IP: {self.ip_address}"


@trace_class
class RemoveRegistryKeyAction(JarvisAction):
    def __init__(self, key_path: str, value_name: str, value_data: str):
        super().__init__(priority=9)  # High priority - requires approval
        self.key_path = key_path
        self.value_name = value_name
        self.value_data = value_data

    async def execute(self) -> str:
        if not WINREG_AVAILABLE:
            return "Failed: winreg not available."
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.key_path, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, self.value_name)
            return f"Removed registry value {self.value_name} from {self.key_path}."
        except Exception as e:
            return f"Failed to remove registry key: {str(e)}"

    async def revert(self) -> str:
        if not WINREG_AVAILABLE:
            return "Failed: winreg not available."
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.key_path, 0, winreg.KEY_SET_VALUE) as key:
                # Assuming string type for simplicity of persistence keys
                winreg.SetValueEx(key, self.value_name, 0, winreg.REG_SZ, self.value_data)
            return f"Restored registry value {self.value_name}."
        except Exception as e:
            return f"Failed to restore registry key: {str(e)}"

    def describe(self) -> str:
        return f"Remove unauthorized startup registry entry: {self.value_name}"

@trace_class
class ModifyACLAction(JarvisAction):
    def __init__(self, target_dir: str, lock: bool = True):
        super().__init__(priority=9)  # High priority - requires approval
        self.target_dir = target_dir
        self.lock = lock

    async def execute(self) -> str:
        if os.name != 'nt':
            return "ACL Modification only supported on Windows."
        
        try:
            # Grant/Deny Everyone write access
            permission = "(DENY)(W,DC)" if self.lock else "(DENY)(W,DC)"  # To revert deny, we use /remove:d
            
            if self.lock:
                cmd = ["icacls", self.target_dir, "/deny", "Everyone:(W,DC)", "/T", "/C", "/Q"]
            else:
                cmd = ["icacls", self.target_dir, "/remove:d", "Everyone", "/T", "/C", "/Q"]
                
            result = await asyncio.to_thread(
                subprocess.run, cmd, capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW
            )
            action_str = "Locked down" if self.lock else "Unlocked"
            return f"{action_str} directory: {self.target_dir}"
        except Exception as e:
            return f"Failed to modify ACLs: {str(e)}"

    async def revert(self) -> str:
        if os.name != 'nt':
            return "ACL Modification only supported on Windows."
        
        try:
            if self.lock:
                # If we locked it, revert means unlocking
                cmd = ["icacls", self.target_dir, "/remove:d", "Everyone", "/T", "/C", "/Q"]
            else:
                # If we unlocked it, revert means locking
                cmd = ["icacls", self.target_dir, "/deny", "Everyone:(W,DC)", "/T", "/C", "/Q"]
                
            result = await asyncio.to_thread(
                subprocess.run, cmd, capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW
            )
            action_str = "Unlocked" if self.lock else "Locked down"
            return f"{action_str} directory: {self.target_dir}"
        except Exception as e:
            return f"Failed to revert ACLs: {str(e)}"

    def describe(self) -> str:
        action_str = "Lock down" if self.lock else "Unlock"
        return f"{action_str} directory (Anti-Ransomware): {self.target_dir}"
