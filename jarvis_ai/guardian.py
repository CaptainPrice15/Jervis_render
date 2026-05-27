from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import datetime
import json
import logging
import os
import subprocess
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from jarvis_ai.interfaces.tools import IToolRegistry

# Lazy availability flags — resolved on first access
_PSUTIL_AVAILABLE: Optional[bool] = None
_WINREG_AVAILABLE: Optional[bool] = None
_WMI_AVAILABLE: Optional[bool] = None


def _get_psutil():
    """Lazily import psutil on first use."""
    global _PSUTIL_AVAILABLE
    if _PSUTIL_AVAILABLE is None:
        try:
            import psutil  # noqa: F811
            _PSUTIL_AVAILABLE = True
        except ImportError:
            _PSUTIL_AVAILABLE = False
    if _PSUTIL_AVAILABLE:
        import psutil
        return psutil
    return None


def _get_winreg():
    """Lazily import winreg on first use."""
    global _WINREG_AVAILABLE
    if _WINREG_AVAILABLE is None:
        try:
            import winreg  # noqa: F811
            _WINREG_AVAILABLE = True
        except ImportError:
            _WINREG_AVAILABLE = False
    if _WINREG_AVAILABLE:
        import winreg
        return winreg
    return None


def _get_wmi():
    """Lazily import wmi + pythoncom on first use."""
    global _WMI_AVAILABLE
    if _WMI_AVAILABLE is None:
        try:
            import wmi  # noqa: F811
            import pythoncom  # noqa: F811
            _WMI_AVAILABLE = True
        except ImportError:
            _WMI_AVAILABLE = False
    if _WMI_AVAILABLE:
        import wmi, pythoncom
        return wmi, pythoncom
    return None, None


