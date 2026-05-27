from ..tools import ToolSpec
import random


JOKE_TOOL_SPEC = ToolSpec(
    name="get_joke",
    description="Get a random joke to lighten the mood.",
    input_schema={"type": "object", "properties": {}},
    handler=lambda _: random.choice([
        "Why don't scientists trust atoms? Because they make up everything!",
        "Did you hear about the mathematician who's afraid of negative numbers? He'll stop at nothing to avoid them.",
        "Why did the scarecrow win an award? Because he was outstanding in his field.",
        "I told my wife she was drawing her eyebrows too high. She looked surprised.",
        "Don't trust atoms, they make up everything!"
    ])
)


def register(registry):
    """Register the joke tool with the given registry."""
    registry.register(JOKE_TOOL_SPEC)