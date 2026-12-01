"""Compare ways of fitting a long support chat into a model request."""

import json
import os
import sys
from pathlib import Path

import anthropic
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, field_validator

HERE = Path(__file__).parent
MODEL = "claude-haiku-5-5"
RECENT_TURNS = 6
# Claude Haiku 5.5 list prices, US dollars per million tokens.
PRICE_IN = 0.10
PRICE_OUT = 0.50
VERSIONS = ("full", "recent", "summary", "facts")
# Versions that put condensed earlier context after the system prompt, and its label.
CONTEXT_LABELS = {
    "summary": "Note of the earlier conversation:",
    "facts": "Facts from the earlier conversation (JSON):",
}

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

FACTS_PROMPT = (
    "Extract facts from this customer support chat. "
    "order_id: the order number exactly as written. "
    "refund: the refund promised to the customer, including the amount. "
    "delivery_day: the day delivery is currently booked for, with date and time if given."
)


class Facts(BaseModel):
    """The facts extracted from the older turns. Bad output raises ValidationError."""

    model_config = ConfigDict(extra="forbid")  # no unexpected fields

    order_id: str
    refund: str
    delivery_day: str

    @field_validator("order_id", "refund", "delivery_day")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value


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

    Order is always: system prompt, note, turns, question.
    The note is the summary text ("summary") or the facts JSON ("facts").
    "full" uses every turn; the other versions use the last 6.
    """
    if version not in VERSIONS:
        raise ValueError(f"Unknown version {version!r}. Choose from: {', '.join(VERSIONS)}")
    if version in CONTEXT_LABELS and not note:
        raise ValueError(f"The {version!r} version needs a note. "
                         "Call summarise() or extract_facts() first.")

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    if version in CONTEXT_LABELS:
        messages.append({"role": "system", "content": f"{CONTEXT_LABELS[version]}\n{note}"})
    kept = turns if version == "full" else turns[-RECENT_TURNS:]
    messages += [{"role": t["role"], "content": t["content"]} for t in kept]
    messages.append({"role": "user", "content": question})
    return messages


def to_api(messages: list[dict], cache: bool = False) -> dict:
    """Split the leading system entries into the API's separate `system` field.

    With cache=True, mark the end of the stable prefix for prompt caching.
    The prefix is everything before the question: system prompt, note, turns.
    So the marker goes on the message just before the question, not on the
    question itself, which changes on every call.
    """
    system_parts = []
    rest = [dict(m) for m in messages]
    while rest and rest[0]["role"] == "system":
        system_parts.append(rest.pop(0)["content"])
    if cache and len(rest) >= 2:
        last_turn = rest[-2]
        last_turn["content"] = [{"type": "text", "text": last_turn["content"],
                                 "cache_control": {"type": "ephemeral"}}]
    return {"system": "\n\n".join(system_parts), "messages": rest}


def ask(client, messages: list[dict], cache: bool = False):
    """Send one message list and return the full API response."""
    return client.messages.create(
        model=MODEL,
        max_tokens=1024,
        output_config={"effort": "low"},
        **to_api(messages, cache),
    )


def run_cached(client, version: str, turns: list[dict], questions: list[dict],
               note: str | None = None, runs: int = 2) -> None:
    """Run one version several times with caching on; print cache figures per call.

    Total input = input_tokens (uncached) + cache_creation (written) + cache_read.
    """
    print(f"=== {version}, caching on, {runs} runs ===")
    print(f"{'Run':<5}{'Q':<4}{'Uncached':>10}{'Written':>10}{'Read':>8}{'Total in':>10}")
    for run in range(1, runs + 1):
        for q in questions:
            u = ask(client, build_messages(version, turns, q["question"], note), cache=True).usage
            written = u.cache_creation_input_tokens or 0
            read = u.cache_read_input_tokens or 0
            print(f"{run:<5}{q['id']:<4}{u.input_tokens:>10}{written:>10}{read:>8}"
                  f"{u.input_tokens + written + read:>10}")
    print()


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


def extract_facts(turns: list[dict], client=None):
    """Extract order_id, refund and delivery_day as JSON, in one call.

    The API is given the Facts schema, so it can only return that shape.
    Pydantic then validates it: bad output raises pydantic.ValidationError.
    Returns (facts, usage).
    """
    client = client or anthropic.Anthropic()
    schema = Facts.model_json_schema()
    response = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        output_config={"effort": "low",
                       "format": {"type": "json_schema", "schema": schema}},
        system=FACTS_PROMPT,
        messages=[{"role": "user", "content": transcript(turns)}],
    )
    facts = Facts.model_validate_json(answer_text(response))
    return facts, response.usage


def is_right(answer: str, expected: str) -> bool:
    """Right if the answer contains the expected text, ignoring case."""
    return expected.lower() in answer.lower()


def run_version(client, version: str, turns: list[dict], questions: list[dict],
                note: str | None = None) -> dict:
    """Ask every question as a separate call. Return average tokens, cost and score."""
    correct = 0
    input_tokens = []
    output_tokens = []
    for q in questions:
        response = ask(client, build_messages(version, turns, q["question"], note))
        right = is_right(answer_text(response), q["answer_contains"])
        correct += right
        input_tokens.append(response.usage.input_tokens)
        output_tokens.append(response.usage.output_tokens)
        print(f"  {version:<8} Q{q['id']}  {'right' if right else 'WRONG'}  "
              f"{response.usage.input_tokens} in, {response.usage.output_tokens} out")
    # Average = total tokens across the questions / number of questions.
    avg_in = sum(input_tokens) / len(input_tokens)
    avg_out = sum(output_tokens) / len(output_tokens)
    return {"version": version, "avg_in": avg_in, "avg_out": avg_out,
            "cost": cost(avg_in, avg_out), "correct": correct, "asked": len(questions)}


def cost(input_tokens: float, output_tokens: float) -> float:
    """Dollar cost of a number of input and output tokens."""
    return (input_tokens * PRICE_IN + output_tokens * PRICE_OUT) / 1_000_000


def print_table(results: list[dict]) -> None:
    """One plain-text table of averages per question."""
    print("Averages per question:")
    print(f"{'Version':<10}{'Input':>8}{'Output':>8}{'Combined':>10}{'Cost ($)':>12}{'Correct':>9}")
    print("-" * 57)
    for r in results:
        print(f"{r['version']:<10}{r['avg_in']:>8.0f}{r['avg_out']:>8.0f}"
              f"{r['avg_in'] + r['avg_out']:>10.0f}{r['cost']:>12.7f}"
              f"{r['correct']:>6}/{r['asked']}")


def print_break_even(results: list[dict], one_off: dict[str, float]) -> None:
    """For each version with a one-off call, how many questions before it beats full."""
    by_name = {r["version"]: r for r in results}
    if "full" not in by_name:
        return
    for version, extra in one_off.items():
        if version not in by_name:
            continue
        saving = by_name["full"]["cost"] - by_name[version]["cost"]
        print(f"\n{version}: saves ${saving:.7f} per question against full, "
              f"after a one-off ${extra:.7f}.")
        if saving <= 0:
            print(f"  {version} never breaks even against full at these figures.")
            continue
        break_even = extra / saving
        print(f"  Break-even: {break_even:.1f} questions. "
              f"From {int(break_even) + 1} questions on, {version} is cheaper overall.")


def dry_run(turns: list[dict], question: str) -> None:
    """Print roles and the first 40 characters of each message. Sends nothing."""
    for version in VERSIONS:
        note = None
        if version in CONTEXT_LABELS:
            note = f"(dry run placeholder: no {version} call was made)"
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

    # "cache full recent" runs those versions twice each with prompt caching on.
    caching = bool(args) and args[0] == "cache"
    if caching:
        args = args[1:] or ["full"]

    chosen = args or list(VERSIONS)
    for version in chosen:
        if version not in VERSIONS and version != "note":
            sys.exit(f"Unknown version '{version}'. Choose from: {', '.join(VERSIONS)}")

    # Notes are made once, before the loop, and reused for every question.
    older = turns[:-RECENT_TURNS]
    notes = {}
    one_off = {}
    if "summary" in chosen or "note" in chosen:
        note, usage = summarise(older, client)
        notes["summary"] = note
        one_off["summary"] = cost(usage.input_tokens, usage.output_tokens)
        print(f"Summary note ({len(note.split())} words): {note}")
        print(f"One-off summary cost: {usage.input_tokens} input + "
              f"{usage.output_tokens} output tokens = ${one_off['summary']:.7f}\n")
    if "facts" in chosen:
        facts, usage = extract_facts(older, client)
        notes["facts"] = facts.model_dump_json()
        one_off["facts"] = cost(usage.input_tokens, usage.output_tokens)
        print(f"Facts: {notes['facts']}")
        print(f"One-off facts cost: {usage.input_tokens} input + "
              f"{usage.output_tokens} output tokens = ${one_off['facts']:.7f}\n")
    if chosen == ["note"]:
        return

    if caching:
        for version in chosen:
            run_cached(client, version, turns, questions, notes.get(version))
        return

    results = []
    for version in chosen:
        if version in VERSIONS:
            results.append(run_version(client, version, turns, questions, notes.get(version)))
    print()
    print_table(results)
    print_break_even(results, one_off)

if __name__ == "__main__":
    main()