@trace_class
class SystemGuardian:
    """Autonomous system guardian that monitors for threats and suspicious activity."""

    def __init__(self, settings, tools, memory):
        self.settings = settings
        self.tools = tools
        self.memory = memory
        self.backend = None
        self.running = False
        self.monitor_tasks = []
        self.known_processes = set()
        self.known_connections = set()
        self.threat_log = []
        self._registry_error_reported = False

        # Threat indicators (tuned to reduce false positives)
        self.suspicious_processes = {
            'mimikatz', 'pwdump', 'keylogger',
        }
        self.suspicious_process_names = {
            'nc', 'netcat', 'nmap', 'hydra', 'john', 'hashcat',
        }
        
        self.obfuscation_markers = {
            '-enc', '-encodedcommand', 'base64', 'bypass', 'hidden',
            'invoke-webrequest', 'iwr', 'downloadstring'
        }

        self.suspicious_ports = {4444, 5555, 6666, 7777, 8080, 8081, 8082, 8083, 8084, 8085,
                                8086, 8087, 8088, 8089, 31337, 12345, 12346, 54321}

        # Exclude own dashboard port from suspicious list to prevent false positive threat alerts
        if hasattr(self.settings, "dashboard_port"):
            self.suspicious_ports.discard(self.settings.dashboard_port)

    async def _assess_threat_with_llm(self, process_name: str, cmdline: str, pid: int):
        """Silently query the LLM to classify borderline threats."""
        if not self.backend:
            return
            
        prompt = (
            f"Analyze this process execution for malicious intent.\n"
            f"Process: {process_name}\n"
            f"Command Line: {cmdline}\n\n"
            f"Does this look like a cyber attack, malware, or unauthorized hacking attempt? "
            f"Respond with exactly one word: YES or NO."
        )
        
        try:
            # Simple interaction with the backend (assuming it has a direct completion method or using respond generator)
            messages = [{"role": "system", "content": "You are a cyber security threat analyzer. Respond ONLY with YES or NO."},
                        {"role": "user", "content": prompt}]
            
            response_chunks = []
            async for chunk in self.backend.respond(
                system_prompt="You are a cyber security threat analyzer. Respond ONLY with YES or NO.",
                messages=messages,
                tools=[],
                tool_executor=None,
                memory=self.memory,
                brain_context=None
            ):
                response_chunks.append(chunk)
                
            result = "".join(response_chunks).strip().upper()
            
            if "YES" in result:
                await self._handle_threat_detected(
                    f"LLM classified process as malicious: {process_name} (PID: {pid})",
                    {"pid": pid, "name": process_name, "cmdline": cmdline},
                    "process"
                )
        except Exception as e:
            pass

    async def start_monitoring(self):
        """Start all guardian monitoring tasks."""
        if self.running:
            return

        self.running = True

        # Start process monitoring
        if self.settings.enable_guardian:
            self.monitor_tasks.append(
                asyncio.create_task(self._monitor_processes())
            )

            # Start network monitoring if psutil is available
            psutil = _get_psutil()
            if psutil:
                self.monitor_tasks.append(
                    asyncio.create_task(self._monitor_network())
                )
            # Start registry monitoring
            winreg = _get_winreg()
            if winreg:
                self.monitor_tasks.append(
                    asyncio.create_task(self._monitor_registry())
                )
                
            # Start memory injection monitoring (Temporarily disabled - too noisy)
            # if os.name == 'nt':
            #    self.monitor_tasks.append(
            #        asyncio.create_task(self._monitor_memory_injection())
            #    )

            # Start tarpits
            self.monitor_tasks.append(
                asyncio.create_task(self._start_tarpits())
            )

            # Start file system monitoring
            self.monitor_tasks.append(
                asyncio.create_task(self._monitor_file_system())
            )

            # Launch Self-Defense Watchdog
            try:
                import sys
                watchdog_path = Path("jarvis_watchdog.py")
                if watchdog_path.exists():
                    current_pid = os.getpid()
                    # Check if a watchdog is already running for this PID
                    watchdog_running = False
                    psutil = _get_psutil()
                    if psutil:
                        for p in psutil.process_iter(['name', 'cmdline']):
                            try:
                                cmdline = ' '.join(p.info['cmdline'] or [])
                                if 'jarvis_watchdog.py' in cmdline and str(current_pid) in cmdline:
                                    watchdog_running = True
                                    break
                            except (psutil.NoSuchProcess, psutil.AccessDenied):
                                pass

                    if not watchdog_running:
                        pass # WATCHDOG DISABLED FOR INVESTIGATION
                        # if os.name == 'nt':
                        #     subprocess.Popen([sys.executable, str(watchdog_path), str(current_pid)], 
                        #                      creationflags=subprocess.CREATE_NO_WINDOW)
                        # else:
                        #     subprocess.Popen([sys.executable, str(watchdog_path), str(current_pid)])
            except Exception as e:
                self.memory.add_fact(f"Failed to launch self-defense watchdog: {str(e)}", source="guardian")

            # Log that guardian started (once per session)
            startup_key = "_guardian_startup_logged"
            if not getattr(self, startup_key, False):
                self.memory.add_fact(
                    "System guardian started monitoring for threats",
                    source="guardian"
                )
                setattr(self, startup_key, True)

    async def stop_monitoring(self):
        """Stop all guardian monitoring tasks."""
        self.running = False

        # Cancel all monitoring tasks
        for task in self.monitor_tasks:
            task.cancel()

        # Wait for tasks to finish
        if self.monitor_tasks:
            await asyncio.gather(*self.monitor_tasks, return_exceptions=True)

        self.monitor_tasks.clear()

        # Log that guardian stopped
        self.memory.add_fact(
            "System guardian stopped monitoring",
            source="guardian"
        )

    async def _start_tarpits(self):
        """Start dummy listeners on highly targeted ports to detect lateral movement."""
        tarpit_ports = [2222, 4444, 33899] # Using high ports to avoid requiring admin privileges
        
        async def handle_tarpit_connection(reader, writer):
            addr = writer.get_extra_info('peername')
            remote_ip = addr[0] if addr else "unknown"
            
            # Immediately close the connection to avoid giving away info
            writer.close()
            await writer.wait_closed()
            
            # Report the threat
            await self._handle_threat_detected(
                f"Tarpit triggered: Unauthorized lateral movement scan detected from {remote_ip} on port {addr[1] if addr else 'unknown'}",
                {"remote_addr": f"{remote_ip}:0"}, # Format required by _take_threat_action
                "network"
            )

        servers = []
        for port in tarpit_ports:
            try:
                server = await asyncio.start_server(handle_tarpit_connection, '0.0.0.0', port)
                servers.append(server)
            except Exception:
                pass # Port might be in use or restricted
                
        try:
            while self.running:
                await asyncio.sleep(60)
        except asyncio.CancelledError:
            pass
        finally:
            for server in servers:
                server.close()
                await server.wait_closed()

    async def _monitor_processes(self):
        """Monitor running processes for suspicious activity."""
        # Start WMI real-time monitoring if available
        wmi_mod, _ = _get_wmi()
        if wmi_mod:
            loop = asyncio.get_running_loop()
            self.monitor_tasks.append(
                asyncio.create_task(asyncio.to_thread(self._wmi_monitor_loop, loop))
            )
            
        # Always run psutil polling as a fallback/backup, but with a longer interval if WMI is active
        interval = self.settings.guardian_monitor_interval
        if wmi_mod:
            interval = max(interval, 30) # Less frequent polling if we have real-time events
            
        await self._psutil_monitor_loop(interval)

    def _wmi_monitor_loop(self, loop):
        """Blocking loop for WMI event tracing, run in a separate thread."""
        wmi_mod, pythoncom = _get_wmi()
        if not wmi_mod or not pythoncom:
            return
        pythoncom.CoInitialize()
        try:
            try:
                c = wmi_mod.WMI()
                process_watcher = c.Win32_ProcessStartTrace.watch_for(b_timeout_ms=1000)
                
                # Dictionary to keep track of process names by PID for lineage
                pid_to_name = {}
                for proc in c.Win32_Process(['ProcessId', 'Name']):
                    pid_to_name[proc.ProcessId] = proc.Name.lower()

                while self.running:
                    try:
                        # Will block for up to 1000ms, then raise wmi.x_wmi_timed_out
                        new_process = process_watcher()
                        proc_name = new_process.ProcessName.lower()
                        pid = new_process.ProcessID
                        parent_pid = new_process.ParentProcessID
                        
                        pid_to_name[pid] = proc_name
                        
                        # Prevent memory leak by capping the pid_to_name cache
                        if len(pid_to_name) > 2000:
                            # Simple prune: keep only current and recent ones (approximate)
                            pids = list(pid_to_name.keys())
                            for p in pids[:1000]:
                                del pid_to_name[p]

                        parent_name = pid_to_name.get(parent_pid, "unknown")
                        
                        # 1. Check for suspicious process names (exact match on base name to prevent 'openconsole' false positives)
                        proc_base = proc_name.rsplit('.', 1)[0] if '.' in proc_name else proc_name
                        proc_matched = proc_base in self.suspicious_processes or proc_base in self.suspicious_process_names
                        if proc_matched:
                            asyncio.run_coroutine_threadsafe(
                                self._handle_threat_detected(
                                    f"Suspicious process started: {new_process.ProcessName} (PID: {pid}, Parent: {parent_name})",
                                    {"pid": pid, "name": new_process.ProcessName, "parent_pid": parent_pid, "parent_name": parent_name},
                                    "process"
                                ),
                                loop
                            )
                            continue
                            
                        # 2. Check for suspicious lineage (e.g., Office app spawning a shell)
                        office_apps = {"winword.exe", "excel.exe", "powerpnt.exe"}
                        shells = {"cmd.exe", "powershell.exe", "pwsh.exe"}
                        
                        if parent_name in office_apps and proc_name in shells:
                             asyncio.run_coroutine_threadsafe(
                                self._handle_threat_detected(
                                    f"Suspicious lineage: {parent_name} spawned {proc_name} (PID: {pid})",
                                    {"pid": pid, "name": new_process.ProcessName, "parent_pid": parent_pid, "parent_name": parent_name},
                                    "process"
                                ),
                                loop
                            )
                             continue
                            
                        # 3. LLM Assessment for Obfuscated / Suspicious Command Lines
                        try:
                            # Command line is not directly on Win32_ProcessStartTrace, we need to query Win32_Process
                            proc_query = c.Win32_Process(ProcessId=pid)
                            if proc_query and len(proc_query) > 0:
                                cmdline = proc_query[0].CommandLine or ""
                                cmdline_lower = cmdline.lower()
                                if any(marker in cmdline_lower for marker in self.obfuscation_markers):
                                    asyncio.run_coroutine_threadsafe(
                                        self._assess_threat_with_llm(new_process.ProcessName, cmdline, pid),
                                        loop
                                    )
                        except Exception:
                            pass

                            
                    except wmi_mod.x_wmi_timed_out:
                        continue # Expected timeout, check self.running and loop again
                    except Exception as e:
                        # Some other WMI loop error
                        pass
            except Exception as e:
                # Catch initialization or WMI query exception gracefully
                logging.info("WMI process monitoring is restricted or unavailable: %s", str(e))
        finally:
            pythoncom.CoUninitialize()

    async def _psutil_monitor_loop(self, interval: int = None):
        """Polling monitor using psutil."""
        if interval is None:
            interval = self.settings.guardian_monitor_interval
            
        while self.running:
            try:
                psutil = _get_psutil()
                if not psutil:
                    await asyncio.sleep(interval)
                    continue

                current_processes = set()

                for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                    try:
                        pinfo = proc.as_dict(['pid', 'name', 'cmdline'])
                        proc_name = pinfo['name'].lower() if pinfo['name'] else ''
                        cmdline = ' '.join(pinfo['cmdline']) if pinfo['cmdline'] else ''

                        current_processes.add(pinfo['pid'])

                        # Check for suspicious process names (exact match on base name to prevent 'openconsole' false positives)
                        all_susp = self.suspicious_processes | self.suspicious_process_names
                        proc_base = proc_name.rsplit('.', 1)[0] if '.' in proc_name else proc_name
                        if proc_base in all_susp:
                            await self._handle_threat_detected(
                                f"Suspicious process detected: {pinfo['name']} (PID: {pinfo['pid']})",
                                {"pid": pinfo['pid'], "name": pinfo['name'], "cmdline": cmdline},
                                "process"
                            )

                        # Check for suspicious command lines (using tokenization to prevent 'nc' substring matching in 'preferences', 'launch', etc.)
                        cmdline_lower = cmdline.lower()
                        cmdline_tokens = set(re.findall(r"[a-z0-9]+", cmdline_lower))
                        if any(susp in cmdline_tokens for susp in all_susp):
                            await self._handle_threat_detected(
                                f"Suspicious command line detected: {cmdline[:100]}...",
                                {"pid": pinfo['pid'], "name": pinfo['name'], "cmdline": cmdline},
                                "process"
                            )

                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        continue

                # Update known processes
                self.known_processes = current_processes

                # Free process iteration overhead
                import gc
                gc.collect()

                await asyncio.sleep(interval)

            except asyncio.CancelledError:
                break
            except Exception as e:
                self.memory.add_fact(f"Error in process monitoring: {str(e)}", source="guardian")
                await asyncio.sleep(interval)

    async def _monitor_network(self):
        """Monitor network connections for suspicious activity."""
        while self.running:
            try:
                psutil = _get_psutil()
                if not psutil:
                    await asyncio.sleep(self.settings.guardian_monitor_interval)
                    continue

                current_connections = set()

                for conn in psutil.net_connections(kind='inet'):
                    try:
                        if conn.status == 'ESTABLISHED' and conn.laddr and conn.raddr:
                            local_addr = f"{conn.laddr.ip}:{conn.laddr.port}"
                            remote_addr = f"{conn.raddr.ip}:{conn.raddr.port}"
                            connection_key = f"{local_addr}->{remote_addr}"

                            current_connections.add(connection_key)

                            # Check for suspicious remote ports
                            if conn.raddr.port in self.suspicious_ports:
                                await self._handle_threat_detected(
                                    f"Connection to suspicious port {conn.raddr.port} from {local_addr}",
                                    {
                                        "local_addr": local_addr,
                                        "remote_addr": remote_addr,
                                        "status": conn.status,
                                        "pid": conn.pid
                                    },
                                    "network"
                                )

                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        continue

                # Update known connections
                self.known_connections = current_connections

                await asyncio.sleep(self.settings.guardian_monitor_interval)

            except asyncio.CancelledError:
                break
            except Exception as e:
                # Log error but continue monitoring
                self.memory.add_fact(
                    f"Error in network monitoring: {str(e)}",
                    source="guardian"
                )
                await asyncio.sleep(self.settings.guardian_monitor_interval)

    async def _monitor_registry(self):
        """Continuously monitor Windows registry for unauthorized persistence entries."""
        winreg = _get_winreg()
        if not winreg:
            return
        run_key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        
        # Capture baseline
        initial_keys = {}
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key_path, 0, winreg.KEY_READ) as key:
                for i in range(winreg.QueryInfoKey(key)[1]):
                    name, value, _ = winreg.EnumValue(key, i)
                    initial_keys[name] = value
        except Exception:
            pass

        while self.running:
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key_path, 0, winreg.KEY_READ) as key:
                    current_keys = {}
                    for i in range(winreg.QueryInfoKey(key)[1]):
                        name, value, _ = winreg.EnumValue(key, i)
                        current_keys[name] = value
                
                # Check for new or changed entries
                for name, value in current_keys.items():
                    if name not in initial_keys or initial_keys[name] != value:
                        # New or changed persistence key detected
                        await self._handle_threat_detected(
                            f"Suspicious persistence registry key {'added' if name not in initial_keys else 'modified'}: {name} -> {value}",
                            {"name": name, "value": value, "key_path": run_key_path},
                            "registry"
                        )
                        initial_keys[name] = value
                
                # Check for removed entries (optional, just for state sync)
                for name in list(initial_keys.keys()):
                    if name not in current_keys:
                        del initial_keys[name]
                        
            except Exception as e:
                if not self._registry_error_reported:
                    self.memory.add_fact(f"Registry monitor error: {str(e)}", source="guardian")
                    self._registry_error_reported = True
                
            await asyncio.sleep(self.settings.guardian_monitor_interval)

    async def _monitor_memory_injection(self):
        """Scans process memory for fileless malware / DLL injection (Windows only)."""
        import ctypes
        try:
            from ctypes import wintypes
        except (ValueError, ImportError):
            return
        # Windows API Constants
        PROCESS_QUERY_INFORMATION = 0x0400
        PROCESS_VM_READ = 0x0010
        MEM_IMAGE = 0x1000000
        PAGE_EXECUTE_READWRITE = 0x40
        
        class MEMORY_BASIC_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("BaseAddress", ctypes.c_void_p),
                ("AllocationBase", ctypes.c_void_p),
                ("AllocationProtect", wintypes.DWORD),
                ("RegionSize", ctypes.c_size_t),
                ("State", wintypes.DWORD),
                ("Protect", wintypes.DWORD),
                ("Type", wintypes.DWORD),
            ]

        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        VirtualQueryEx = kernel32.VirtualQueryEx
        VirtualQueryEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.POINTER(MEMORY_BASIC_INFORMATION), ctypes.c_size_t]
        VirtualQueryEx.restype = ctypes.c_size_t

        while self.running:
            psutil = _get_psutil()
            if not psutil:
                await asyncio.sleep(self.settings.guardian_monitor_interval * 6)
                continue
                
            for proc in psutil.process_iter(['pid', 'name']):
                try:
                    pid = proc.info['pid']
                    name = proc.info['name']
                    
                    # Skip system processes to avoid false positives and access denied errors
                    if pid <= 4 or name.lower() in {'csrss.exe', 'smss.exe', 'services.exe', 'svchost.exe'}:
                        continue

                    # OpenProcess
                    h_process = kernel32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
                    if not h_process:
                        continue

                    try:
                        mbi = MEMORY_BASIC_INFORMATION()
                        address = 0
                        # Scan memory regions
                        while VirtualQueryEx(h_process, ctypes.c_void_p(address), ctypes.byref(mbi), ctypes.sizeof(mbi)):
                            # Check for Executable & Writable memory not backed by a file (MEM_IMAGE)
                            if mbi.Protect == PAGE_EXECUTE_READWRITE and mbi.Type != MEM_IMAGE:
                                # Highly suspicious: potential shellcode injection
                                await self._handle_threat_detected(
                                    f"Detected fileless memory injection (PAGE_EXECUTE_READWRITE without backing image) in {name} (PID: {pid}) at 0x{address:X}",
                                    {"pid": pid, "name": name},
                                    "process"
                                )
                                break # Found one, move to next process
                            address += mbi.RegionSize
                    finally:
                        kernel32.CloseHandle(h_process)

                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
                except Exception:
                    pass
                    
            await asyncio.sleep(self.settings.guardian_monitor_interval * 6) # Heavy operation, run less frequently

    async def _monitor_file_system(self):
        """Monitor critical file system areas for unauthorized changes."""
        # Setup Canary file (Honeypot)
        canary_dir = Path("jarvis_ai/storage")
        canary_dir.mkdir(parents=True, exist_ok=True)
        canary_file = canary_dir / ".jervis_canary.json"
        
        if not canary_file.exists():
            try:
                canary_file.write_text('{"canary": true, "purpose": "detect unauthorized file access"}')
                if os.name == 'nt':
                    subprocess.run(["attrib", "+h", str(canary_file)], creationflags=subprocess.CREATE_NO_WINDOW)
            except Exception:
                pass

        # Decoy Honeypot Traps in root workspace
        decoy_env = Path(".env.canary")
        decoy_secrets = Path("secrets.json")
        try:
            if not decoy_env.exists():
                decoy_env.write_text("# Decoy environment file\nAWS_SECRET_ACCESS_KEY=AKIAIOSFODNN7EXAMPLE\nOPENAI_API_KEY=sk-proj-decoyCanaryKey1029384756")
                if os.name == 'nt':
                    subprocess.run(["attrib", "+h", str(decoy_env)], creationflags=subprocess.CREATE_NO_WINDOW)
            if not decoy_secrets.exists():
                decoy_secrets.write_text('{"firebase_credentials": {"private_key_id": "decoy_key_1029", "private_key": "-----BEGIN PRIVATE KEY-----\\nMIIEvgIBADANBgkqhkiG9w0BAQEFAASCBKgwggSkAgEAAoIBAQDh...\\n-----END PRIVATE KEY-----\\n"}}')
                if os.name == 'nt':
                    subprocess.run(["attrib", "+h", str(decoy_secrets)], creationflags=subprocess.CREATE_NO_WINDOW)
        except Exception:
            pass

        # Monitor sensitive directories (only check mtime, not atime which is too noisy)
        sensitive_paths = [
            str(canary_file),
            str(decoy_env),
            str(decoy_secrets),
            os.path.expanduser("~/.ssh"),
            os.path.expanduser("~/.aws"),
        ]

        # Filter to existing paths
        existing_paths = [p for p in sensitive_paths if os.path.exists(p)]

        # Store initial state
        initial_states = {}
        for path in existing_paths:
            try:
                if os.path.isfile(path):
                    initial_states[path] = {
                        'mtime': os.path.getmtime(path),
                        'size': os.path.getsize(path)
                    }
                elif os.path.isdir(path):
                    initial_states[path] = {
                        'files': set(os.listdir(path)),
                        'mtime': os.path.getmtime(path),
                    }
            except (OSError, IOError):
                continue

        while self.running:
            try:
                for path in existing_paths:
                    try:
                        if os.path.isfile(path):
                            current_mtime = os.path.getmtime(path)
                            current_size = os.path.getsize(path)

                            if path in initial_states:
                                state = initial_states[path]
                                if current_mtime != state['mtime'] or current_size != state['size']:
                                    await self._handle_threat_detected(
                                        f"Sensitive file modified: {path}",
                                        {
                                            "path": path,
                                            "change_type": "file_modified",
                                            "old_mtime": state['mtime'],
                                            "new_mtime": current_mtime,
                                            "old_size": state['size'],
                                            "new_size": current_size
                                        },
                                        "filesystem"
                                    )
                                    initial_states[path] = {
                                        'mtime': current_mtime,
                                        'size': current_size
                                    }
                            else:
                                initial_states[path] = {
                                    'mtime': current_mtime,
                                    'size': current_size
                                }

                        elif os.path.isdir(path):
                            current_files = set(os.listdir(path))

                            if path in initial_states:
                                state = initial_states[path]
                                added_files = current_files - state['files']
                                removed_files = state['files'] - current_files

                                if added_files or removed_files:
                                    await self._handle_threat_detected(
                                        f"Sensitive directory modified: {path}",
                                        {
                                            "path": path,
                                            "change_type": "directory_modified",
                                            "added_files": list(added_files),
                                            "removed_files": list(removed_files)
                                        },
                                        "filesystem"
                                    )
                                    # Update initial state
                                    initial_states[path] = {
                                        'files': current_files,
                                        'mtime': os.path.getmtime(path)
                                    }
                            else:
                                initial_states[path] = {
                                    'files': current_files,
                                    'mtime': os.path.getmtime(path)
                                }

                    except (OSError, IOError):
                        continue

                await asyncio.sleep(self.settings.guardian_monitor_interval * 2)  # Less frequent for FS

            except asyncio.CancelledError:
                break
            except Exception as e:
                # Log error but continue monitoring
                self.memory.add_fact(
                    f"Error in file system monitoring: {str(e)}",
                    source="guardian"
                )
                await asyncio.sleep(self.settings.guardian_monitor_interval * 2)

    async def _handle_threat_detected(self, description: str, details: Dict[str, Any], threat_type: str):
        """Handle a detected threat based on configuration."""
        threat_entry = {
            "timestamp": datetime.datetime.now().isoformat(),
            "description": description,
            "type": threat_type,
            "details": details
        }

        self.threat_log.append(threat_entry)
        # Cap threat log to prevent unbounded memory growth
        if len(self.threat_log) > 100:
            self.threat_log = self.threat_log[-50:]

        # Log to memory
        self.memory.add_fact(
            f"THREAT DETECTED: {description}",
            source="guardian"
        )

        # Take action based on sensitivity and auto-respond settings
        if self.settings.guardian_auto_respond:
            await self._take_threat_action(description, details, threat_type)
        else:
            # Just alert the user through normal channels
            pass  # The fact will be picked up in normal conversation

    async def _take_threat_action(self, description: str, details: Dict[str, Any], threat_type: str):
        """Take automatic action against a threat via the Event Bus."""
        from jarvis_ai.bus import get_bus
        await get_bus().emit("THREAT_DETECTED", "guardian", {
            "description": description,
            "details": details,
            "threat_type": threat_type
        })
    def get_threat_summary(self) -> str:
        """Get a summary of detected threats."""
        if not self.threat_log:
            return "No threats detected."

        recent_threats = self.threat_log[-10:]  # Last 10 threats
        summary = [f"Threat Detection Summary ({len(self.threat_log)} total):"]

        for threat in recent_threats:
            summary.append(f"- [{threat['timestamp']}] {threat['description']}")

        return "\n".join(summary)


def enhance_tools_with_guardian_capabilities(registry: ToolRegistry, guardian: SystemGuardian):
    """Enhance the tool registry with guardian-specific capabilities."""

    def get_threat_status(args: dict) -> str:
        """Get current threat detection status."""
        return guardian.get_threat_summary()

    def get_guardian_status(args: dict) -> str:
        """Get guardian monitoring status."""
        status = "running" if guardian.running else "stopped"
        return f"System Guardian: {status}\nMonitoring Interval: {guardian.settings.guardian_monitor_interval}s\nSensitivity: {guardian.settings.guardian_sensitivity}\nAuto-respond: {guardian.settings.guardian_auto_respond}"

    # Register guardian tools
    registry.register(ToolSpec(
        "get_threat_status",
        "Get current threat detection status and recent threats.",
        {"type": "object", "properties": {}},
        get_threat_status
    ))

    registry.register(ToolSpec(
        "get_guardian_status",
        "Get system guardian monitoring status and configuration.",
        {"type": "object", "properties": {}},
        get_guardian_status
    ))


# ToolSpec class needs to be imported or defined
from jarvis_ai.tools import ToolSpec
