"""Compare ways of fitting a long support chat into a model request."""

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

HERE = Path(__file__).parent


def check_api_key() -> None:
    """Load .env into the environment and stop if the key is missing.

    Only checks the key exists. Never prints or logs its value.
    """
    load_dotenv(HERE / ".env")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY is not set. Copy .env.example to .env and add your key.")


def load_jsonl(path: Path) -> list[dict]:
    """Read a JSON Lines file: one JSON object per non-blank line."""
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main() -> None:
    check_api_key()
    print("API key: found")
    turns = load_jsonl(HERE / "chat.jsonl")
    questions = load_jsonl(HERE / "questions.jsonl")
    print(f"Turns: {len(turns)}")
    print(f"Questions: {len(questions)}")


if __name__ == "__main__":
    main()
