from __future__ import annotations

import subprocess
import sys


def get_clipboard() -> str:
    try:
        import pyperclip
        return pyperclip.paste()
    except ImportError:
        pass
    try:
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.OpenClipboard(0)
            try:
                handle = ctypes.windll.user32.GetClipboardData(13)
                if handle:
                    data = ctypes.c_char_p(handle).value
                    return (data or b"").decode("utf-8", errors="replace")
            finally:
                ctypes.windll.user32.CloseClipboard()
    except Exception:
        pass
    return ""


def set_clipboard(text: str) -> str:
    try:
        import pyperclip
        pyperclip.copy(text)
        return f"Copied {len(text)} characters to clipboard."
    except ImportError:
        pass
    try:
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.OpenClipboard(0)
            ctypes.windll.user32.EmptyClipboard()
            data = text.encode("utf-16-le")
            handle = ctypes.windll.kernel32.GlobalAlloc(0x42, len(data) + 2)
            ptr = ctypes.windll.kernel32.GlobalLock(handle)
            ctypes.windll.kernel32.RtlMoveMemory(ptr, data, len(data))
            ctypes.windll.kernel32.GlobalUnlock(handle)
            ctypes.windll.user32.SetClipboardData(13, handle)
            ctypes.windll.user32.CloseClipboard()
            return f"Copied {len(text)} characters to clipboard."
    except Exception:
        pass
    return "Clipboard access not available. Install pyperclip: pip install pyperclip"
