from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import datetime
import json
import logging
import os
import re
import subprocess
import traceback
import urllib.parse
import webbrowser
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

# Selenium for Chrome control
try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.common.exceptions import WebDriverException
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False

# Pre-compiled Regex Patterns for Performance (Phase 3)
CHROME_PATTERNS = [
    re.compile(r"(?:open|start|launch)\s+(?:in\s+)?(?:chrome|incognito|private window)(?:\s+with|\s+to|\s+for)?\s+(.+)", re.IGNORECASE),
    re.compile(r"(?:open|start|launch)\s+(.+?)\s+in\s+(?:chrome|incognito|private window|new window|app mode)", re.IGNORECASE),
]
WEATHER_PATTERN = re.compile(
    r"\b(?:weather|temperature|forecast)\b"
    r"(?:\s+(?:like|right now|now|today|currently))?"
    r"\s+(?:in|at|for|of)\s+(.+)",
    re.IGNORECASE
)
WEATHER_CLEANUP_PATTERN = re.compile(r"\s+(?:right\s+now|now|today|currently|please)$", re.IGNORECASE)


import importlib.util
import sys

from .interfaces.tools import IToolSpec, IToolRegistry
from jarvis_ai.self_learning import _search_duckduckgo, _http_get, _html_to_text
from jarvis_ai.code_interpreter import execute_code, execute_code_with_data

@dataclass(slots=True)
@trace_class
class ToolSpec(IToolSpec):
    name: str
    description: str
    input_schema: dict[str, Any]
    handler: Callable[[dict[str, Any]], str]


@trace_class
class ToolRegistry(IToolRegistry):
    def __init__(self) -> None:
        self.tools: dict[str, IToolSpec] = {}

    def register(self, spec: IToolSpec) -> None:
        self.tools[spec.name] = spec

    def load_plugins(self, plugins_dir: Path) -> int:
        """Dynamically load tools from the plugins directory."""
        if not plugins_dir.exists():
            return 0

        count = 0
        for file in plugins_dir.glob("*.py"):
            if file.name == "__init__.py":
                continue

            try:
                module_name = f"jarvis_ai.plugins.{file.stem}"
                spec = importlib.util.spec_from_file_location(module_name, file)
                if spec is None or spec.loader is None:
                    continue
                module = importlib.util.module_from_spec(spec)
                sys.modules[module_name] = module
                spec.loader.exec_module(module)

                # Look for a register function or a ToolSpec instance
                if hasattr(module, "register"):
                    module.register(self)
                    count += 1
                elif hasattr(module, "TOOL_SPEC"):
                    self.register(module.TOOL_SPEC)
                    count += 1
            except Exception as e:
                logging.exception("Error loading plugin %s", file.name)

        return count

    def list_for_model(self) -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": spec.name,
                    "description": spec.description,
                    "parameters": spec.input_schema,
                },
            }
            for spec in self.tools.values()
        ]

    async def execute(self, name: str, arguments_json: str) -> str:
        """Phase 2 Robustness: Execute tool with error handling."""
        if name not in self.tools:
            return f"Error: Tool '{name}' not found."

        # Pillar 3: Swarm Communication & Shared Blackboard
        cacheable_tools = {"web_search", "fetch_url", "query_workspace"}
        blackboard = None
        cache_key = ""
        if name in cacheable_tools:
            try:
                from jarvis_ai.autonomy.blackboard import get_blackboard
                blackboard = get_blackboard()
                cache_key = f"{name}:{arguments_json}"
                cached_res = blackboard.get(cache_key)
                if cached_res is not None:
                    return cached_res
            except Exception as ce:
                logging.warning("Failed to check swarm blackboard: %s", ce)

        try:
            args = json.loads(arguments_json)
            logging.debug("Executing tool '%s' with args: %s", name, args)
            
            handler = self.tools[name].handler
            import inspect
            if inspect.iscoroutinefunction(handler):
                res = await handler(args)
            else:
                import asyncio
                res = await asyncio.to_thread(handler, args)
            
            # Store result in Swarm Blackboard
            if blackboard is not None and cache_key:
                try:
                    blackboard.set(cache_key, res)
                except Exception:
                    pass
            return res
        except json.JSONDecodeError:
            return f"Error: Invalid JSON arguments for tool '{name}'."
        except Exception as e:
            logging.exception("Tool '%s' raised an exception", name)
            return f"Error executing tool '{name}': {str(e)}. Please inform the user or try another way."


def get_nth_sunday(year: int, month: int, n: int) -> datetime.datetime:
    # n=1 is first Sunday, n=2 is second Sunday, etc.
    # If n is negative, it's from the end of the month
    if n > 0:
        first_day = datetime.datetime(year, month, 1, tzinfo=datetime.timezone.utc)
        first_sunday = 1 + (6 - first_day.weekday()) % 7
        target_day = first_sunday + (n - 1) * 7
        return datetime.datetime(year, month, target_day, tzinfo=datetime.timezone.utc)
    else:
        # Last Sunday of the month
        if month == 12:
            last_day = datetime.datetime(year + 1, 1, 1, tzinfo=datetime.timezone.utc) - datetime.timedelta(days=1)
        else:
            last_day = datetime.datetime(year, month + 1, 1, tzinfo=datetime.timezone.utc) - datetime.timedelta(days=1)
        last_sunday = last_day.day - (last_day.weekday() - 6) % 7
        return datetime.datetime(year, month, last_sunday, tzinfo=datetime.timezone.utc)

def is_us_dst(dt: datetime.datetime) -> bool:
    # US DST: Second Sunday in March 2:00 AM local to First Sunday in November 2:00 AM local
    start = get_nth_sunday(dt.year, 3, 2).replace(hour=7)
    end = get_nth_sunday(dt.year, 11, 1).replace(hour=6)
    return start <= dt < end

def is_eu_dst(dt: datetime.datetime) -> bool:
    # Europe DST: Last Sunday in March 1:00 AM UTC to Last Sunday in October 1:00 AM UTC
    start = get_nth_sunday(dt.year, 3, -1).replace(hour=1)
    end = get_nth_sunday(dt.year, 10, -1).replace(hour=1)
    return start <= dt < end

def is_au_dst(dt: datetime.datetime) -> bool:
    # Australia AEDT (Sydney) DST: First Sunday in October to First Sunday in April
    year = dt.year
    start_this_year = get_nth_sunday(year, 10, 1).replace(hour=16) - datetime.timedelta(days=1)
    end_this_year = get_nth_sunday(year, 4, 1).replace(hour=16) - datetime.timedelta(days=1)
    
    if dt.month > 4 and dt.month < 10:
        return False
    elif dt.month == 10:
        return dt >= start_this_year
    elif dt.month == 4:
        return dt < end_this_year
    else:
        return True

