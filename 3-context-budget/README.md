# Context budget

Human written: I've learnt different ways to optimise 

Four ways to fit a 24-turn support chat into a model request, compared by tokens, cost
and answers kept.

## The problem

Sending a whole chat history on every request is simple but grows more expensive with
every turn. Cutting it is cheaper but can drop facts the model needs. Which approach keeps
the answers right for the least cost?

| Version | What the model sees |
|---|---|
| full | all 24 turns |
| recent | the last 6 turns |
| summary | a model-written note of turns 1 to 18 (asked for 80 words or fewer), plus the last 6 turns |
| facts | turns 1 to 18 extracted into JSON (`order_id`, `refund`, `delivery_day`), plus the last 6 turns |

Each version is asked the four questions in `questions.jsonl`, one call per question. An
answer is right if it contains the expected text, ignoring case.

The summary note and the facts JSON are each made once, in one extra call, and reused for
all four questions. The facts call uses structured outputs, so the API can only return
JSON in the schema's shape, and the result is then validated by a Pydantic model. Missing
fields, blank values or invalid JSON raise a `ValidationError`.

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
- No argument runs all four versions and prints the table (18 calls, about a fifth of a
  penny on `claude-haiku-5-5`).
- `full`, `recent`, `summary` or `facts` runs one version; `note` prints just the summary note.
- `cache full recent` runs each named version twice with prompt caching on and prints the
  cache figures for every call (8 calls per version).

## What I measured

Token counts are read from the `usage` figures the API returns. Cost uses Haiku 5.5 list
prices: $0.10 per million input tokens, $0.50 per million output tokens. All figures are
from one run of all four versions.

Averages per question:

| Version | Input | Output | Combined | Cost | Correct |
|---|---|---|---|---|---|
| full | 660 | 36 | 696 | $0.0000840 | 4/4 |
| recent | 174 | 136 | 309 | $0.0000852 | 1/4 |
| summary | 420 | 35 | 454 | $0.0000595 | 4/4 |
| facts | 264 | 39 | 304 | $0.0000460 | 4/4 |

One-off calls, paid once per conversation:

| Call | Input | Output | Cost |
|---|---|---|---|
| summary note | 642 | 235 | $0.0001817 |
| facts extraction | 936 | 77 | $0.0001321 |

The extracted facts:

```json
{"order_id": "ORD-4821",
 "refund": "15% refund applied to the order as an apology, reaching the customer's card within 5 working days",
 "delivery_day": "Thursday 26th, between 8am and 12pm"}
```

- **Recent** loses the order number, refund and delivery day, which were each said once,
  early on. It also writes the longest answers explaining that it does not know, so it
  costs slightly more than full while getting 1 in 4 right.
- **Summary** keeps every answer at 71% of full's cost per question.
- **Facts** keeps every answer at 55% of full's cost per question. The JSON is shorter than
  the prose note, and the extraction writes far fewer output tokens (77 against 235), which
  matters because output costs five times as much as input. Its input is higher than the
  summary call's, probably because the API adds the schema to the request.

### When the one-off call pays off

Total cost for a given number of questions (one-off call included):

| Questions | full | summary | facts |
|---|---|---|---|
| 4 (this test) | $0.000336 | $0.000420 | $0.000316 |
| 8 | $0.000672 | $0.000658 | $0.000500 |
| 10 | $0.000840 | $0.000777 | $0.000592 |
| 20 | $0.001680 | $0.001372 | $0.001052 |

- **Summary** breaks even with full at 7.4 questions: cheaper from 8 on.
- **Facts** breaks even at 3.5 questions: already cheaper with the 4 tested.

The longer the chat, the sooner both pay off, because full's cost per question rises with
every turn while the others stay roughly fixed. The note's length changes from run to run,
which moves the break-even point: an earlier run put summary's at 5.9 questions. The script
prints it each time.

### Why facts looks so good here

