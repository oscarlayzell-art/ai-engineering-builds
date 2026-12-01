"""Compare ways of fitting a long support chat into a model request."""

import json
import os
import sys
from pathlib import Path

import anthropic
from dotenv import load_dotenv

HERE = Path(__file__).parent
MODEL = "claude-haiku-5-5"
SYSTEM_PROMPT = (
    "You are reviewing a customer support chat. "
    "Answer the final question briefly, using only what the chat says."
)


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


def build_messages(turns: list[dict], question: str) -> list[dict]:
    """Chat turns in order as user/assistant messages, then the question."""
    messages = [{"role": t["role"], "content": t["content"]} for t in turns]
    messages.append({"role": "user", "content": question})
    return messages


def ask(client, messages: list[dict]):
    """Send one request and return the full API response."""
    return client.messages.create(
        model=MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=messages,
        output_config={"effort": "low"},
    )


def answer_text(response) -> str:
    """Join the text blocks of a response (skipping any thinking blocks)."""
    return "".join(block.text for block in response.content if block.type == "text")


def main() -> None:
    check_api_key()
    turns = load_jsonl(HERE / "chat.jsonl")
    questions = load_jsonl(HERE / "questions.jsonl")
    print(f"Turns: {len(turns)}  Questions: {len(questions)}")

    question = questions[0]
    messages = build_messages(turns, question["question"])
    response = ask(anthropic.Anthropic(), messages)

    print(f"\nQ: {question['question']}")
    print(f"A: {answer_text(response)}")
    print(f"\nInput tokens:  {response.usage.input_tokens}")
    print(f"Output tokens: {response.usage.output_tokens}")


if __name__ == "__main__":
    main()
