#!/usr/bin/env python3

from pathlib import Path
import json
import tempfile

from jarvis_ai.brain import LocalBrain
from jarvis_ai.llm import LocalBackend
from jarvis_ai.memory import MemoryStore


def test_activity_question_does_not_replay_media_focus() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        memory = MemoryStore(Path(tmpdir) / "memory.json")
        memory.load()
        memory.set_context_value("current_focus", "open youtube play song numb")

        history = [
            {"role": "user", "content": "open youtube play song numb"},
            {"role": "assistant", "content": "Playing numb on YouTube."},
        ]
        user_text = "what u doing?"
        brain_context = LocalBrain().prepare(user_text, history, memory)

        calls = []

        def tool_executor(name: str, args: str) -> str:
            calls.append((name, json.loads(args)))
            return "tool called"

        async def run_test():
            response = await LocalBackend(assistant_name="Jarvis", owner_name="User").respond_full(
                system_prompt="",
                messages=[*history, {"role": "user", "content": user_text}],
                tools=[],
                tool_executor=tool_executor,
                memory=memory,
                brain_context=brain_context,
            )
            assert brain_context.resolved_user_text == user_text
            assert calls == []
            assert "playing numb on youtube" not in response.text.lower()
            assert "standing by" in response.text.lower()

        import asyncio
        asyncio.run(run_test())


if __name__ == "__main__":
    test_activity_question_does_not_replay_media_focus()
    print("Command understanding tests passed.")
