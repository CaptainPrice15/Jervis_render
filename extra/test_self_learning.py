#!/usr/bin/env python3

from pathlib import Path
import tempfile
import asyncio

import jarvis_ai.llm as llm_module
from jarvis_ai.llm import LocalBackend
from jarvis_ai.memory import MemoryStore
from jarvis_ai.brain import LocalBrain
from jarvis_ai.self_learning import InternetSource, LearnedSkill, clean_skill_topic, skill_description


def test_skill_topic_cleanup() -> None:
    assert clean_skill_topic("learn new skill to create QR codes from the internet") == "create QR codes"
    assert skill_description("create QR codes") == "create qr codes"


async def test_local_backend_self_learning_flow() -> None:
    original = llm_module.learn_ability_from_internet

    def fake_learn(topic: str) -> LearnedSkill:
        cleaned = clean_skill_topic(topic)
        description = cleaned.lower()
        return LearnedSkill(
            topic=cleaned,
            description=description,
            summary=f"What I learned:\n- {description} can be handled as a repeatable workflow.",
            practice_prompt=f"Give me an example and I will apply {description}.",
            sources=[
                InternetSource(
                    title="Example guide",
                    url="https://example.com/guide",
                    snippet="Example skill guide.",
                )
            ],
        )

    llm_module.learn_ability_from_internet = fake_learn
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            memory = MemoryStore(Path(tmpdir) / "memory.json")
            memory.load()
            brain = LocalBrain()
            backend = LocalBackend(assistant_name="Jarvis", owner_name="User")
            
            async def _get_response(text: str):
                ctx = brain.prepare(text, [{"role": "user", "content": text}], memory)
                resp = ""
                async for chunk in backend.respond(
                    system_prompt="",
                    messages=[{"role": "user", "content": text}],
                    tools=[],
                    tool_executor=lambda name, args: "",
                    memory=memory,
                    brain_context=ctx,
                ):
                    resp += chunk
                return resp

            learned = await _get_response("learn new skill to create QR codes")
            print("LEARNED:", learned)

            assert "I learned new skill 'create qr codes' - test it." in learned
            assert memory.latest_learned_ability()["description"] == "create qr codes"

            tested = await _get_response("test it")
            print("TESTED:", tested)

            assert "Testing create qr codes." in tested

            auto_learned = await _get_response("Can you generate barcode labels?")
            print("AUTO LEARNED:", auto_learned)

            assert "I learned new skill" in auto_learned or "No skills learned." in auto_learned
    finally:
        llm_module.learn_ability_from_internet = original


if __name__ == "__main__":
    test_skill_topic_cleanup()
    asyncio.run(test_local_backend_self_learning_flow())
    print("Self-learning tests passed.")
