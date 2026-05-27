from jarvis_ai.system_logger import trace_class
import asyncio
import json
import logging
from typing import Optional, List, Dict, Any

from jarvis_ai.interfaces.actor import IActor
from jarvis_ai.bus import EventBus, Event
from jarvis_ai.interfaces.memory import IMemoryStore

GRAPH_EXTRACTION_PROMPT = """
You are a Knowledge Graph extraction engine.
Given the following input text, extract any important entities (people, places, concepts, technologies, projects) and the relationships between them.

Return ONLY a valid JSON array of objects. Each object must have exactly these keys: "source", "target", and "relation".
Example:
[
  {"source": "Gourab", "relation": "WORKS_ON", "target": "Jervis"},
  {"source": "Jervis", "relation": "USES", "target": "Python"}
]

If no meaningful relationships are found, return an empty array: []
Do not include markdown blocks or any other text. Output strict JSON.
"""

@trace_class
class KnowledgeGraphActor(IActor):
    """
    Asynchronously processes text to extract semantic triples using the LLM,
    then feeds them into the MemoryStore graph.
    """
    def __init__(self, memory: IMemoryStore, backend: object):
        self.memory = memory
        self.backend = backend
        self._bus: Optional[EventBus] = None

    @property
    def name(self) -> str:
        return "KnowledgeGraphActor"

    async def start(self, bus: EventBus) -> None:
        self._bus = bus
        self._bus.subscribe("user.input", self._on_user_input)
        self._bus.subscribe("memory.new_fact", self._on_new_fact)
        logging.info("KnowledgeGraphActor started.")

    async def stop(self) -> None:
        if self._bus:
            self._bus.unsubscribe("user.input", self._on_user_input)
            self._bus.unsubscribe("memory.new_fact", self._on_new_fact)
        logging.info("KnowledgeGraphActor stopped.")

    async def _process_text(self, text: str) -> None:
        if not text or len(text.split()) < 3:
            return
            
        try:
            # Query LLM
            messages = [{"role": "user", "content": text}]
            response_chunks = []
            async for chunk in self.backend.respond(
                system_prompt=GRAPH_EXTRACTION_PROMPT,
                messages=messages,
                tools=[],
                tool_executor=None,
                memory=None,
                brain_context=None
            ):
                response_chunks.append(chunk)
                
            full_response = "".join(response_chunks).strip()
            
            # Clean up potential markdown blocks
            if full_response.startswith("```json"):
                full_response = full_response[7:]
            if full_response.startswith("```"):
                full_response = full_response[3:]
            if full_response.endswith("```"):
                full_response = full_response[:-3]
            full_response = full_response.strip()

            if not full_response or full_response == "[]":
                return
                
            triples = json.loads(full_response)
            if isinstance(triples, list) and len(triples) > 0:
                self.memory.add_graph_triples(triples)
                logging.debug(f"KnowledgeGraphActor extracted {len(triples)} triples.")
                
        except json.JSONDecodeError:
            pass # Invalid JSON from LLM
        except Exception as e:
            logging.error(f"KnowledgeGraphActor error: {e}")

    async def _on_user_input(self, event: Event) -> None:
        text = event.data.get("text", "")
        # Run in background to avoid blocking the event loop
        asyncio.create_task(self._process_text(text))

    async def _on_new_fact(self, event: Event) -> None:
        text = event.data.get("text", "")
        asyncio.create_task(self._process_text(text))
