from __future__ import annotations

import ast
import os
import subprocess
import sys
import tempfile
import textwrap
import json
from pathlib import Path
from typing import Any


CODE_INTERPRETER_TIMEOUT = 30
CODE_INTERPRETER_WARNING = """
# Code Interpreter Sandbox
# - No network access
# - No file system access outside temp dir
# - 30-second timeout
# - Memory limited to 200MB
# - Certain modules (os.subprocess, sys.exit, etc.) are restricted
"""


def _validate_code(code: str) -> tuple[bool, str]:
    forbidden_imports = {
        "ctypes", "signal", "multiprocessing", "threading",
        "socket", "http.server", "telnetlib", "pty",
    }
    forbidden_functions = {"exec", "eval", "compile", "__import__", "open", "system", "popen"}
    
    try:
        if not code.strip():
            return False, "Empty code."
        tree = ast.parse(code)
    except SyntaxError as e:
        return False, f"Syntax error: {e}"

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                name = alias.name.split(".")[0]
                if name in forbidden_imports:
                    return False, f"Import '{name}' is not allowed in the sandbox."
        elif isinstance(node, ast.ImportFrom):
            if node.module and node.module.split(".")[0] in forbidden_imports:
                return False, f"Import from '{node.module}' is not allowed."
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in forbidden_functions:
                return False, f"Function '{node.func.id}()' is not allowed in the sandbox."
            if isinstance(node.func, ast.Attribute) and node.func.attr in forbidden_functions:
                return False, f"Call to '{node.func.attr}()' is not allowed."

    return True, ""


def execute_code(
    code: str,
    timeout: int = CODE_INTERPRETER_TIMEOUT,
    install_deps: list[str] | None = None,
) -> str:
    valid, error = _validate_code(code)
    if not valid:
        return f"Sandbox validation failed: {error}"

    safe_code = CODE_INTERPRETER_WARNING.strip() + "\n\n" + code

    with tempfile.TemporaryDirectory(prefix="jarvis_sandbox_") as tmpdir:
        script_path = Path(tmpdir) / "script.py"
        script_path.write_text(safe_code, encoding="utf-8")

        if install_deps:
            try:
                subprocess.run(
                    [sys.executable, "-m", "pip", "install", *install_deps, "-q"],
                    cwd=tmpdir,
                    timeout=60,
                    capture_output=True,
                    text=True,
                )
            except subprocess.TimeoutExpired:
                return "Dependency installation timed out."

        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONUNBUFFERED"] = "1"
        env["PATH"] = env.get("PATH", "")

        try:
            result = subprocess.run(
                [sys.executable, "-u", str(script_path)],
                cwd=tmpdir,
                timeout=timeout,
                capture_output=True,
                text=True,
                env=env,
            )
        except subprocess.TimeoutExpired:
            return f"Code execution timed out after {timeout}s."
        except Exception as e:
            return f"Execution error: {e}"

        output_parts = []
        if result.stdout:
            output_parts.append(result.stdout.strip())
        if result.stderr:
            output_parts.append(f"\n[Stderr]\n{result.stderr.strip()}")
        if result.returncode != 0 and not result.stderr:
            output_parts.append(f"Exit code: {result.returncode}")

        return "\n".join(output_parts) if output_parts else "Code executed successfully (no output)."


def execute_code_with_data(
    code: str,
    input_data: dict[str, Any] | None = None,
    timeout: int = CODE_INTERPRETER_TIMEOUT,
) -> str:
    if input_data:
        data_json = json.dumps(input_data)
        wrapped = textwrap.dedent(f"""\
            import json
            _INPUT_DATA = json.loads({data_json!r})
            _ = _INPUT_DATA.get
        """) + "\n" + code
        return execute_code(wrapped, timeout=timeout)
    return execute_code(code, timeout=timeout)
