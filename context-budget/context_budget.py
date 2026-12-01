"""Compare ways of fitting a long support chat into a model request."""

import json
import os
import sys
from pathlib import Path

import anthropic
from dotenv import load_dotenv

HERE = Path(__file__).parent
MODEL = "claude-haiku-5-5"
RECENT_TURNS = 6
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


def build_request(turns: list[dict], question: str, note: str | None = None) -> dict:
    """Build one request for any version, in the fixed order:
    system prompt, then note (if any), then turns, then the question.

    The API takes the system prompt in its own `system` field, so the note
    goes straight after it there. Turns and the question become `messages`.
    """
    system = SYSTEM_PROMPT
    if note:
        system += f"\n\nNote of the earlier conversation:\n{note}"
    messages = [{"role": t["role"], "content": t["content"]} for t in turns]
    messages.append({"role": "user", "content": question})
    return {"system": system, "messages": messages}


def ask(client, request: dict):
    """Send one request and return the full API response."""
    return client.messages.create(
        model=MODEL,
        max_tokens=1024,
        output_config={"effort": "low"},
        **request,
    )


def is_right(answer: str, expected: str) -> bool:
    """Right if the answer contains the expected text, ignoring case."""
    return expected.lower() in answer.lower()


def run_version(client, name: str, turns: list[dict], questions: list[dict],
                note: str | None = None) -> None:
    """Ask every question as a separate call and print the results."""
    print(f"=== Version: {name} ({len(turns)} turns) ===")
    correct = 0
    input_tokens = []
    for q in questions:
        response = ask(client, build_request(turns, q["question"], note))
        answer = answer_text(response)
        right = is_right(answer, q["answer_contains"])
        correct += right
        input_tokens.append(response.usage.input_tokens)
        print(f"\nQ{q['id']}: {q['question']}")
        print(f"A: {answer}")
        print(f"{'RIGHT' if right else 'WRONG'} (looking for '{q['answer_contains']}')"
              f"  input tokens: {response.usage.input_tokens}")
    average = sum(input_tokens) / len(input_tokens)
    print(f"\nCorrect: {correct}/{len(questions)}")
    print(f"Average input tokens per call: {average:.0f}")


def answer_text(response) -> str:
    """Join the text blocks of a response (skipping any thinking blocks)."""
    return "".join(block.text for block in response.content if block.type == "text")


def main() -> None:
    check_api_key()
    turns = load_jsonl(HERE / "chat.jsonl")
    questions = load_jsonl(HERE / "questions.jsonl")
    print(f"Turns: {len(turns)}  Questions: {len(questions)}\n")

    versions = {
        "full": turns,
        "recent": turns[-RECENT_TURNS:],
    }
    chosen = sys.argv[1:] or list(versions)
    for name in chosen:
        if name not in versions:
            sys.exit(f"Unknown version '{name}'. Choose from: {', '.join(versions)}")

    client = anthropic.Anthropic()
    for name in chosen:
        run_version(client, name, versions[name], questions, note=None)
        print()


if __name__ == "__main__":
    main()
