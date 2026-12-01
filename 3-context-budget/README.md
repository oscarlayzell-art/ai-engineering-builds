# Context budget

Three ways to fit a 24-turn support chat into a model request, compared by input tokens
and answers kept.

## The problem

Sending a whole chat history on every request is simple but grows more expensive with
every turn. Cutting it is cheaper but can drop facts the model needs. Which approach keeps
the answers right for the fewest tokens?

| Version | What the model sees |
|---|---|
| full | all 24 turns |
| recent | the last 6 turns |
| summary | a model-written note of turns 1 to 18 (asked for 80 words or fewer), plus the last 6 turns |

Each version is asked the four questions in `questions.jsonl`, one call per question. An
answer is right if it contains the expected text, ignoring case.

## How to run it

You need Python 3.11 or newer and an Anthropic API key.

```
git clone https://github.com/oscarlayzell-art/ai-engineering-builds.git
cd ai-engineering-builds/3-context-budget
python -m venv .venv
```

Windows (PowerShell):

```
.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
.venv\Scripts\python.exe context_budget.py dry
.venv\Scripts\python.exe context_budget.py
```

macOS / Linux:

```
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
.venv/bin/python context_budget.py dry
.venv/bin/python context_budget.py
```

Put your key in `.env` before the last command. `.env` is ignored by git.

On Windows, clone to a short path (for example `C:\code`). The `anthropic` package has
deeply nested files, and a deep folder can pass Windows' 260-character path limit, which
makes `pip install` fail with "No such file or directory".

- `dry` prints each version's message list without calling the API or needing a key.
- No argument runs all three versions and prints the table (13 calls, about a tenth of a
  penny on `claude-haiku-5-5`).
- `full`, `recent` or `summary` runs one version; `note` prints just the summary note.

## What I measured

Token counts are read from the `usage` figures the API returns. Cost uses Haiku 5.5 list
prices: $0.10 per million input tokens, $0.50 per million output tokens.

Averages per question:

| Version | Input | Output | Combined | Cost | Correct |
|---|---|---|---|---|---|
| full | 660 | 36 | 696 | $0.0000839 | 4/4 |
| recent | 174 | 128 | 302 | $0.0000813 | 1/4 |
| summary | 394 | 32 | 426 | $0.0000553 | 4/4 |

The summary note costs one extra call, paid once: 642 input + 210 output tokens = $0.0001692.

- **Recent** loses the order number, refund and delivery day, which were each said once,
  early on. It also writes the longest answers (128 output tokens on average) explaining
  that it does not know, so it costs almost as much as full while getting 1 in 4 right.
- **Summary** keeps every answer and is the cheapest per question.

### When summary pays off

Summary saves $0.0000286 per question against full, but first pays $0.0001692 for the
note. Break-even is $0.0001692 / $0.0000286 = 5.9 questions.

| Questions | full | summary (note + questions) | Cheaper |
|---|---|---|---|
| 4 (this test) | $0.000336 | $0.000390 | full |
| 6 | $0.000503 | $0.000501 | summary, just |
| 10 | $0.000839 | $0.000722 | summary |

With the four questions tested, full is cheaper overall. From 6 questions per note, summary
is cheaper, and the gap grows with every question. The longer the chat, the sooner this
happens, because full's cost per question rises with every turn while summary's stays
roughly fixed.

These figures are from a single run. The note's length changes from run to run, which moves
the break-even point (the script prints it each time).

## One thing that went wrong

The summary note ignored its 80-word limit, coming back at 94, 107, 104 and 90 words over
four runs. I caught it because the script prints the word count next to the note. Models do not
count words as they write, so a limit in a prompt is a request, not a guarantee; a limit
that matters needs checking in code. Not fixed yet: the next step is to check the count and
send the note back once for a shorter version if it is over.
