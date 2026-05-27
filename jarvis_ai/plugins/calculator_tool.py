from ..tools import ToolSpec
import math
import re


def safe_eval(expression):
    """Safely evaluate a mathematical expression."""
    # Remove any dangerous characters
    expression = re.sub(r'[^0-9+\-*/().\s]', '', expression)
    try:
        # Use eval with restricted globals/locals for safety
        result = eval(expression, {"__builtins__": {}}, {math: math})
        return str(result)
    except Exception as e:
        return f"Error: Invalid expression - {str(e)}"


CALCULATOR_TOOL_SPEC = ToolSpec(
    name="calculate",
    description="Evaluate a mathematical expression safely.",
    input_schema={
        "type": "object",
        "properties": {
            "expression": {
                "type": "string",
                "description": "Mathematical expression to evaluate (e.g., '2 + 2 * 3')"
            }
        },
        "required": ["expression"]
    },
    handler=lambda args: safe_eval(args.get("expression", ""))
)


def register(registry):
    """Register the calculator tool with the given registry."""
    registry.register(CALCULATOR_TOOL_SPEC)