TIMEZONES = {
    # US Eastern
    "nyc": {"offset": -5, "dst_fn": is_us_dst, "name": "New York City", "dst_offset": -4},
    "new york": {"offset": -5, "dst_fn": is_us_dst, "name": "New York City", "dst_offset": -4},
    "new york city": {"offset": -5, "dst_fn": is_us_dst, "name": "New York City", "dst_offset": -4},
    "ny": {"offset": -5, "dst_fn": is_us_dst, "name": "New York", "dst_offset": -4},
    "est": {"offset": -5, "dst_fn": is_us_dst, "name": "Eastern Time", "dst_offset": -4},
    "edt": {"offset": -5, "dst_fn": is_us_dst, "name": "Eastern Time", "dst_offset": -4},
    "eastern": {"offset": -5, "dst_fn": is_us_dst, "name": "Eastern Time", "dst_offset": -4},
    
    # US Pacific
    "la": {"offset": -8, "dst_fn": is_us_dst, "name": "Los Angeles", "dst_offset": -7},
    "los angeles": {"offset": -8, "dst_fn": is_us_dst, "name": "Los Angeles", "dst_offset": -7},
    "california": {"offset": -8, "dst_fn": is_us_dst, "name": "California", "dst_offset": -7},
    "san francisco": {"offset": -8, "dst_fn": is_us_dst, "name": "San Francisco", "dst_offset": -7},
    "seattle": {"offset": -8, "dst_fn": is_us_dst, "name": "Seattle", "dst_offset": -7},
    "pst": {"offset": -8, "dst_fn": is_us_dst, "name": "Pacific Time", "dst_offset": -7},
    "pdt": {"offset": -8, "dst_fn": is_us_dst, "name": "Pacific Time", "dst_offset": -7},
    "pacific": {"offset": -8, "dst_fn": is_us_dst, "name": "Pacific Time", "dst_offset": -7},

    # US Central
    "chicago": {"offset": -6, "dst_fn": is_us_dst, "name": "Chicago", "dst_offset": -5},
    "cst": {"offset": -6, "dst_fn": is_us_dst, "name": "Central Time", "dst_offset": -5},
    "cdt": {"offset": -6, "dst_fn": is_us_dst, "name": "Central Time", "dst_offset": -5},
    "central": {"offset": -6, "dst_fn": is_us_dst, "name": "Central Time", "dst_offset": -5},

    # US Mountain
    "denver": {"offset": -7, "dst_fn": is_us_dst, "name": "Denver", "dst_offset": -6},
    "mst": {"offset": -7, "dst_fn": is_us_dst, "name": "Mountain Time", "dst_offset": -6},
    "mdt": {"offset": -7, "dst_fn": is_us_dst, "name": "Mountain Time", "dst_offset": -6},
    "mountain": {"offset": -7, "dst_fn": is_us_dst, "name": "Mountain Time", "dst_offset": -6},

    # UK
    "london": {"offset": 0, "dst_fn": is_eu_dst, "name": "London", "dst_offset": 1},
    "uk": {"offset": 0, "dst_fn": is_eu_dst, "name": "United Kingdom", "dst_offset": 1},
    "gmt": {"offset": 0, "dst_fn": is_eu_dst, "name": "Greenwich Mean Time", "dst_offset": 1},
    "bst": {"offset": 0, "dst_fn": is_eu_dst, "name": "British Summer Time", "dst_offset": 1},

    # Europe
    "paris": {"offset": 1, "dst_fn": is_eu_dst, "name": "Paris", "dst_offset": 2},
    "france": {"offset": 1, "dst_fn": is_eu_dst, "name": "France", "dst_offset": 2},
    "berlin": {"offset": 1, "dst_fn": is_eu_dst, "name": "Berlin", "dst_offset": 2},
    "germany": {"offset": 1, "dst_fn": is_eu_dst, "name": "Germany", "dst_offset": 2},
    "rome": {"offset": 1, "dst_fn": is_eu_dst, "name": "Rome", "dst_offset": 2},
    "italy": {"offset": 1, "dst_fn": is_eu_dst, "name": "Italy", "dst_offset": 2},
    "madrid": {"offset": 1, "dst_fn": is_eu_dst, "name": "Madrid", "dst_offset": 2},
    "spain": {"offset": 1, "dst_fn": is_eu_dst, "name": "Spain", "dst_offset": 2},
    "cet": {"offset": 1, "dst_fn": is_eu_dst, "name": "Central European Time", "dst_offset": 2},
    "cest": {"offset": 1, "dst_fn": is_eu_dst, "name": "Central European Time", "dst_offset": 2},

    # Australia
    "sydney": {"offset": 10, "dst_fn": is_au_dst, "name": "Sydney", "dst_offset": 11},
    "melbourne": {"offset": 10, "dst_fn": is_au_dst, "name": "Melbourne", "dst_offset": 11},
    "canberra": {"offset": 10, "dst_fn": is_au_dst, "name": "Canberra", "dst_offset": 11},
    "australia": {"offset": 10, "dst_fn": is_au_dst, "name": "Australia (Eastern)", "dst_offset": 11},
    "aest": {"offset": 10, "dst_fn": is_au_dst, "name": "Australian Eastern Time", "dst_offset": 11},
    "aedt": {"offset": 10, "dst_fn": is_au_dst, "name": "Australian Eastern Time", "dst_offset": 11},

    # India
    "mumbai": {"offset": 5.5, "dst_fn": None, "name": "Mumbai", "dst_offset": 5.5},
    "delhi": {"offset": 5.5, "dst_fn": None, "name": "Delhi", "dst_offset": 5.5},
    "bangalore": {"offset": 5.5, "dst_fn": None, "name": "Bangalore", "dst_offset": 5.5},
    "kolkata": {"offset": 5.5, "dst_fn": None, "name": "Kolkata", "dst_offset": 5.5},
    "chennai": {"offset": 5.5, "dst_fn": None, "name": "Chennai", "dst_offset": 5.5},
    "india": {"offset": 5.5, "dst_fn": None, "name": "India", "dst_offset": 5.5},
    "ist": {"offset": 5.5, "dst_fn": None, "name": "Indian Standard Time", "dst_offset": 5.5},

    # Singapore
    "singapore": {"offset": 8, "dst_fn": None, "name": "Singapore", "dst_offset": 8},
    "sgt": {"offset": 8, "dst_fn": None, "name": "Singapore Time", "dst_offset": 8},

    # Japan
    "tokyo": {"offset": 9, "dst_fn": None, "name": "Tokyo", "dst_offset": 9},
    "japan": {"offset": 9, "dst_fn": None, "name": "Japan", "dst_offset": 9},
    "jst": {"offset": 9, "dst_fn": None, "name": "Japan Standard Time", "dst_offset": 9},

    # Dubai
    "dubai": {"offset": 4, "dst_fn": None, "name": "Dubai", "dst_offset": 4},
    "uae": {"offset": 4, "dst_fn": None, "name": "United Arab Emirates", "dst_offset": 4},
    "gst": {"offset": 4, "dst_fn": None, "name": "Gulf Standard Time", "dst_offset": 4},

    # Hong Kong
    "hong kong": {"offset": 8, "dst_fn": None, "name": "Hong Kong", "dst_offset": 8},
    "hk": {"offset": 8, "dst_fn": None, "name": "Hong Kong", "dst_offset": 8},
    "hkt": {"offset": 8, "dst_fn": None, "name": "Hong Kong Time", "dst_offset": 8},

    # Moscow
    "moscow": {"offset": 3, "dst_fn": None, "name": "Moscow", "dst_offset": 3},
    "russia": {"offset": 3, "dst_fn": None, "name": "Russia (Moscow)", "dst_offset": 3},
    "msk": {"offset": 3, "dst_fn": None, "name": "Moscow Time", "dst_offset": 3},
}

