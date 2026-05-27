from jarvis_ai.system_logger import trace_class
import asyncio
from typing import Optional
from .action import JarvisAction

try:
    import pyautogui
    PYAUTOGUI_AVAILABLE = True
    pyautogui.FAILSAFE = True # Move mouse to corner to abort
except ImportError:
    PYAUTOGUI_AVAILABLE = False

@trace_class
class GUIInteractionAction(JarvisAction):
    def __init__(self, action_type: str, x: Optional[int] = None, y: Optional[int] = None, text: Optional[str] = None, key: Optional[str] = None):
        self.action_type = action_type # 'click', 'type', 'press'
        self.x = x
        self.y = y
        self.text = text
        self.key = key

    async def execute(self) -> str:
        if not PYAUTOGUI_AVAILABLE:
            return "Failed: pyautogui not available."
            
        try:
            # We use asyncio.to_thread because pyautogui calls are blocking
            if self.action_type == 'click':
                if self.x is not None and self.y is not None:
                    await asyncio.to_thread(pyautogui.click, x=self.x, y=self.y)
                    return f"Clicked at ({self.x}, {self.y})"
                else:
                    await asyncio.to_thread(pyautogui.click)
                    return "Clicked at current mouse position"
            elif self.action_type == 'type':
                if self.text:
                    await asyncio.to_thread(pyautogui.write, self.text, interval=0.05)
                    return f"Typed text: '{self.text}'"
            elif self.action_type == 'press':
                if self.key:
                    await asyncio.to_thread(pyautogui.press, self.key)
                    return f"Pressed key: '{self.key}'"
            
            return f"Unknown GUI action type: {self.action_type}"
        except Exception as e:
            return f"GUI interaction failed: {str(e)}. (Did you trigger failsafe?)"

    async def revert(self) -> str:
        # GUI actions cannot be easily mathematically reverted (e.g. un-clicking a button).
        # A true revert would require knowing the exact app state.
        return "Warning: GUI interactions cannot be automatically reverted."

    def describe(self) -> str:
        if self.action_type == 'click':
            return f"GUI Automation: Click mouse at ({self.x}, {self.y})"
        elif self.action_type == 'type':
            return f"GUI Automation: Type text '{self.text}'"
        elif self.action_type == 'press':
            return f"GUI Automation: Press keyboard key '{self.key}'"
        return f"GUI Automation: {self.action_type}"

    def requires_approval(self) -> bool:
        # ALWAYS require approval before Jervis takes over the mouse/keyboard
        return True
