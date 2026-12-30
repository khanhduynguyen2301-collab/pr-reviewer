"""The only file that talks to the model."""

import os

from google import genai

MODEL = os.environ.get("MODEL", "gemini-3.8-flash")


def generate(prompt: str, thinking: str = "medium") -> str:
    """Send one prompt to the model and return its text reply."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise SystemExit("GEMINI_API_KEY is not set. See README.md.")

    client = genai.Client(api_key=key)
    result = client.interactions.create(
        model=MODEL,
        input=prompt,
        generation_config={"thinking_level": thinking},
    )
    return result.output_text
