from __future__ import annotations

import os
import sys

def _supports_color() -> bool:
    if os.name == "nt":
        return "WT_SESSION" in os.environ or "ANSICON" in os.environ
    return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()

_USE_COLOR = _supports_color()

def _c(code: int, text: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _USE_COLOR else text

def _rgb(r: int, g: int, b: int, text: str) -> str:
    return f"\033[38;2;{r};{g};{b}m{text}\033[0m" if _USE_COLOR else text

def dim(text: str) -> str:
    return _c(2, text)

def cyan(text: str) -> str:
    return _rgb(0, 200, 255, text)

def green(text: str) -> str:
    return _rgb(0, 230, 120, text)

def yellow(text: str) -> str:
    return _rgb(255, 210, 60, text)

def red(text: str) -> str:
    return _rgb(255, 80, 80, text)

def bold(text: str) -> str:
    return _c(1, text)

def gray(text: str) -> str:
    return _rgb(120, 130, 140, text)

def magenta(text: str) -> str:
    return _rgb(180, 100, 255, text)

_W = 58

def header(text: str = "jervis") -> str:
    return f"{cyan(bold(text.upper()))} {dim('=' * _W)}"

def footer(text: str = "done") -> str:
    return f"  {dim(text)} {dim('=' * (_W - len(text) - 3))}"

def divider(tag: str = "") -> str:
    if tag:
        return f"  {dim(tag)}"
    return ""

def prompt() -> str:
    return f"{cyan('>')} "

tag = lambda label: f"  {green('*')} {gray(label)}"
suggestion_line = lambda text: f"    {dim(text)}"
memory_line = lambda text: f" {green('*')} {text}"
error_text = lambda text: f" {red('!')} {red(text)}"
goal_text = lambda text: f" {yellow('*')} {text}"
status_ok = lambda text: f" {green('*')} {text}"
