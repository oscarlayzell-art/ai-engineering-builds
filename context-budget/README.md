# Context budget

How much of a long support chat does a model need to see to answer questions about it?
This project compares three ways of fitting a 24-turn support chat into a model request,
measured by input tokens used and questions answered correctly.

## The problem

A support chat grows with every turn. Sending the whole history on every request is
simple but gets more expensive as the chat grows. Cutting the history is cheaper but can
drop facts the model needs. The question is which approach keeps the answers right for
the fewest tokens.

## The three versions

| Version | What the model sees |
|---|---|
| full | System prompt, all 24 turns, the question |
| recent | System prompt, the last 6 turns, the question |
| summary | System prompt, a note of turns 1 to 18, the last 6 turns, the question |

The note for "summary" is written by the model in one extra call, asked to keep every
identifier, every commitment to the customer and anything unresolved, in 80 words or
fewer. It is made once and reused for all four questions.

Each version is asked four questions (`questions.jsonl`), one call per question. An
answer counts as right if it contains the expected text, ignoring case.

## How to run it

Requires Python 3.11 or newer and an Anthropic API key.

```powershell
cd context-budget
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env      # then put your key in .env
```

```powershell
.venv\Scripts\python.exe context_budget.py          # all three versions and the table (13 calls)
.venv\Scripts\python.exe context_budget.py recent   # one version only (4 calls)
.venv\Scripts\python.exe context_budget.py note     # just the summary note (1 call)
.venv\Scripts\python.exe context_budget.py dry      # show each message list, no calls, no key needed
```

Model: `claude-haiku-5-5` at low effort. A full run costs about a tenth of a penny.

## What I measured

Input tokens come from the `usage` figures the API returns, not from an estimate.

| Version | Input tokens (average per question) | Correct |
|---|---|---|
| full | 660 | 4/4 |
| recent | 174 | 1/4 |
| summary | 414 | 4/4 |

One-off cost of the summary call: 642 input tokens, 229 output tokens.

**Recent** fails questions 1 to 3 (order number, refund, delivery day). Those facts were
stated once, early in the chat, and fall outside the last 6 turns. It passes question 4
only because the monitor arm comes up in turn 23. It did not invent answers: each
failure said the information was not in the chat.

**Summary** keeps every answer, because the note carried the order number, the 15%
refund and the Thursday delivery.

### Tokens are not the same as cost

Per question, summary uses fewer input tokens than full. Counting the summary call, and
that output tokens cost five times as much as input on this model, the picture changes:

| Version | Total for 4 questions | Approximate cost |
|---|---|---|
| full | 2,640 input | $0.00026 |
| summary | 1,654 input + summary call (642 input, 229 output) | $0.00034 |

For this short chat (about 500 tokens of turns), full is the cheapest way to get every
answer right. Summary saves about 246 input tokens per question, so it only breaks even
at around 7 questions per note. It is the better choice when the older part of the chat
is long, or when one note serves many questions.

These figures come from a single run of four questions. The note differs from run to run,
so a different run could drop a fact.

## What went wrong

**The summary note ignored the 80-word limit.** Across three runs it came back at 94, 107
and 104 words, and once used bullet points despite asking for plain sentences. I found it
because the script prints the note's word count next to the note. Models do not count
words as they write, so a limit in the prompt is a request, not a guarantee. A limit that
matters has to be checked in code. Not fixed yet: the plan is to check the count and,
if it is over, send the note back once with its word count and ask for a shorter one.

A smaller issue: the question is sent as the last user message, straight after the
agent's last reply, so the model sometimes answers in the agent's voice ("I said I would
check the clamp depth"). It did not change any scores, so I left the framing alone to
keep the three versions comparable.

## Next steps

- Enforce the 80-word limit with a check and one retry.
- Turn off thinking for the summary call. A 104-word note needs roughly 140 output
  tokens, so thinking probably accounts for much of the 229 (not yet measured).
- Run each version several times and compare averages rather than one run.
- As a separate experiment, ask all four questions in one call, which sends the context
  once instead of four times.
