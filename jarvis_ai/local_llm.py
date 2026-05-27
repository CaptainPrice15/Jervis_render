"""
Real local LLM backend for Jervis.
Supports llama.cpp (GGUF models) and Ollama.
Falls back to rule-based behavior if no model is loaded.
"""
from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import json
import os
import re
from dataclasses import dataclass
from typing import Any, AsyncIterator, Optional

from jarvis_ai.llm import LLMResponse


# Regex to detect tool calls in model output
TOOL_CALL_RE = re.compile(r'\[TOOL:\s*(\w+)\]\s*(\{.*?\})\s*\[/TOOL\]', re.DOTALL)

# System prompt template for local models with tool-calling support
_LOCAL_SYSTEM_PROMPT = """You are {assistant_name}, a helpful AI assistant.
You help {owner_name} with tasks: coding, research, file management, system tasks, web browsing, answering questions, and general assistance.

## Available Tools
{tools_section}

## Tool Calling Protocol
To use a tool, output EXACTLY this format (no extra text around it):
[TOOL: tool_name]
{{"arg1": "value1", "arg2": "value2"}}
[/TOOL]

After the tool runs, you will see its result. Use it to respond to the user.
You can call multiple tools in sequence. Always wait for the result before responding.

## Guidelines
- Be concise but thorough
- For coding: write clean code
- For research: provide structured summaries
- When uncertain, say so
- Use the user's name ({owner_name}) when appropriate
- Power mode: {power_mode}

{context_section}""".strip()


# Chat format templates for different models
CHAT_FORMATS = {
    "phi3": {
        "system": "<|system|>\n{system}<|end|>\n",
        "user": "<|user|>\n{message}<|end|>\n",
        "assistant": "<|assistant|>\n{message}<|end|>\n",
        "prompt": "<|assistant|>\n",
    },
    "llama3": {
        "system": "<|start_header_id|>system<|end_header_id|>\n\n{system}<|eot_id|>",
        "user": "<|start_header_id|>user<|end_header_id|>\n\n{message}<|eot_id|>",
        "assistant": "<|start_header_id|>assistant<|end_header_id|>\n\n{message}<|eot_id|>",
        "prompt": "<|start_header_id|>assistant<|end_header_id|>\n\n",
    },
    "gemma": {
        "system": "<start_of_turn>user\n{system}\n<end_of_turn>\n",
        "user": "<start_of_turn>user\n{message}\n<end_of_turn>\n",
        "assistant": "<start_of_turn>model\n{message}\n<end_of_turn>\n",
        "prompt": "<start_of_turn>model\n",
    },
    "qwen": {
        "system": "<|im_start|>system\n{system}<|im_end|>\n",
        "user": "<|im_start|>user\n{message}<|im_end|>\n",
        "assistant": "<|im_start|>assistant\n{message}<|im_end|>\n",
        "prompt": "<|im_start|>assistant\n",
    },
    "default": {
        "system": "### System:\n{system}\n\n",
        "user": "### User:\n{message}\n\n",
        "assistant": "### Assistant:\n{message}\n\n",
        "prompt": "### Assistant:\n",
    },
}


def _detect_chat_format(model_path_or_name: str) -> str:
    """Detect chat format from model name/path."""
    name = model_path_or_name.lower()
    if "phi" in name and "3" in name:
        return "phi3"
    elif "llama" in name and "3" in name:
        return "llama3"
    elif "gemma" in name:
        return "gemma"
    elif "qwen" in name:
        return "qwen"
    return "default"


def _build_prompt(
    model_format: str,
    system_prompt: str,
    messages: list[dict[str, Any]],
) -> str:
    """Build a formatted prompt for the local model."""
    fmt = CHAT_FORMATS.get(model_format, CHAT_FORMATS["default"])
    parts = []

    if system_prompt:
        parts.append(fmt["system"].format(system=system_prompt))

    for msg in messages:
        role = msg.get("role", "")
        content = str(msg.get("content", ""))
        if role == "user":
            parts.append(fmt["user"].format(message=content))
        elif role == "assistant":
            parts.append(fmt["assistant"].format(message=content))
        elif role == "system" and not system_prompt:
            parts.append(fmt["system"].format(system=content))

    parts.append(fmt["prompt"])
    return "".join(parts)


