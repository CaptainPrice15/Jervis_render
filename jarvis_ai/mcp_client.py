from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, Callable

from mcp import ClientSession, Tool
from mcp.client.stdio import StdioServerParameters, stdio_client


@dataclass
@trace_class
class MCPServerConfig:
    name: str
    command: str
    args: list[str] = field(default_factory=list)
    env: dict[str, str] | None = None


@trace_class
class MCPClient:
    def __init__(self, config: MCPServerConfig) -> None:
        self.config = config
        self.session: ClientSession | None = None
        self._read: Any = None
        self._write: Any = None
        self._cleanup: Callable | None = None

    async def connect(self) -> bool:
        server_params = StdioServerParameters(
            command=self.config.command,
            args=self.config.args,
            env=self.config.env,
        )
        try:
            transport = stdio_client(server_params)
            self._read, self._write = await transport.__aenter__()
            self.session = await ClientSession(self._read, self._write).__aenter__()
            await self.session.initialize()
            self._cleanup = lambda: asyncio.ensure_future(
                self._do_cleanup(transport)
            )
            return True
        except Exception as e:
            logging.warning(f"MCP server '{self.config.name}' failed: {e}")
            return False

    async def _do_cleanup(self, transport: Any) -> None:
        try:
            if self.session:
                await self.session.__aexit__(None, None, None)
            await transport.__aexit__(None, None, None)
        except Exception:
            pass

    async def list_tools(self) -> list[Tool]:
        if not self.session:
            return []
        try:
            result = await self.session.list_tools()
            return result.tools
        except Exception as e:
            logging.warning(f"Failed to list MCP tools from '{self.config.name}': {e}")
            return []

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> str:
        if not self.session:
            return f"MCP server '{self.config.name}' not connected."
        try:
            result = await self.session.call_tool(name, arguments)
            parts = []
            for content in result.content:
                if hasattr(content, "text") and content.text:
                    parts.append(content.text)
            return "\n".join(parts) if parts else f"Tool {name} returned no text."
        except Exception as e:
            return f"MCP tool '{name}' error: {e}"

    async def close(self) -> None:
        if self._cleanup:
            try:
                await self._cleanup()
            except Exception:
                pass
            self._cleanup = None
        self.session = None


@trace_class
class MCPToolManager:
    def __init__(self) -> None:
        self.clients: list[MCPClient] = []

    async def add_server(self, config: MCPServerConfig) -> bool:
        client = MCPClient(config)
        ok = await client.connect()
        if ok:
            self.clients.append(client)
            logging.info(f"MCP server '{config.name}' connected.")
        return ok

    def tool_specs_for(self, server_name: str) -> list[tuple[str, str, dict, Callable]]:
        specs: list[tuple[str, str, dict, Callable]] = []
        for client in self.clients:
            if client.config.name != server_name:
                continue
            tools = asyncio.run(self._get_tools(client))
            for tool in tools:
                input_schema = tool.inputSchema if hasattr(tool, 'inputSchema') else tool.input_schema
                specs.append((
                    f"{client.config.name}_{tool.name}",
                    tool.description or f"MCP tool: {tool.name}",
                    input_schema,
                    self._make_handler(client, tool),
                ))
        return specs

    def tool_specs(self) -> list[tuple[str, str, dict, Callable]]:
        specs: list[tuple[str, str, dict, Callable]] = []
        for client in self.clients:
            specs.extend(self.tool_specs_for(client.config.name))
        return specs

    def _make_handler(self, client: MCPClient, tool: Tool) -> Callable:
        def handler(args: dict) -> str:
            try:
                import asyncio
                return asyncio.run(client.call_tool(tool.name, args))
            except Exception as e:
                return f"Error: {e}"
        return handler

    async def _get_tools(self, client: MCPClient) -> list[Tool]:
        return await client.list_tools()

    async def close_all(self) -> None:
        for client in self.clients:
            await client.close()
        self.clients.clear()