The facts schema was built from the four check questions. Questions 1 to 3 ask for the order
number, the refund and the delivery day, and those are exactly the three fields extracted.
Question 4 is answered from the last 6 turns. So the schema fits this controlled test
precisely, and facts was always going to keep every answer.

Outside a controlled test, the questions are not known in advance. A real support handover
would need a longer, more complex schema to cover what might be asked: more identifiers,
every commitment, product details, open issues and their status. That would make the
extraction and every question larger and more expensive than measured here. Anything the
schema leaves out is lost entirely. For example, "How wide is the alcove?" has no field, so
facts would fail it, while the free-text summary keeps that detail. Summary is the more
general approach; facts is cheaper only when you know what will be asked.

## Prompt caching

Prompt caching lets the API store the start of a request and reuse it on later requests
that begin with exactly the same content. Cached tokens are read at a tenth of the normal
input price; writing them to the cache the first time costs 1.25 times the normal price.
The cache lasts about 5 minutes.

**What is cached:** everything before the question, meaning the system prompt, the note (if
any) and the chat turns. These are identical for every question, so the cache marker goes on
the last chat turn. The question comes after the marker and is never cached. Putting the
marker on the question would not work: each cache entry would then include that one question,
and the next question could never reuse it.

**Why the order matters:** caching is a prefix match. The API reuses a cached entry only if
the new request is identical from the very first token up to the marker. That is why the
fixed order (system prompt, note, turns, question) matters: everything stable comes first,
and the one part that changes, the question, comes last. If the question came before the
turns, every request would differ from the second message onwards and nothing useful could
be cached.

**What I measured:** each version run twice, four questions per run, caching on. "Written"
and "Read" are the `cache_creation_input_tokens` and `cache_read_input_tokens` usage figures;
"Uncached" is `input_tokens`.

`full`:

| Run | Q | Uncached | Written | Read | Total input |
|---|---|---|---|---|---|
| 1 | 1 | 12 | 646 | 0 | 658 |
| 1 | 2 | 13 | 0 | 646 | 659 |
| 1 | 3 | 17 | 0 | 646 | 663 |
| 1 | 4 | 16 | 0 | 646 | 662 |
| 2 | 1 | 12 | 0 | 646 | 658 |
| 2 | 2 to 4 | 13 to 17 | 0 | 646 | 659 to 663 |

`recent`: zero written and zero read on all eight calls (171 to 176 uncached input tokens each).

- **Full:** the first call writes the 646-token prefix to the cache, and every later call
  reads it, including the first question of the second run. Only the question itself (12 to
  17 tokens) is processed at full price.
- **Recent:** nothing is cached, and that is not a bug. The API only caches a prefix of at
  least a minimum size, 512 tokens for this model according to Anthropic's SDK guidance.
  Recent's prefix is about 160 tokens. Summary's and facts' prefixes (about 400 and 250
  tokens) are also below the minimum, so caching would not help them at this chat length.
  The minimum differs by model; some need 1,024 tokens or more.

Input cost for one run of full's four questions:

| | Input cost | Against no caching |
|---|---|---|
| No caching | $0.0002642 | 100% |
| Caching, first run (one write, three reads) | $0.0001059 | 40% |
| Caching, second run (all reads) | $0.0000316 | 12% |

With caching, full's per-question input cost drops below every other version, while still
sending all 24 turns and getting 4/4. That changes the picture from the earlier comparison:
when the history is long enough to cache, keeping all of it can be cheaper than condensing
it, with no risk of losing a fact. The condensed versions only gain from caching once their
prefix passes the minimum, which a longer chat would reach.

Output tokens are not affected by caching, so they cost the same as before.

## One thing that went wrong

The summary note ignored its 80-word limit, coming back at 94, 107, 104 and 90 words over
four runs. I caught it because the script prints the word count next to the note. Models do
not count words as they write, so a limit in a prompt is a request, not a guarantee; a limit
that matters needs checking in code. Not fixed yet: the next step is to check the count and
send the note back once for a shorter version if it is over. The facts version avoids this
kind of problem by design: the schema and Pydantic check the shape in code rather than
trusting the prompt.