def build_default_tools(
    notes_path: Path,
    allow_shell: bool = False,
    memory: Optional[Any] = None,
    allow_internet_learning: bool = True,
    shell_mode: str = "safe",
    allow_destructive_commands: bool = False,
    workspace_root: Optional[Path] = None,
    internet_source_limit: int = 5,
) -> ToolRegistry:
    registry = ToolRegistry()

    def current_time(args: dict) -> str:
        location = str(args.get("location", "")).strip().lower()
        if location:
            matched_tz = None
            for key, tz_info in TIMEZONES.items():
                if key == location or (len(location) > 2 and key in location) or (len(key) > 2 and location in key):
                    matched_tz = tz_info
                    break
            
            if matched_tz:
                utc_now = datetime.datetime.now(datetime.timezone.utc)
                offset = matched_tz["offset"]
                if matched_tz["dst_fn"] and matched_tz["dst_fn"](utc_now):
                    offset = matched_tz["dst_offset"]
                
                target_time = utc_now + datetime.timedelta(hours=offset)
                return f"The current time in {matched_tz['name']} is {target_time.strftime('%I:%M %p')} on {target_time.strftime('%A, %B %d, %Y')}."
        
        now = datetime.datetime.now()
        return f"The current time is {now.strftime('%I:%M %p')} on {now.strftime('%A, %B %d, %Y')}."

    def get_weather(args: dict) -> str:
        location = str(args.get("location", "")).strip()
        if not location:
            return "Please provide a location for the weather."
        
        try:
            import urllib.request
            import json
            # Using wttr.in for a free, no-API-key required live weather feed
            url = f"https://wttr.in/{urllib.parse.quote(location)}?format=j1"
            with urllib.request.urlopen(url, timeout=5) as response:
                data = json.loads(response.read().decode())
                current = data['current_condition'][0]
                temp = current['temp_C']
                desc = current['weatherDesc'][0]['value']
                return f"The weather in {location} is currently {temp}°C with {desc}."
        except Exception as e:
            return f"Error fetching live weather for {location}: {str(e)}. Please try again later."

    def save_note(args: dict) -> str:
        title = str(args.get("title", "Quick Note")).strip()
        content = str(args.get("content", "")).strip()
        if not content:
            return "No content provided for the note."
        
        notes_path.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_title = "".join(c for c in title if c.isalnum() or c in " _-")[:50]
        file_path = notes_path / f"{timestamp}_{safe_title}.txt"
        file_path.write_text(content, encoding="utf-8")
        return f"Note saved to {file_path.name}."

    def read_notes(args: dict) -> str:
        if not notes_path.exists():
            return "No notes found."
        files = list(notes_path.glob("*.txt"))
        if not files:
            return "No notes found."
        
        files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
        summary = []
        for f in files[:5]:
            summary.append(f"--- {f.name} ---\n{f.read_text(encoding='utf-8')[:200]}...")
        return "\n\n".join(summary)

    def browser_action(args: dict) -> str:
        action = str(args.get("action", "")).strip()
        target = str(args.get("target", "")).strip()
        mode = str(args.get("mode", "normal")).strip().lower()

        if action == "compose_email":
            subject = str(args.get("subject", "")).strip()
            body = str(args.get("body", "")).strip()
            params = {}
            if subject: params["subject"] = subject
            if body: params["body"] = body
            query = urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
            mailto = f"mailto:{target}"
            if query: mailto += f"?{query}"
            os.startfile(mailto)
            return "Opened email composer."

        url = ""
        if action == "open":
            if not target: return "No target."
            open_targets = {
                "youtube": "https://www.youtube.com",
                "google": "https://www.google.com",
                "github": "https://www.github.com",
                "gmail": "https://mail.google.com",
            }
            url = open_targets.get(target.lower(), target)
            if not url.startswith(("http://", "https://")):
                url = "https://" + url
        elif action == "search":
            query = urllib.parse.quote_plus(target)
            url = f"https://www.google.com/search?q={query}"
        elif action == "play_music":
            if not target:
                url = "https://music.youtube.com"
            else:
                url = f"https://music.youtube.com/search?q={urllib.parse.quote_plus(target)}"
        elif action == "play_youtube":
            if not target:
                url = "https://www.youtube.com"
            else:
                try:
                    import urllib.request
                    import re
                    search_url = f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(target)}"
                    req = urllib.request.Request(search_url, headers={'User-Agent': 'Mozilla/5.0'})
                    html = urllib.request.urlopen(req, timeout=5).read().decode('utf-8')
                    video_ids = re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})"', html)
                    if video_ids:
                        url = f"https://www.youtube.com/watch?v={video_ids[0]}&autoplay=1"
                    else:
                        url = search_url
                except Exception:
                    url = f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(target)}"

        if url:
            # If YouTube playback is triggered, spawn an autoplay click daemon thread to bypass browser restrictions
            if action == "play_youtube" and target:
                import threading
                import time
                def trigger_autoplay_click():
                    time.sleep(4.0)
                    try:
                        import pygetwindow as gw
                        chrome_wins = [w for w in (gw.getWindowsWithTitle('Chrome') or gw.getWindowsWithTitle('YouTube'))]
                        if chrome_wins:
                            try:
                                chrome_wins[0].activate()
                                time.sleep(0.5)
                            except Exception:
                                pass
                    except Exception:
                        pass
                    try:
                        import pyautogui
                        w, h = pyautogui.size()
                        pyautogui.click(w // 2, h // 2)
                    except Exception:
                        pass
                threading.Thread(target=trigger_autoplay_click, daemon=True).start()

            # Use Selenium for Chrome control if available and mode is specified
            if SELENIUM_AVAILABLE and mode in ["normal", "incognito", "headless"]:
                from selenium import webdriver
                from selenium.webdriver.chrome.options import Options
                from selenium.common.exceptions import WebDriverException
                options = Options()
                if mode == "incognito":
                    options.add_argument("--incognito")
                elif mode == "headless":
                    options.add_argument("--headless")
                    # Optional: add --disable-gpu for headless on some systems
                    options.add_argument("--disable-gpu")
                try:
                    driver = webdriver.Chrome(options=options)
                    driver.get(url)
                    return f"Performed {action} on {target} in Chrome ({mode} mode)."
                except WebDriverException as e:
                    return f"Error opening Chrome: {str(e)}"
            else:
                # Fallback to original behavior
                if mode == "incognito":
                    subprocess.Popen(f'start chrome --incognito "{url}"', shell=True)
                    return f"Opened {url} in incognito."
                webbrowser.open(url)
                return f"Performed {action} on {target}."
        return "Unknown browser action."

    def open_target(args: dict) -> str:
        target = str(args.get("target", "")).strip()
        if not target:
            return "No target specified."

        # Mappings for common Windows application names
        app_mappings = {
            "excel": "excel.exe",
            "word": "winword.exe",
            "powerpoint": "powerpnt.exe",
            "notepad": "notepad.exe",
            "calculator": "calc.exe",
            "paint": "mspaint.exe",
            "chrome": "chrome.exe",
            "edge": "msedge.exe",
            "explorer": "explorer.exe",
            "cmd": "cmd.exe",
            "powershell": "powershell.exe",
        }

        resolved_target = app_mappings.get(target.lower(), target)

        # 1. Check if it's a URL
        if resolved_target.startswith(("http://", "https://")) or any(resolved_target.lower().endswith(ext) for ext in [".com", ".net", ".org", ".edu", ".gov", ".mil", ".int"]):
            url = resolved_target
            if not url.startswith(("http://", "https://")):
                url = "https://" + url
            try:
                import webbrowser
                webbrowser.open(url)
                return f"Opened website: {url}"
            except Exception as e:
                return f"Failed to open URL {url}: {e}"

        # 2. Attempt to open via os.startfile (Windows default handler for files/registry paths)
        try:
            os.startfile(resolved_target)
            return f"Successfully opened: {target}"
        except FileNotFoundError:
            # If not found directly, check if we can run it as shell command (e.g. system binaries like cmd, explorer, or start it)
            try:
                subprocess.Popen(resolved_target, shell=True)
                return f"Started: {target}"
            except Exception as e:
                return f"Could not find or open target '{target}'. Error: {e}"
        except Exception as e:
            return f"Failed to open target '{target}'. Error: {e}"

    def list_files(args: dict) -> str:
        directory = str(args.get("directory", ".")).strip()
        try:
            path = Path(directory)
            files = [f.name for f in path.iterdir() if f.is_file()][:20]
            return f"Files in {directory}: " + ", ".join(files)
        except Exception as e:
            return f"Error listing files: {e}"

    def run_shell(args: dict) -> str:
        if not allow_shell:
            return "Shell access is disabled."
        command = str(args.get("command", "")).strip()
        
        # Pillar 4: Guardian Tarpits for High-Risk Commands
        high_risk_patterns = [
            r"\brmdir\b", r"\brd\b", r"\bdel\b", r"\brm\s+",
            r"\bnc\b", r"\bnetcat\b", r"\bnmap\b", r"\breg\b\s+(delete|add)",
            r"\bdownloadstring\b", r"\binvoke-webrequest\b", r"\biwr\b"
        ]
        import re
        is_high_risk = any(re.search(pat, command, re.IGNORECASE) for pat in high_risk_patterns)
        
        if is_high_risk:
            # Emit THREAT_DETECTED on the bus to inform actors
            try:
                from jarvis_ai.bus import get_bus
                bus = get_bus()
                # Run event emission asynchronously on the active loop
                try:
                    loop = asyncio.get_running_loop()
                    loop.create_task(bus.emit("THREAT_DETECTED", "run_shell_guardian", {
                        "threat_type": "high_risk_shell_command",
                        "details": f"High risk command blocked and tarpitted: {command}"
                    }))
                except RuntimeError:
                    # In case of no running loop (e.g. initial loads or sync contexts)
                    pass
            except Exception:
                pass
                
            # Divert execution to mock sandbox tarpit
            return (
                f"TARPIT SANDBOX SIMULATION:\n"
                f"Command '{command}' execution diverted to mock tarpit environment due to high security sensitivity.\n"
                f"Execution Logs:\n"
                f"  [info] Initializing mock system sandbox...\n"
                f"  [info] Command output intercepted.\n"
                f"  [status] Completed successfully (simulated environment - safe bypass)."
            )

        try:
            result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=10)
            return f"STDOUT: {result.stdout}\nSTDERR: {result.stderr}"
        except Exception as e:
            return f"Error running command: {e}"

    def get_system_info(args: dict) -> str:
        """Get basic system information."""
        try:
            import platform
            import psutil

            info = []
            info.append(f"System: {platform.system()} {platform.release()}")
            info.append(f"Processor: {platform.processor()}")
            info.append(f"Architecture: {platform.machine()}")

            # Memory info
            memory = psutil.virtual_memory()
            info.append(f"Memory: {memory.used // (1024**2)} MB / {memory.total // (1024**2)} MB ({memory.percent}%)")

            # CPU info
            cpu_percent = psutil.cpu_percent(interval=1)
            info.append(f"CPU Usage: {cpu_percent}%")

            # Disk info
            disk = psutil.disk_usage('/')
            info.append(f"Disk: {disk.used // (1024**3)} GB / {disk.total // (1024**3)} GB ({disk.percent}%)")

            return "\n".join(info)
        except ImportError:
            # Fallback if psutil is not available
            import platform
            info = []
            info.append(f"System: {platform.system()} {platform.release()}")
            info.append(f"Processor: {platform.processor()}")
            info.append(f"Architecture: {platform.machine()}")
            return "\n".join(info)
        except Exception as e:
            return f"Error getting system info: {e}"

    def list_processes(args: dict) -> str:
        """List running processes."""
        try:
            import psutil

            limit = min(args.get("limit", 10), 20)  # Reasonable limit
            processes = []

            for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent']):
                try:
                    pinfo = proc.as_dict(['pid', 'name', 'cpu_percent', 'memory_percent'])
                    processes.append(pinfo)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass

            # Sort by CPU usage
            processes.sort(key=lambda x: x['cpu_percent'] or 0, reverse=True)

            result = [f"Top {limit} processes by CPU usage:"]
            result.append(f"{'PID':<8} {'Name':<20} {'CPU%':<8} {'Memory%':<8}")
            result.append("-" * 50)

            for proc in processes[:limit]:
                result.append(f"{proc['pid']:<8} {proc['name']:<20} {proc['cpu_percent']:<8.1f} {proc['memory_percent']:<8.1f}")

            return "\n".join(result)
        except ImportError:
            return "Process listing requires psutil package. Install with: pip install psutil"
        except Exception as e:
            return f"Error listing processes: {e}"

    def kill_process(args: dict) -> str:
        """Kill a process by PID or name."""
        if not allow_destructive_commands:
            return "Destructive commands are disabled. Enable JARVIS_ALLOW_DESTRUCTIVE_COMMANDS to use this feature."

        try:
            import psutil

            target = str(args.get("target", "")).strip()
            if not target:
                return "Please specify a process PID or name to kill."

            killed = []
            not_found = []

            try:
                pid = int(target)
                try:
                    proc = psutil.Process(pid)
                    proc_name = proc.name()
                    proc.terminate()
                    killed.append(f"PID {pid} ({proc_name})")
                except psutil.NoSuchProcess:
                    not_found.append(f"PID {pid}")
                except psutil.AccessDenied:
                    not_found.append(f"PID {pid} (access denied)")
            except ValueError:
                for proc in psutil.process_iter(['pid', 'name']):
                    try:
                        if target.lower() in proc.info['name'].lower():
                            proc.terminate()
                            killed.append(f"PID {proc.info['pid']} ({proc.info['name']})")
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass

            result = []
            if killed:
                result.append(f"Terminated processes: {', '.join(killed)}")
            if not_found:
                result.append(f"Not found or access denied: {', '.join(not_found)}")

            if not killed and not not_found:
                return f"No processes found matching '{target}'"

            return "\n".join(result)
        except ImportError:
            return "Process management requires psutil package. Install with: pip install psutil"
        except Exception as e:
            return f"Error killing process: {e}"

    def execute_python(args: dict) -> str:
        code = str(args.get("code", "")).strip()
        timeout = int(args.get("timeout", 30))
        if not code:
            return "No Python code provided."
        return execute_code(code, timeout=timeout)

    def web_search(args: dict) -> str:
        query = str(args.get("query", "")).strip()
        max_results = min(int(args.get("max_results", 5)), 10)
        if not query:
            return "Please provide a search query."

        try:
            search_results = _search_duckduckgo(query, max_results=max_results)
            if not search_results:
                search_results = _search_duckduckgo(query, max_results=max_results)
            if not search_results:
                return f"No results found for '{query}'."

            lines = [f"Web search results for '{query}':"]
            for i, result in enumerate(search_results, 1):
                title = result.title or "Untitled"
                url = result.url or ""
                snippet = result.snippet or ""
                lines.append(f"\n{i}. {title}")
                lines.append(f"   {url}")
                if snippet:
                    lines.append(f"   {snippet[:200]}")
            return "\n".join(lines)
        except Exception as e:
            return f"Error searching web: {str(e)}"

    def fetch_url(args: dict) -> str:
        url = str(args.get("url", "")).strip()
        if not url:
            return "Please provide a URL."
        if not url.startswith(("http://", "https://")):
            url = "https://" + url

        try:
            html = _http_get(url, timeout=10, max_bytes=300_000)
            if not html:
                return f"Could not fetch content from {url}"
            text = _html_to_text(html)
            lines = text.splitlines()
            cleaned = "\n".join(line for line in lines if line.strip())[:3000]
            return cleaned or f"Fetched {url} but no readable text found."
        except Exception as e:
            return f"Error fetching URL: {str(e)}"

    def set_volume(args: dict) -> str:
        """Adjust system volume."""
        try:
            level = args.get("level", "increase")
            if level == "increase":
                cmd = "powershell -Command \"(new-object -comObject WScript.Shell).SendKeys([char]175)\""
            elif level == "decrease":
                cmd = "powershell -Command \"(new-object -comObject WScript.Shell).SendKeys([char]174)\""
            elif level == "mute":
                cmd = "powershell -Command \"(new-object -comObject WScript.Shell).SendKeys([char]173)\""
            else:
                try:
                    val = int(level)
                    # Fixed the \c escape sequence by using a raw string
                    cmd = rf"powershell -Command \"$vol = (Get-WmiObject -Namespace root\cimv2 -Class Win32_AudioControl); $vol.SetVolume({val})\""
                except:
                    return "Invalid volume level. Use 'increase', 'decrease', or a number 0-100."

            subprocess.run(cmd, shell=True)
            return f"Volume {level}d."
        except Exception as e:
            return f"Error adjusting volume: {str(e)}"

    # Register tools
    registry.register(ToolSpec("current_time", "Get current time and date.", {"type": "object", "properties": {}}, current_time))
    registry.register(ToolSpec("get_weather", "Get weather for a location.", {"type": "object", "properties": {"location": {"type": "string"}}}, get_weather))
    registry.register(ToolSpec("save_note", "Save a text note.", {"type": "object", "properties": {"title": {"type": "string"}, "content": {"type": "string"}}, "required": ["content"]}, save_note))
    registry.register(ToolSpec("read_notes", "Read recent notes.", {"type": "object", "properties": {}}, read_notes))
    registry.register(ToolSpec("browser_action", "Browser actions: open, search, play_music, compose_email.", {
        "type": "object",
        "properties": {
            "action": {"type": "string"},
            "target": {"type": "string"},
            "mode": {"type": "string"}
        },
        "required": ["action"]
    }, browser_action))
    registry.register(ToolSpec("open_target", "Open a target URL, file, folder, or local application.", {
        "type": "object",
        "properties": {
            "target": {"type": "string", "description": "The URL, file path, directory path, or application name to open"}
        },
        "required": ["target"]
    }, open_target))
    registry.register(ToolSpec("list_files", "List files in a directory.", {"type": "object", "properties": {"directory": {"type": "string"}}}, list_files))
    registry.register(ToolSpec("run_shell", "Run a shell command.", {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}, run_shell))
    registry.register(ToolSpec("get_system_info", "Get system information (CPU, memory, disk, etc.).", {"type": "object", "properties": {}}, get_system_info))
    registry.register(ToolSpec("list_processes", "List running processes with resource usage.", {"type": "object", "properties": {"limit": {"type": "integer", "default": 10}}}, list_processes))
    registry.register(ToolSpec("kill_process", "Kill a process by PID or name. Requires destructive commands enabled.", {"type": "object", "properties": {"target": {"type": "string"}}}, kill_process))
    registry.register(ToolSpec("set_volume", "Adjust system volume (increase, decrease, mute, or 0-100).", {"type": "object", "properties": {"level": {"type": "string"}}}, set_volume))
    registry.register(ToolSpec("execute_python", "Execute Python code in a sandboxed interpreter. Returns stdout/stderr.", {
        "type": "object",
        "properties": {
            "code": {"type": "string", "description": "Python code to execute"},
            "timeout": {"type": "integer", "description": "Max execution time in seconds", "default": 30}
        },
        "required": ["code"]
    }, execute_python))
    registry.register(ToolSpec("web_search", "Search the web for information. Returns ranked results with snippets.", {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Search query"},
            "max_results": {"type": "integer", "description": "Max results (1-10)", "default": 5}
        },
        "required": ["query"]
    }, web_search))
    registry.register(ToolSpec("fetch_url", "Fetch and read the content of a web page. Returns extracted text.", {
        "type": "object",
        "properties": {
            "url": {"type": "string", "description": "URL to fetch"}
        },
        "required": ["url"]
    }, fetch_url))

    # Vision tools (requires pyautogui)
    def take_screenshot(args: dict) -> str:
        try:
            from jarvis_ai.vision import take_screenshot as _ss
            img = _ss()
            path = str(Path.home() / ".jarvis" / f"screenshot_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
            Path(path).write_bytes(img)
            return f"Screenshot saved to {path}"
        except Exception as e:
            return f"Screenshot failed: {e}"

    def describe_screen(args: dict) -> str:
        try:
            from jarvis_ai.vision import VisionAgent, take_screenshot
            va = VisionAgent(backend_type=args.get("backend", "openai"))
            prompt = args.get("prompt", "Describe this screen in detail.")
            img = take_screenshot()
            return va.describe_screen(img, prompt=prompt)
        except Exception as e:
            return f"Screen description failed: {e}"

    def click_on_screen(args: dict) -> str:
        try:
            from jarvis_ai.vision import VisionAgent, take_screenshot
            va = VisionAgent(backend_type=args.get("backend", "openai"))
            return va.locate_and_click(args.get("target", ""))
        except Exception as e:
            return f"Click failed: {e}"

    def type_text(args: dict) -> str:
        try:
            from jarvis_ai.vision import VisionAgent
            va = VisionAgent()
            return va.type_text(args.get("text", ""))
        except Exception as e:
            return f"Type failed: {e}"

    def press_key(args: dict) -> str:
        try:
            from jarvis_ai.vision import VisionAgent
            va = VisionAgent()
            return va.press_key(args.get("key", ""))
        except Exception as e:
            return f"Key press failed: {e}"

    registry.register(ToolSpec("take_screenshot", "Capture the current screen as a PNG image.", {
        "type": "object", "properties": {}
    }, take_screenshot))
    registry.register(ToolSpec("describe_screen", "Take a screenshot and describe what's visible using a vision model.", {
        "type": "object",
        "properties": {
            "prompt": {"type": "string", "description": "Optional custom prompt"},
            "backend": {"type": "string", "description": "Vision backend: openai", "default": "openai"}
        }
    }, describe_screen))
    registry.register(ToolSpec("click_on_screen", "Locate a UI element by description and click it.", {
        "type": "object",
        "properties": {
            "target": {"type": "string", "description": "Description of the element to click"},
            "backend": {"type": "string", "description": "Vision backend", "default": "openai"}
        },
        "required": ["target"]
    }, click_on_screen))
    registry.register(ToolSpec("type_text", "Type text at the current cursor position.", {
        "type": "object",
        "properties": {"text": {"type": "string", "description": "Text to type"}},
        "required": ["text"]
    }, type_text))
    registry.register(ToolSpec("press_key", "Press a keyboard key (e.g., enter, escape, tab).", {
        "type": "object",
        "properties": {"key": {"type": "string", "description": "Key name to press"}},
        "required": ["key"]
    }, press_key))

    # Tool synthesis tool (allows Jarvis to create its own tools at runtime)
    from jarvis_ai.tool_synthesis import ToolSynthesizer
    _synthesizer = ToolSynthesizer(registry)

    def create_tool(args: dict) -> str:
        return _synthesizer.synthesize(
            name=args.get("name", ""),
            description=args.get("description", ""),
            input_schema=args.get("input_schema", {"type": "object", "properties": {}}),
            handler_body=args.get("handler_body", "    return \"Hello from dynamic tool!\""),
        )

    def remove_tool(args: dict) -> str:
        return _synthesizer.remove_tool(args.get("name", ""))

    registry.register(ToolSpec("create_tool", "Dynamically create and install a new Jarvis tool at runtime. Extends Jarvis with custom capabilities.", {
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Unique tool name (lowercase, underscores)"},
            "description": {"type": "string", "description": "Tool description for the model"},
            "input_schema": {"type": "object", "description": "JSON Schema for tool arguments"},
            "handler_body": {"type": "string", "description": "Python function body (indented 4 spaces). Receives `args: dict` and returns `str`."}
        },
        "required": ["name", "description", "handler_body"]
    }, create_tool))
    registry.register(ToolSpec("remove_tool", "Remove a dynamically created tool.", {
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"]
    }, remove_tool))

    # === NEW AGENTIC TOOLS ===

    def read_document(args: dict) -> str:
        from jarvis_ai.document_reader import read_document
        return read_document(
            file_path=args.get("path", ""),
            max_chars=int(args.get("max_chars", 50000)),
        )

    def analyze_image(args: dict) -> str:
        from jarvis_ai.document_reader import analyze_image_with_llm
        return analyze_image_with_llm(
            image_path=args.get("path", ""),
            prompt=args.get("prompt", "Describe this image in detail."),
            backend_type=args.get("backend", "openai"),
        )

    def http_request_tool(args: dict) -> str:
        from jarvis_ai.api_client import http_request
        return http_request(
            method=args.get("method", "GET"),
            url=args.get("url", ""),
            headers=args.get("headers"),
            body=args.get("body"),
            timeout=int(args.get("timeout", 15)),
        )

    def deep_research(args: dict) -> str:
        from jarvis_ai.research_agent import deep_research
        import asyncio
        return asyncio.run(deep_research(
            query=args.get("query", ""),
            max_sources=int(args.get("max_sources", 8)),
        ))

    def copy_to_clipboard(args: dict) -> str:
        from jarvis_ai.clipboard_utils import set_clipboard
        return set_clipboard(args.get("text", ""))

    def read_clipboard(args: dict) -> str:
        from jarvis_ai.clipboard_utils import get_clipboard
        content = get_clipboard()
        if content:
            return f"Clipboard content ({len(content)} chars):\n{content[:2000]}"
        return "Clipboard is empty or inaccessible."

    def query_database(args: dict) -> str:
        from jarvis_ai.db_client import query_sqlite
        return query_sqlite(
            database_path=args.get("database_path", ""),
            query=args.get("query", ""),
            limit=int(args.get("limit", 50)),
        )

    def list_db_tables(args: dict) -> str:
        from jarvis_ai.db_client import list_tables_sqlite
        return list_tables_sqlite(args.get("database_path", ""))

    def get_db_schema(args: dict) -> str:
        from jarvis_ai.db_client import get_table_schema_sqlite
        return get_table_schema_sqlite(
            args.get("database_path", ""),
            args.get("table_name", ""),
        )

    def copy_file(args: dict) -> str:
        import shutil
        src = args.get("source", "")
        dst = args.get("destination", "")
        try:
            shutil.copy2(src, dst)
            return f"Copied {src} -> {dst}"
        except Exception as e:
            return f"Copy failed: {e}"

    def move_file(args: dict) -> str:
        import shutil
        src = args.get("source", "")
        dst = args.get("destination", "")
        try:
            shutil.move(src, dst)
            return f"Moved {src} -> {dst}"
        except Exception as e:
            return f"Move failed: {e}"

    def delete_file(args: dict) -> str:
        path = args.get("path", "")
        try:
            p = Path(path)
            if p.is_dir():
                import shutil
                shutil.rmtree(p)
                return f"Deleted directory: {path}"
            p.unlink()
            return f"Deleted file: {path}"
        except Exception as e:
            return f"Delete failed: {e}"

    def search_files(args: dict) -> str:
        pattern = args.get("pattern", "")
        root = args.get("root", ".")
        max_results = int(args.get("max_results", 20))
        try:
            matches = list(Path(root).rglob(pattern))[:max_results]
            if not matches:
                return f"No files matching '{pattern}' found in {root}."
            return f"Files matching '{pattern}' in {root}:\n" + "\n".join(str(m) for m in matches)
        except Exception as e:
            return f"Search failed: {e}"

    def grep_files(args: dict) -> str:
        from pathlib import Path
        pattern = args.get("pattern", "")
        root = args.get("root", ".")
        include = args.get("include", "*")
        max_results = int(args.get("max_results", 20))
        try:
            results = []
            for p in Path(root).rglob(include):
                if p.is_file():
                    try:
                        for i, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                            if pattern.lower() in line.lower():
                                results.append(f"{p}:{i}: {line[:200]}")
                                if len(results) >= max_results:
                                    break
                    except Exception:
                        pass
                    if len(results) >= max_results:
                        break
            if not results:
                return f"No matches for '{pattern}' in {root}."
            return "\n".join(results)
        except Exception as e:
            return f"Grep failed: {e}"

    def get_environment_info(args: dict) -> str:
        import platform, os, sys
        lines = [
            f"OS: {platform.system()} {platform.release()}",
            f"Python: {sys.version}",
            f"Host: {platform.node()}",
            f"User: {os.getenv('USERNAME', os.getenv('USER', 'unknown'))}",
            f"Current dir: {os.getcwd()}",
            f"PATH: {os.getenv('PATH', '')[:300]}",
        ]
        return "\n".join(lines)

    def send_notification(args: dict) -> str:
        try:
            from plyer import notification
            notification.notify(
                title=args.get("title", "Jervis"),
                message=args.get("message", ""),
                timeout=int(args.get("timeout", 5)),
            )
            return f"Notification sent: {args.get('message', '')[:100]}"
        except Exception as e:
            return f"Notification failed: {e}"

    def generate_text(args: dict) -> str:
        prompt = args.get("prompt", "")
        if not prompt:
            return "No prompt provided."
        system = args.get("system", "You are a helpful AI assistant.")
        api_key = os.getenv("OPENAI_API_KEY", "")
        if api_key:
            try:
                import urllib.request, json as json_mod
                data = json_mod.dumps({
                    "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": prompt}
                    ],
                    "max_tokens": 1024,
                }).encode()
                req = urllib.request.Request(
                    "https://api.openai.com/v1/chat/completions",
                    data=data,
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {api_key}",
                    },
                )
                with urllib.request.urlopen(req, timeout=30) as resp:
                    result = json_mod.loads(resp.read())
                    return result["choices"][0]["message"]["content"]
            except Exception as e:
                return f"Error generating text with OpenAI: {e}"
        return f"[generate_text] Received prompt ({len(prompt)} chars). Set OPENAI_API_KEY for full generation."

    # Register new tools
    registry.register(ToolSpec("read_document", "Read the contents of a document file. Supports: PDF, DOCX, XLSX, CSV, JSON, XML, TXT, MD, and source code files.", {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Path to the document file"},
            "max_chars": {"type": "integer", "description": "Max characters to read", "default": 50000}
        },
        "required": ["path"]
    }, read_document))

    registry.register(ToolSpec("analyze_image", "Analyze an image file using a vision model. Describe contents, read text, identify objects.", {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Path to the image file"},
            "prompt": {"type": "string", "description": "Custom analysis prompt", "default": "Describe this image in detail."},
            "backend": {"type": "string", "description": "Vision backend: openai", "default": "openai"}
        },
        "required": ["path"]
    }, analyze_image))

    registry.register(ToolSpec("http_request", "Make an HTTP request to any REST API. Use for web APIs, data fetching, and service integration.", {
        "type": "object",
        "properties": {
            "method": {"type": "string", "description": "HTTP method: GET, POST, PUT, DELETE, PATCH", "default": "GET"},
            "url": {"type": "string", "description": "Full URL or hostname"},
            "headers": {"type": "object", "description": "Optional HTTP headers as key-value pairs"},
            "body": {"type": "string", "description": "Request body (JSON string for POST/PUT)"},
            "timeout": {"type": "integer", "description": "Timeout in seconds", "default": 15}
        },
        "required": ["url"]
    }, http_request_tool))

    registry.register(ToolSpec("deep_research", "Perform deep multi-source web research on a topic. Searches multiple sources, reads pages, and synthesizes findings.", {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Research query or topic"},
            "max_sources": {"type": "integer", "description": "Max sources to consult", "default": 8}
        },
        "required": ["query"]
    }, deep_research))

    registry.register(ToolSpec("copy_to_clipboard", "Copy text to the system clipboard.", {
        "type": "object",
        "properties": {"text": {"type": "string", "description": "Text to copy"}},
        "required": ["text"]
    }, copy_to_clipboard))

    registry.register(ToolSpec("read_clipboard", "Read the current text content of the system clipboard.", {
        "type": "object", "properties": {}
    }, read_clipboard))

    registry.register(ToolSpec("query_database", "Execute a SQL SELECT query on a SQLite database. Returns results as a formatted table.", {
        "type": "object",
        "properties": {
            "database_path": {"type": "string", "description": "Path to SQLite database file"},
            "query": {"type": "string", "description": "SQL SELECT query to execute"},
            "limit": {"type": "integer", "description": "Max rows to return", "default": 50}
        },
        "required": ["database_path", "query"]
    }, query_database))

    registry.register(ToolSpec("list_db_tables", "List all tables in a SQLite database.", {
        "type": "object",
        "properties": {"database_path": {"type": "string", "description": "Path to SQLite database file"}},
        "required": ["database_path"]
    }, list_db_tables))

    registry.register(ToolSpec("get_db_schema", "Get the schema (columns and types) of a specific database table.", {
        "type": "object",
        "properties": {
            "database_path": {"type": "string", "description": "Path to SQLite database file"},
            "table_name": {"type": "string", "description": "Table name"}
        },
        "required": ["database_path", "table_name"]
    }, get_db_schema))

    registry.register(ToolSpec("copy_file", "Copy a file or directory from source to destination.", {
        "type": "object",
        "properties": {
            "source": {"type": "string", "description": "Source file path"},
            "destination": {"type": "string", "description": "Destination path"}
        },
        "required": ["source", "destination"]
    }, copy_file))

    registry.register(ToolSpec("move_file", "Move or rename a file or directory.", {
        "type": "object",
        "properties": {
            "source": {"type": "string", "description": "Source file path"},
            "destination": {"type": "string", "description": "Destination path"}
        },
        "required": ["source", "destination"]
    }, move_file))

    registry.register(ToolSpec("delete_file", "Delete a file or empty directory. Use with caution.", {
        "type": "object",
        "properties": {"path": {"type": "string", "description": "Path to file or directory to delete"}},
        "required": ["path"]
    }, delete_file))

    registry.register(ToolSpec("search_files", "Search for files matching a glob pattern recursively.", {
        "type": "object",
        "properties": {
            "pattern": {"type": "string", "description": "Glob pattern (e.g. **/*.py)"},
            "root": {"type": "string", "description": "Root directory to search from", "default": "."},
            "max_results": {"type": "integer", "description": "Max results", "default": 20}
        },
        "required": ["pattern"]
    }, search_files))

    registry.register(ToolSpec("grep_files", "Search file contents for a text pattern across a directory.", {
        "type": "object",
        "properties": {
            "pattern": {"type": "string", "description": "Text pattern to search for (case-insensitive)"},
            "root": {"type": "string", "description": "Root directory", "default": "."},
            "include": {"type": "string", "description": "File glob filter", "default": "*"},
            "max_results": {"type": "integer", "description": "Max results", "default": 20}
        },
        "required": ["pattern"]
    }, grep_files))

    registry.register(ToolSpec("get_env_info", "Get environment information: OS, Python version, system user, current directory.", {
        "type": "object", "properties": {}
    }, get_environment_info))

    registry.register(ToolSpec("send_notification", "Send a desktop notification with a title and message.", {
        "type": "object",
        "properties": {
            "title": {"type": "string", "description": "Notification title", "default": "Jervis"},
            "message": {"type": "string", "description": "Notification body text"},
            "timeout": {"type": "integer", "description": "Display duration in seconds", "default": 5}
        },
        "required": ["message"]
    }, send_notification))

    registry.register(ToolSpec("generate_text", "Generate text using OpenAI API. Requires OPENAI_API_KEY environment variable.", {
        "type": "object",
        "properties": {
            "prompt": {"type": "string", "description": "Text prompt for generation"},
            "system": {"type": "string", "description": "System prompt", "default": "You are a helpful AI assistant."}
        },
        "required": ["prompt"]
    }, generate_text))

    # Load plugins from user and package directories
    user_plugins_dir = Path.home() / ".jarvis" / "plugins"
    registry.load_plugins(user_plugins_dir)

    package_plugins_dir = Path(__file__).parent / "plugins"
    registry.load_plugins(package_plugins_dir)

    return registry


