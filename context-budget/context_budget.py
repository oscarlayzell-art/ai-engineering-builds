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
VERSIONS = ("full", "recent", "summary")

SYSTEM_PROMPT = (
    "You are reviewing a customer support chat. "
    "Answer the final question briefly, using only what the chat says."
)

SUMMARY_PROMPT = (
    "You are condensing a customer support chat for a colleague who takes over. "
    "Keep every identifier (order numbers), every commitment made to the customer "
    "(refunds, amounts, dates, times) and anything still unresolved. "
    "Drop greetings and small talk. Plain sentences, 80 words or fewer."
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


def build_messages(version: str, turns: list[dict], question: str,
                   note: str | None = None) -> list[dict]:
    """Build the message list for one version. Never calls the API.

    Order is always: system prompt, note (summary only), turns, question.
    "full" uses every turn; "recent" and "summary" use the last 6.
    """
    if version not in VERSIONS:
        raise ValueError(f"Unknown version {version!r}. Choose from: {', '.join(VERSIONS)}")
    if version == "summary" and not note:
        raise ValueError("The 'summary' version needs a note. Call summarise() first.")

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    if version == "summary":
        messages.append({"role": "system", "content": f"Note of the earlier conversation:\n{note}"})
    kept = turns if version == "full" else turns[-RECENT_TURNS:]
    messages += [{"role": t["role"], "content": t["content"]} for t in kept]
    messages.append({"role": "user", "content": question})
    return messages


def to_api(messages: list[dict]) -> dict:
    """Split the leading system entries into the API's separate `system` field."""
    system_parts = []
    rest = list(messages)
    while rest and rest[0]["role"] == "system":
        system_parts.append(rest.pop(0)["content"])
    return {"system": "\n\n".join(system_parts), "messages": rest}


def ask(client, messages: list[dict]):
    """Send one message list and return the full API response."""
    return client.messages.create(
        model=MODEL,
        max_tokens=1024,
        output_config={"effort": "low"},
        **to_api(messages),
    )


def answer_text(response) -> str:
    """Join the text blocks of a response (skipping any thinking blocks)."""
    return "".join(block.text for block in response.content if block.type == "text")


def transcript(turns: list[dict]) -> str:
    """Turns as plain text, one line each: 'Customer: ...' / 'Agent: ...'."""
    speaker = {"user": "Customer", "assistant": "Agent"}
    return "\n".join(f"{speaker[t['role']]}: {t['content']}" for t in turns)


def summarise(turns: list[dict], client=None):
    """Condense turns into a note of 80 words or fewer, in one call.

    Returns (note, usage) so the caller can report the one-off token cost.
    """
    client = client or anthropic.Anthropic()
    response = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        output_config={"effort": "low"},
        system=SUMMARY_PROMPT,
        messages=[{"role": "user", "content": transcript(turns)}],
    )
    return answer_text(response), response.usage


def is_right(answer: str, expected: str) -> bool:
    """Right if the answer contains the expected text, ignoring case."""
    return expected.lower() in answer.lower()


def run_version(client, version: str, turns: list[dict], questions: list[dict],
                note: str | None = None) -> dict:
    """Ask every question as a separate call. Return average tokens and score."""
    correct = 0
    input_tokens = []
    for q in questions:
        response = ask(client, build_messages(version, turns, q["question"], note))
        right = is_right(answer_text(response), q["answer_contains"])
        correct += right
        input_tokens.append(response.usage.input_tokens)
        print(f"  {version:<8} Q{q['id']}  {'right' if right else 'WRONG'}  "
              f"{response.usage.input_tokens} input tokens")
    # Average = total input tokens across the questions / number of questions.
    average = sum(input_tokens) / len(input_tokens)
    return {"version": version, "average": average, "correct": correct, "asked": len(questions)}


def print_table(results: list[dict]) -> None:
    """One plain-text table: version, average input tokens, correct."""
    print(f"{'Version':<10}{'Input tokens (avg per question)':>34}{'Correct':>10}")
    print("-" * 54)
    for r in results:
        print(f"{r['version']:<10}{r['average']:>34.0f}{r['correct']:>7}/{r['asked']}")


def dry_run(turns: list[dict], question: str) -> None:
    """Print roles and the first 40 characters of each message. Sends nothing."""
    placeholder_note = "(dry run placeholder: no summary was generated)"
    for version in VERSIONS:
        note = placeholder_note if version == "summary" else None
        messages = build_messages(version, turns, question, note)
        print(f"=== {version}: {len(messages)} messages ===")
        for i, m in enumerate(messages, 1):
            print(f"{i:>2}  {m['role']:<9}  {m['content'][:40]!r}")
        print()


def main() -> None:
    turns = load_jsonl(HERE / "chat.jsonl")
    questions = load_jsonl(HERE / "questions.jsonl")
    print(f"Turns: {len(turns)}  Questions: {len(questions)}\n")
    args = sys.argv[1:]

    if args == ["dry"]:
        dry_run(turns, questions[0]["question"])
        return

    check_api_key()
    client = anthropic.Anthropic()

    chosen = args or list(VERSIONS)
    for version in chosen:
        if version not in VERSIONS and version != "note":
            sys.exit(f"Unknown version '{version}'. Choose from: {', '.join(VERSIONS)}")

    # The summary note is made once, before the loop, and reused.
    note = None
    if "summary" in chosen or "note" in chosen:
        note, usage = summarise(turns[:-RECENT_TURNS], client)
        print(f"Summary note ({len(note.split())} words): {note}\n")
        print(f"One-off summary cost: {usage.input_tokens} input tokens, "
              f"{usage.output_tokens} output tokens\n")
        if chosen == ["note"]:
            return

    results = []
    for version in chosen:
        if version in VERSIONS:
            results.append(run_version(client, version, turns, questions, note))
    print()
    print_table(results)


if __name__ == "__main__":
    main()
