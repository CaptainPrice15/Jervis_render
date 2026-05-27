from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import json
import logging
import urllib.parse
from pathlib import Path
from typing import Any, List, Set

from jarvis_ai.interfaces.actor import IActor
from jarvis_ai.bus import EventBus, Event
from jarvis_ai.config import Settings
from jarvis_ai.interfaces.memory import IMemoryStore

logger = logging.getLogger(__name__)

@trace_class
class WebDashboardActor(IActor):
    """
    Subsystem hosting a premium Web Control Center (Web UI) on port 8080.
    Decoupled and lightweight, using native asyncio.start_server.
    Exposes an SSE event stream, static UI assets, and Jervis state endpoints.
    """

    def __init__(self, settings: Settings, memory: IMemoryStore, assistant: Any = None):
        self.settings = settings
        self.memory = memory
        self.assistant = assistant
        self._bus: EventBus | None = None
        self._server: asyncio.Server | None = None
        self._sse_clients: Set[asyncio.StreamWriter] = set()
        self._active_connections: Set[asyncio.Task] = set()
        self._running = False

    @property
    def name(self) -> str:
        return "WebDashboardActor"

    async def start(self, bus: EventBus) -> None:
        self._bus = bus
        self._running = True
        
        # Subscribe to all EventBus traffic
        self._bus.subscribe("*", self._on_event)
        
        # Start async TCP server
        port = self.settings.dashboard_port
        try:
            self._server = await asyncio.start_server(
                self._handle_client, "127.0.0.1", port
            )
            logger.info(f"WebDashboardActor: Started Web Control Center on http://127.0.0.1:{port}")
        except Exception as e:
            logger.error(f"Failed to start web dashboard server on port {port}: {e}")

    async def stop(self) -> None:
        self._running = False
        self._sse_clients.clear()
        
        if self._bus:
            self._bus.unsubscribe("*", self._on_event)

        if self._server:
            self._server.close()
            await self._server.wait_closed()
            logger.info("WebDashboardActor stopped.")

        # Cancel any active client handler tasks
        if self._active_connections:
            for task in list(self._active_connections):
                task.cancel()
            self._active_connections.clear()

    async def _on_event(self, event: Event) -> None:
        """Forward all EventBus events to connected Server-Sent Events (SSE) clients."""
        if not self._sse_clients:
            return
            
        # Serialize Event
        payload = {
            "topic": event.topic,
            "source": event.source,
            "data": self._sanitize_for_json(event.data),
            "timestamp": event.timestamp
        }
        
        data_str = f"data: {json.dumps(payload)}\n\n"
        data_bytes = data_str.encode("utf-8")
        
        # Send to all SSE clients in parallel
        disconnected = []
        for writer in list(self._sse_clients):
            try:
                writer.write(data_bytes)
                await writer.drain()
            except Exception:
                disconnected.append(writer)
                
        for w in disconnected:
            self._sse_clients.discard(w)

    def _sanitize_for_json(self, data: Any) -> Any:
        """Clean object payloads so they are strictly JSON-serializable."""
        if isinstance(data, dict):
            return {k: self._sanitize_for_json(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [self._sanitize_for_json(x) for x in data]
        elif isinstance(data, (str, int, float, bool)) or data is None:
            return data
        else:
            return str(data)

    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        """Handle single HTTP client request."""
        task = asyncio.current_task()
        if task:
            self._active_connections.add(task)
            
        try:
            # Read request line
            req_line = await reader.readline()
            if not req_line:
                writer.close()
                await writer.wait_closed()
                return

            req_str = req_line.decode("utf-8").strip()
            parts = req_str.split(" ")
            if len(parts) < 2:
                writer.close()
                return
                
            method, path = parts[0], parts[1]
            
            # Read headers until empty line
            headers = {}
            body_len = 0
            while True:
                line = await reader.readline()
                if not line or line == b"\r\n":
                    break
                line_str = line.decode("utf-8").strip()
                if ":" in line_str:
                    k, v = line_str.split(":", 1)
                    headers[k.strip().lower()] = v.strip()
                    if k.strip().lower() == "content-length":
                        body_len = int(v.strip())

            # Read body if any
            body = b""
            if body_len > 0:
                body = await reader.readexactly(body_len)

            # Route requests
            parsed_url = urllib.parse.urlparse(path)
            clean_path = parsed_url.path
            
            if method == "OPTIONS":
                await self._send_options_response(writer)
                return
                
            if clean_path == "/api/events":
                await self._serve_sse_stream(writer)
            elif clean_path == "/api/state":
                await self._serve_state(writer)
            elif clean_path == "/api/memory":
                await self._serve_memory(writer)
            elif clean_path == "/api/action/approve" and method == "POST":
                await self._handle_action_approval(writer, body, approve=True)
            elif clean_path == "/api/action/reject" and method == "POST":
                await self._handle_action_approval(writer, body, approve=False)
            elif clean_path == "/api/chat" and method == "POST":
                await self._handle_chat(writer, body)
            else:
                await self._serve_static(writer, clean_path)

        except (asyncio.CancelledError, ConnectionError):
            pass
        except Exception as e:
            logger.error(f"WebDashboardActor: Error handling request: {e}")
        finally:
            if task:
                self._active_connections.discard(task)
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass

    async def _serve_sse_stream(self, writer: asyncio.StreamWriter) -> None:
        """Upgrade HTTP client to a continuous Server-Sent Events stream."""
        response_headers = (
            "HTTP/1.1 200 OK\r\n"
            "Content-Type: text/event-stream\r\n"
            "Cache-Control: no-cache\r\n"
            "Connection: keep-alive\r\n"
            "Access-Control-Allow-Origin: *\r\n"
            "\r\n"
        )
        writer.write(response_headers.encode("utf-8"))
        await writer.drain()
        
        self._sse_clients.add(writer)
        
        # Stream initial greeting packet
        init_payload = {
            "topic": "dashboard.connection",
            "source": "web_server",
            "data": {"message": "Welcome to Jervis Control Center!"},
            "timestamp": asyncio.get_event_loop().time()
        }
        writer.write(f"data: {json.dumps(init_payload)}\n\n".encode("utf-8"))
        await writer.drain()
        
        # Keep TCP stream open
        while self._running:
            await asyncio.sleep(10)
            try:
                writer.write(b": ping\n\n")
                await writer.drain()
            except Exception:
                break
        
        self._sse_clients.discard(writer)

    async def _serve_state(self, writer: asyncio.StreamWriter) -> None:
        """Serve Jervis's real-time state variables (wellness, relationship, brain active tasks)."""
        life_state = {}
        relationship_state = {}
        
        if self.assistant:
            # If passed object is AssistantActor, it wraps JarvisAssistant in self.assistant.assistant
            wrapped_assistant = getattr(self.assistant, "assistant", None)
            if wrapped_assistant is not None:
                life_state = getattr(wrapped_assistant, "life_state", {})
                relationship_state = getattr(wrapped_assistant, "relationship_state", {})
            else:
                life_state = getattr(self.assistant, "life_state", {})
                relationship_state = getattr(self.assistant, "relationship_state", {})
            
            # Fallback to actor's latest states if empty
            if not life_state:
                life_state = getattr(self.assistant, "_latest_life_state", {})
            if not relationship_state:
                relationship_state = getattr(self.assistant, "_latest_relationship", {})

        payload = {
            "assistant_name": self.settings.assistant_name,
            "owner_name": self.settings.owner_name,
            "power_mode": self.settings.power_mode,
            "life_state": self._sanitize_for_json(life_state),
            "relationship_state": self._sanitize_for_json(relationship_state),
            "active_task": self.memory.active_task() or "Idle",
            "current_focus": self.memory.current_focus() or "None",
        }
        await self._send_json_response(writer, payload)

    async def _serve_memory(self, writer: asyncio.StreamWriter) -> None:
        """Serve complete Jervis tiered memory node layout for 2D visualization."""
        # Convert memory nodes & edges
        nodes_list = []
        for key, node in getattr(self.memory, "nodes", {}).items():
            nodes_list.append({
                "id": node.id,
                "label": node.label,
                "properties": node.properties,
                "created_at": node.created_at
            })
            
        edges_list = []
        for edge in getattr(self.memory, "edges", []):
            edges_list.append({
                "source": edge.source,
                "target": edge.target,
                "relation": edge.relation,
                "weight": edge.weight
            })

        # Inject RAG vector memory metrics if enabled
        vector_memory_status = "Disabled"
        vector_facts = []
        if getattr(self.memory, "vector_memory", None) is not None:
            vector_memory_status = "Enabled"
            # Get latest factual nodes retrieved or query ChromaDB locally if distance tracking is active
            if hasattr(self.memory.vector_memory, "get_recent_memories"):
                vector_facts = self.memory.vector_memory.get_recent_memories(limit=10)

        payload = {
            "nodes": nodes_list,
            "edges": edges_list,
            "facts": self._sanitize_for_json(getattr(self.memory, "facts", [])[-15:]),
            "profile": getattr(self.memory, "profile", {}),
            "preferences": getattr(self.memory, "preferences", {}),
            "vector_memory_status": vector_memory_status,
            "vector_facts_distance": vector_facts
        }
        await self._send_json_response(writer, payload)

    async def _handle_action_approval(self, writer: asyncio.StreamWriter, body: bytes, approve: bool) -> None:
        """Process action sandbox approvals/rejections directly from browser UI."""
        try:
            data = json.loads(body.decode("utf-8"))
            action_id = int(data.get("action_id"))
            
            topic = "orchestrator.approve" if approve else "orchestrator.reject"
            if self._bus:
                await self._bus.emit(topic, "web_dashboard", {"action_id": action_id})
                
            await self._send_json_response(writer, {"status": "success", "message": f"Action {action_id} processing submitted."})
        except Exception as e:
            await self._send_json_response(writer, {"status": "error", "message": str(e)}, status_code=400)

    async def _handle_chat(self, writer: asyncio.StreamWriter, body: bytes) -> None:
        """Send chat messages typed in dashboard directly into user input stream."""
        try:
            data = json.loads(body.decode("utf-8"))
            text = data.get("text", "").strip()
            
            if text and self._bus:
                await self._bus.emit("user.input", "web_dashboard", {"text": text})
                await self._send_json_response(writer, {"status": "success"})
            else:
                await self._send_json_response(writer, {"status": "error", "message": "Empty message"}, status_code=400)
        except Exception as e:
            await self._send_json_response(writer, {"status": "error", "message": str(e)}, status_code=400)

    async def _serve_static(self, writer: asyncio.StreamWriter, path: str) -> None:
        """Serve local static single-page application dashboard assets."""
        if path == "/" or path == "":
            path = "/index.html"
            
        # Standardize security
        clean_path = path.lstrip("/")
        if ".." in clean_path:
            await self._send_response(writer, b"Access Denied", "text/plain", 403)
            return

        static_dir = Path(__file__).parent.parent / "web"
        file_path = static_dir / clean_path
        
        if not file_path.exists() or not file_path.is_file():
            # If requesting index page, generate default if missing
            if clean_path == "index.html":
                await self._send_response(writer, b"Index UI not compiled yet", "text/plain", 404)
            else:
                await self._send_response(writer, b"File Not Found", "text/plain", 404)
            return

        # Infer mime type
        mime = "text/html"
        if file_path.suffix == ".css":
            mime = "text/css"
        elif file_path.suffix == ".js":
            mime = "application/javascript"
        elif file_path.suffix == ".json":
            mime = "application/json"
        elif file_path.suffix in [".png", ".jpg", ".jpeg"]:
            mime = f"image/{file_path.suffix[1:]}"

        data = file_path.read_bytes()
        await self._send_response(writer, data, mime)

    async def _send_json_response(self, writer: asyncio.StreamWriter, data: Any, status_code: int = 200) -> None:
        payload = json.dumps(data).encode("utf-8")
        await self._send_response(writer, payload, "application/json", status_code)

    async def _send_response(self, writer: asyncio.StreamWriter, body: bytes, content_type: str, status_code: int = 200) -> None:
        status_text = "OK"
        if status_code == 400:
            status_text = "Bad Request"
        elif status_code == 403:
            status_text = "Forbidden"
        elif status_code == 404:
            status_text = "Not Found"
            
        headers = (
            f"HTTP/1.1 {status_code} {status_text}\r\n"
            f"Content-Type: {content_type}\r\n"
            f"Content-Length: {len(body)}\r\n"
            "Connection: close\r\n"
            "Access-Control-Allow-Origin: *\r\n"
            "\r\n"
        )
        writer.write(headers.encode("utf-8") + body)
        await writer.drain()

    async def _send_options_response(self, writer: asyncio.StreamWriter) -> None:
        headers = (
            "HTTP/1.1 200 OK\r\n"
            "Access-Control-Allow-Origin: *\r\n"
            "Access-Control-Allow-Methods: GET, POST, OPTIONS\r\n"
            "Access-Control-Allow-Headers: Content-Type, Authorization\r\n"
            "Content-Length: 0\r\n"
            "Connection: close\r\n"
            "\r\n"
        )
        writer.write(headers.encode("utf-8"))
        await writer.drain()