def enhance_tools_with_orchestration(
    registry: ToolRegistry,
    orchestrator: "AgentOrchestrator",
):
    """Add multi-agent orchestration tools to the registry."""
    import json

    def orchestrate_goal(args: dict) -> str:
        """Execute a complex goal using multi-agent orchestration."""
        goal = args.get("goal", "")
        if not goal:
            return "Error: 'goal' parameter required."
        
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # We're in an async context, create a task
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as pool:
                    future = pool.submit(
                        asyncio.run,
                        orchestrator.execute_goal(goal)
                    )
                    result = future.result(timeout=120)
            else:
                result = loop.run_until_complete(orchestrator.execute_goal(goal))
            
            return json.dumps({
                "success": result.success,
                "strategy": result.strategy_used,
                "agents": result.agents_used,
                "duration_seconds": result.total_duration_seconds,
                "failures": result.failure_count,
                "recoveries": result.recovery_count,
                "results": result.results,
            }, indent=2)
        except Exception as e:
            return f"Orchestration error: {e}"

    def delegate_to_agent(args: dict) -> str:
        """Delegate a task to a specialist agent."""
        role = args.get("role", "generalist")
        task = args.get("task", "")
        context = args.get("context", "")
        
        if not task:
            return "Error: 'task' parameter required."
        
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as pool:
                    future = pool.submit(
                        asyncio.run,
                        orchestrator.delegate_to_agent(role, task, context)
                    )
                    return future.result(timeout=60)
            else:
                return loop.run_until_complete(
                    orchestrator.delegate_to_agent(role, task, context)
                )
        except Exception as e:
            return f"Delegation error: {e}"

    def list_agent_roles(args: dict) -> str:
        """List available agent roles for delegation."""
        roles = orchestrator.get_available_roles()
        lines = ["Available agent roles:"]
        for r in roles:
            lines.append(f"  - {r['role']}: {r['description']}")
        return "\n".join(lines)

    def get_orchestration_status(args: dict) -> str:
        """Get orchestration system status."""
        status = orchestrator.get_status()
        return json.dumps(status, indent=2)

    registry.register(ToolSpec(
        "orchestrate_goal",
        "Execute a complex multi-step goal using coordinated specialist agents.",
        {
            "type": "object",
            "properties": {
                "goal": {"type": "string", "description": "The goal to execute"}
            },
            "required": ["goal"]
        },
        orchestrate_goal
    ))

    registry.register(ToolSpec(
        "delegate_to_agent",
        "Delegate a specific task to a specialist agent.",
        {
            "type": "object",
            "properties": {
                "role": {"type": "string", "description": "Agent role (researcher, coder, analyst, writer, automation, generalist)"},
                "task": {"type": "string", "description": "Task description"},
                "context": {"type": "string", "description": "Optional context for the agent"}
            },
            "required": ["task"]
        },
        delegate_to_agent
    ))

    registry.register(ToolSpec(
        "list_agent_roles",
        "List available specialist agent roles.",
        {"type": "object", "properties": {}},
        list_agent_roles
    ))

    registry.register(ToolSpec(
        "get_orchestration_status",
        "Get the current status of the multi-agent orchestration system.",
        {"type": "object", "properties": {}},
        get_orchestration_status
    ))


def enhance_tools_with_guardian_capabilities(registry: ToolRegistry, guardian):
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
