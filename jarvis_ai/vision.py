from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import base64
import io
import logging
import time
from pathlib import Path
from typing import Any, AsyncIterator

try:
    import pyautogui
    PYAUTOGUI_AVAILABLE = True
except ImportError:
    PYAUTOGUI_AVAILABLE = False

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False


def take_screenshot() -> bytes:
    if not PYAUTOGUI_AVAILABLE:
        raise RuntimeError("pyautogui not installed. pip install pyautogui")
    screenshot = pyautogui.screenshot()
    buffer = io.BytesIO()
    screenshot.save(buffer, format="PNG")
    return buffer.getvalue()


def encode_image(image_bytes: bytes) -> str:
    return base64.b64encode(image_bytes).decode("utf-8")


@trace_class
class VisionAgent:
    def __init__(
        self,
        backend_type: str = "openai",
        openai_api_key: str = "",
        openai_model: str = "gpt-4o",
    ) -> None:
        self.backend_type = backend_type
        self.openai_api_key = openai_api_key
        self.openai_model = openai_model
        self._client = None

    def _ensure_client(self) -> None:
        if self._client is not None:
            return
        from openai import OpenAI
        if self.backend_type == "openai":
            self._client = OpenAI(api_key=self.openai_api_key)
        else:
            raise ValueError(f"Unsupported vision backend: {self.backend_type}. Use 'openai'.")

    def describe_screen(self, image_bytes: bytes | None = None, prompt: str = "Describe this screen in detail.") -> str:
        self._ensure_client()
        img_b64 = encode_image(image_bytes or take_screenshot())

        response = self._client.chat.completions.create(
            model=self.openai_model,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img_b64}"}},
                ],
            }],
            max_tokens=500,
        )
        return response.choices[0].message.content or ""

    def locate_and_click(self, target: str) -> str:
        try:
            description = self.describe_screen(
                prompt=f"List all visible UI elements with their labels and approximate screen positions (x,y area). Focus on finding: '{target}'."
            )
        except Exception as e:
            return f"Vision error: {e}"

        if not PYAUTOGUI_AVAILABLE:
            return f"pyautogui not available. Vision saw:\n{description[:500]}"

        import re
        numbers = re.findall(r"\b(\d{2,4})\b", description)
        coordinates = [(int(numbers[i]), int(numbers[i + 1])) for i in range(0, len(numbers) - 1, 2)]
        if coordinates:
            x, y = coordinates[0]
            x = max(0, min(x, pyautogui.size().width))
            y = max(0, min(y, pyautogui.size().height))
            pyautogui.click(x, y)
            time.sleep(0.5)
            return f"Clicked at ({x}, {y}) based on vision analysis of: '{target}'."

        return f"Could not determine coordinates. Vision analysis:\n{description[:500]}"

    def type_text(self, text: str) -> str:
        if not PYAUTOGUI_AVAILABLE:
            return "pyautogui not available."
        import pyautogui as pg
        pg.write(text, interval=0.05)
        return f"Typed: {text[:100]}"

    def press_key(self, key: str) -> str:
        if not PYAUTOGUI_AVAILABLE:
            return "pyautogui not available."
        import pyautogui as pg
        pg.press(key)
        return f"Pressed key: {key}"