@trace_class
class LocalModelBackend:
    """
    Real local LLM backend using llama-cpp-python.
    Loads a GGUF model and does actual inference.
    """

    def __init__(
        self,
        assistant_name: str,
        owner_name: str,
        model_path: str = "",
        model_name: str = "phi-3-mini-4k-instruct",
        max_tokens: int = 2048,
        temperature: float = 0.7,
        n_ctx: int = 4096,
        n_threads: int = 0,
        power_mode: str = "power",
    ) -> None:
        self.assistant_name = assistant_name
        self.owner_name = owner_name
        self.model_path = model_path
        self.model_name = model_name
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.n_ctx = n_ctx
        self.n_threads = n_threads if n_threads > 0 else max(1, os.cpu_count() or 4)
        self.power_mode = power_mode
        self._model = None
        self._chat_format = _detect_chat_format(model_path or model_name)
        self._load_model()

    def _load_model(self) -> None:
        """Attempt to load the GGUF model."""
        if not self.model_path or not os.path.isfile(self.model_path):
            return

        try:
            from llama_cpp import Llama
            print(f"[LocalModel] Loading {self.model_path}...")
            self._model = Llama(
                model_path=self.model_path,
                n_ctx=self.n_ctx,
                n_threads=self.n_threads,
                verbose=False,
            )
            print(f"[LocalModel] Loaded successfully. Format: {self._chat_format}")
        except ImportError:
            print("[LocalModel] llama-cpp-python not installed. Run: pip install llama-cpp-python")
        except Exception as e:
            print(f"[LocalModel] Failed to load model: {e}")

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    @staticmethod
    def _format_tools_for_prompt(tools: list[dict]) -> str:
        """Format tool descriptions for the model prompt."""
        if not tools:
            return "No tools available. Answer based on your knowledge."
        lines = []
        for t in tools[:20]:
            name = t.get("function", {}).get("name", "unknown")
            desc = t.get("function", {}).get("description", "")
            params = t.get("function", {}).get("parameters", {})
            props = params.get("properties", {}) if isinstance(params, dict) else {}
            args_desc = ", ".join(
                f"{k}: {v.get('description', '')}" for k, v in props.items()
            ) if props else "no arguments"
            lines.append(f"- {name}: {desc}  Args: {args_desc}")
        return "\n".join(lines)

    @staticmethod
    def _parse_tool_calls(text: str) -> list[tuple[str, dict]]:
        """Parse tool calls from model output. Returns list of (tool_name, args_dict)."""
        calls = []
        for m in TOOL_CALL_RE.finditer(text):
            name = m.group(1)
            try:
                args = json.loads(m.group(2))
            except json.JSONDecodeError:
                args = {}
            calls.append((name, args))
        return calls

    def _build_system_prompt(self, memory, brain_context, tools: list[dict] | None = None) -> str:
        """Build a context-rich system prompt with tool descriptions."""
        name = memory.profile.get("preferred_name") or memory.profile.get("name") if memory else ""
        focus = brain_context.current_focus if brain_context else ""
        last_topic = str(memory.context.get("last_topic", "")).strip() if memory else ""
        last_intent = str(memory.context.get("last_intent", "")).strip() if memory else ""

        parts = []
        if self.power_mode:
            parts.append(f"Assistant power mode is {self.power_mode}.")
        if name:
            parts.append(f"The user's name is {name}.")
        if focus:
            parts.append(f"The user's current focus is: {focus}.")
        if last_topic:
            parts.append(f"The previous topic was: {last_topic}.")
        if last_intent:
            parts.append(f"The previous intent was: {last_intent}.")
        if brain_context and brain_context.entities:
            parts.append(f"Entities mentioned: {', '.join(brain_context.entities[:5])}.")
        if brain_context and brain_context.related_memories:
            parts.append(f"Related memories: {', '.join(brain_context.related_memories[:3])}.")
        if brain_context and brain_context.action_hint:
            parts.append(f"Likely action: {brain_context.action_hint}.")

        context_section = "\n".join(parts) if parts else ""
        tools_section = self._format_tools_for_prompt(tools or [])

        return _LOCAL_SYSTEM_PROMPT.format(
            assistant_name=self.assistant_name,
            owner_name=self.owner_name,
            tools_section=tools_section,
            power_mode=self.power_mode,
            context_section=context_section,
        )

    async def respond(
        self,
        system_prompt: str,
        messages: list[dict[str, Any]],
        tools: list[dict],
        tool_executor,
        memory=None,
        brain_context=None,
    ) -> AsyncIterator[str]:
        """Streaming response with tool-calling support.
        Streams tokens when no tools are needed; falls back to respond_full for tool calls."""
        if not self.is_loaded:
            yield "[Local LLM not loaded. Falling back to rule-based mode.]\n\n"
            return

        effective_sys = system_prompt or self._build_system_prompt(memory, brain_context, tools)

        if tool_executor is None:
            async def tool_executor(name, args):
                return ""

        prompt = _build_prompt(self._chat_format, effective_sys, messages)

        # Generate and check for tool calls
        def _generate():
            return self._model(
                prompt,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                stop=["<|user|>", "<|end|>", "<|eot_id|>", "<|im_end|>", "### User:", "<start_of_turn>user"],
                stream=False,
            )

        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, _generate)
        text = result["choices"][0]["text"].strip()

        tool_calls = self._parse_tool_calls(text)

        if not tool_calls:
            yield text
            return

        # Has tool calls — start with text before the first tool
        idx = text.find("[TOOL:")
        if idx > 0:
            yield text[:idx].strip() + "\n"

        msgs = list(messages)
        msgs.append({"role": "assistant", "content": text})
        max_rounds = 5
        for round_i in range(max_rounds):
            new_calls = self._parse_tool_calls(text) if round_i == 0 else tool_calls
            if not new_calls:
                break
            for tool_name, tool_args in new_calls:
                try:
                    result_text = await tool_executor(tool_name, json.dumps(tool_args))
                except Exception as e:
                    result_text = f"Error: {e}"
                msgs.append({"role": "user", "content": f"[Tool {tool_name} result]:\n{result_text}\n\nContinue."})

            # Generate next response
            next_prompt = _build_prompt(self._chat_format, effective_sys, msgs)

            def _next():
                return self._model(
                    next_prompt,
                    max_tokens=self.max_tokens,
                    temperature=self.temperature,
                    stream=False,
                )

            result = await loop.run_in_executor(None, _next)
            text = result["choices"][0]["text"].strip()
            yield "\n" + text

            tool_calls = self._parse_tool_calls(text)
            if not tool_calls:
                break

    async def _generate_text(self, system_prompt: str, messages: list[dict]) -> str:
        """Generate text from the model."""
        prompt = _build_prompt(self._chat_format, system_prompt, messages)

        def _generate():
            return self._model(
                prompt,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                stop=["<|user|>", "<|end|>", "<|eot_id|>", "<|im_end|>", "### User:", "<start_of_turn>user"],
                stream=False,
            )

        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, _generate)
        return result["choices"][0]["text"].strip()

    async def respond_full(
        self,
        system_prompt: str,
        messages: list[dict[str, Any]],
        tools: list[dict],
        tool_executor,
        memory=None,
        brain_context=None,
    ) -> LLMResponse:
        """Non-streaming full response with tool-calling support."""
        if not self.is_loaded:
            return LLMResponse(text="[Local LLM not loaded. Falling back to rule-based mode.]")

        effective_sys = system_prompt or self._build_system_prompt(memory, brain_context, tools)

        # Guard: no tool_executor means no tool calling
        if tool_executor is None:
            async def tool_executor(name, args):
                return ""

        max_tool_rounds = 5
        tool_total = 0

        # Build working messages list
        msgs = list(messages)
        final_text = ""

        while tool_total < max_tool_rounds:
            text = await self._generate_text(effective_sys, msgs)
            if not text:
                break

            tool_calls = self._parse_tool_calls(text)
            if not tool_calls:
                # Remove tool call syntax from any lingering artifacts, return clean text
                clean_text = TOOL_CALL_RE.sub("", text).strip()
                final_text = clean_text if clean_text else text
                break

            # Execute each tool call
            clean_before = text[:text.find("[TOOL:")].strip()
            if clean_before:
                final_text += clean_before + "\n"

            msgs.append({"role": "assistant", "content": text})
            for tool_name, tool_args in tool_calls:
                tool_total += 1
                try:
                    result_text = await tool_executor(tool_name, json.dumps(tool_args))
                except Exception as e:
                    result_text = f"Error calling {tool_name}: {e}"
                msgs.append({"role": "user", "content": f"[Tool {tool_name} result]:\n{result_text}\n\nContinue with your response based on this result."})

        # If we exhausted tool rounds, return accumulated text
        if tool_total >= max_tool_rounds and not final_text:
            final_text = text or ""

        return LLMResponse(text=final_text.strip() or "[I don't have the right tool for that.]")


@trace_class
class OllamaBackend:
    """
    Local LLM backend via Ollama API.
    Supports tool calling via the same text-based [TOOL:] protocol.
    """

    def __init__(
        self,
        assistant_name: str,
        owner_name: str,
        model_name: str = "phi3",
        host: str = "http://localhost:11434",
        max_tokens: int = 2048,
        temperature: float = 0.7,
        power_mode: str = "power",
    ) -> None:
        self.assistant_name = assistant_name
        self.owner_name = owner_name
        self.model_name = model_name
        self.host = host.rstrip("/")
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.power_mode = power_mode
        self._available = self._check_available()

    def _check_available(self) -> bool:
        try:
            import requests
            r = requests.get(f"{self.host}/api/tags", timeout=2)
            return r.status_code == 200
        except Exception:
            return False

    @property
    def is_available(self) -> bool:
        return self._available

    @property
    def is_loaded(self) -> bool:
        return self._available

    @staticmethod
    def _format_tools_for_prompt(tools: list[dict]) -> str:
        return LocalModelBackend._format_tools_for_prompt(tools)

    @staticmethod
    def _parse_tool_calls(text: str) -> list[tuple[str, dict]]:
        return LocalModelBackend._parse_tool_calls(text)

    async def _ollama_chat(self, system_prompt: str, messages: list[dict], stream: bool = False) -> str | list[str]:
        """Send a chat request to Ollama."""
        import requests
        ollama_messages = []
        if system_prompt:
            ollama_messages.append({"role": "system", "content": system_prompt})
        for msg in messages:
            ollama_messages.append({
                "role": msg.get("role", "user"),
                "content": str(msg.get("content", "")),
            })

        response = requests.post(
            f"{self.host}/api/chat",
            json={
                "model": self.model_name,
                "messages": ollama_messages,
                "stream": stream,
                "options": {
                    "temperature": self.temperature,
                    "num_predict": self.max_tokens,
                },
            },
            timeout=120,
        )

        if stream:
            chunks = []
            for line in response.iter_lines():
                if not line:
                    continue
                data = json.loads(line)
                if "message" in data and "content" in data["message"]:
                    chunks.append(data["message"]["content"])
                if data.get("done"):
                    break
            return chunks
        else:
            data = response.json()
            return data.get("message", {}).get("content", "")

    async def respond(
        self,
        system_prompt: str,
        messages: list[dict[str, Any]],
        tools: list[dict],
        tool_executor,
        memory=None,
        brain_context=None,
    ) -> AsyncIterator[str]:
        """Streaming response via Ollama with tool-calling support."""
        if not self._available:
            yield "[Ollama not available. Run 'ollama serve' and try again.]\n\n"
            return

        if tool_executor is None:
            async def tool_executor(name, args):
                return ""

        try:
            text = await self._ollama_chat(system_prompt, messages, stream=False)

            tool_calls = self._parse_tool_calls(text)
            if not tool_calls:
                yield text.strip()
                return

            idx = text.find("[TOOL:")
            if idx > 0:
                yield text[:idx].strip() + "\n"

            msgs = list(messages)
            msgs.append({"role": "assistant", "content": text})
            for _ in range(5):
                for tool_name, tool_args in tool_calls:
                    try:
                        result_text = await tool_executor(tool_name, json.dumps(tool_args))
                    except Exception as e:
                        result_text = f"Error: {e}"
                    msgs.append({"role": "user", "content": f"[Tool {tool_name} result]:\n{result_text}\n\nContinue."})

                text = await self._ollama_chat(system_prompt, msgs, stream=False)
                yield "\n" + text.strip()
                tool_calls = self._parse_tool_calls(text)
                if not tool_calls:
                    break
        except Exception as e:
            yield f"[Ollama error: {e}]\n\n"

    async def respond_full(
        self,
        system_prompt: str,
        messages: list[dict[str, Any]],
        tools: list[dict],
        tool_executor,
        memory=None,
        brain_context=None,
    ) -> LLMResponse:
        """Non-streaming response via Ollama with tool-calling support."""
        if not self._available:
            return LLMResponse(text="[Ollama not available. Run 'ollama serve' and try again.]")

        if tool_executor is None:
            async def tool_executor(name, args):
                return ""

        try:
            text = await self._ollama_chat(system_prompt, messages, stream=False)
            tool_calls = self._parse_tool_calls(text)

            if not tool_calls:
                return LLMResponse(text=text.strip())

            msgs = list(messages)
            msgs.append({"role": "assistant", "content": text})
            final_text = text[:text.find("[TOOL:")].strip() if "[TOOL:" in text else ""

            for _ in range(5):
                for tool_name, tool_args in tool_calls:
                    try:
                        result_text = await tool_executor(tool_name, json.dumps(tool_args))
                    except Exception as e:
                        result_text = f"Error: {e}"
                    msgs.append({"role": "user", "content": f"[Tool {tool_name} result]:\n{result_text}\n\nContinue."})

                text = await self._ollama_chat(system_prompt, msgs, stream=False)
                final_text = text.strip()
                tool_calls = self._parse_tool_calls(text)
                if not tool_calls:
                    break

            return LLMResponse(text=final_text)
        except Exception as e:
            return LLMResponse(text=f"[Ollama error: {e}]")
