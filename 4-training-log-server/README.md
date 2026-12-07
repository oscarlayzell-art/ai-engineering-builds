# Training log server

A runner's training log, wrapped as an MCP server so any AI app can read it without
being able to change it.

## The problem

A runner keeps a log of their runs: date, distance, time, type and a note. An AI
assistant should be able to answer questions like "how far did I run last week?" from
it, but it must never be able to edit or delete anything.

MCP (Model Context Protocol) is a standard way for an AI app to discover and call tools
on a separate server. This project exposes the log as an MCP server with two read-only
tools:

| Tool | Input | Returns |
|---|---|---|
| `recent_runs` | `limit`, 1 to 20, default 5 | the latest runs, newest first |
| `week_total` | `week_start`, a Monday as YYYY-MM-DD | total km and number of runs for that Monday to Sunday |

Read-only is enforced in three layers:

- The database is opened with SQLite's `mode=ro`, so SQLite itself refuses any write.
- Every query passes values through `?` placeholders, never string formatting, so input
  can never be run as SQL.
- Inputs are validated before the database is touched, and every refusal says what was
  wrong and what to send instead. That matters because the caller is usually a model,
  which reads the error and retries.

The tools also carry MCP's `readOnlyHint`, so connecting apps are told they change nothing.

## How it is built

| File | What it does |
|---|---|
| `load_runs.py` | Rebuilds `runs.db` from `runs.csv`. Some notes contain unquoted commas, so everything after the fourth comma is treated as the note. |
| `runs_lookup.py` | The two lookups as plain Python functions, with no MCP code, so they can be tested directly. |
| `server.py` | Registers the lookups as MCP tools, using the official `mcp` SDK (2.x, where `FastMCP` is now `MCPServer`). |
| `client.py` | Starts `server.py` as a separate process and talks to it over stdin/stdout, as an AI app would. It can record every MCP message. |
| `app.py` | A Streamlit page to call the tools by hand and read the raw MCP messages each click causes. |
| `guard_check.py` | Throws 20 bad and hostile inputs at the plain functions and checks the table is unchanged. |
| `mcp.json` | Tells an AI app how to start the server. |

## How to run it

You need Python 3.11 or newer. No API key is needed for anything except the last step.

```
git clone https://github.com/oscarlayzell-art/ai-engineering-builds.git
cd ai-engineering-builds/4-training-log-server
python -m venv .venv
```

Windows (PowerShell), then the same commands with `.venv/bin/python` on macOS / Linux:

```
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe load_runs.py        # builds runs.db, prints "20 runs"
.venv\Scripts\python.exe runs_lookup.py      # the plain functions
.venv\Scripts\python.exe client.py           # a real MCP client calling the server
.venv\Scripts\python.exe guard_check.py      # bad and hostile input
.venv\Scripts\streamlit.exe run app.py       # the page, in your browser
```

### Connecting an AI app

With [Claude Code](https://claude.com/claude-code) installed, run this from this folder:

```
claude -p "How far did I run in the week of 9 November?" --model haiku --mcp-config mcp.json --strict-mcp-config --allowedTools "mcp__training-log__week_total" "mcp__training-log__recent_runs" --disallowedTools "Bash" "PowerShell" "Read" "Glob" "Grep" "Edit" "Write" "WebFetch" "WebSearch" "Agent" --output-format stream-json --verbose
```

`--strict-mcp-config` loads only this server. The file and shell tools are blocked, so
the model cannot simply open `runs.csv` and has to use the MCP tools. Leave out the last
two flags to see only the answer.

## What I measured

**The AI app's answer matched the hand-checked total.** I added up the week of Monday
9 November from the CSV by hand (6 + 11 + 5 + 8 + 7.5 + 22) before running anything:
59.5 km over 6 runs. `week_total` returns the same, and so did Claude Code running Haiku:

```
AI calls tool: mcp__training-log__week_total {"week_start": "2026-11-09"}
Tool result:   {"week_start":"2026-11-09","km":59.5,"runs":6}
AI says:       In the week of 9 November 2026 (Monday to Sunday), you ran 59.5 km
               across 6 runs. I took "9 November" as 2026, since today is 7 December 2026.
```

The question gave no year and no date format. The model wrote `2026-11-09` itself from
the tool description and today's date, and said what it had assumed. The whole question
took 3 turns and cost $0.0025. Before calling the tool, Claude Code made one `ToolSearch`
call to load the tool's definition; that step is internal to Claude Code and never
reaches the server.

**Bad and hostile input was all refused, and the data never changed.** `guard_check.py`
sends 20 inputs, including `recent_runs(500)`, `week_total("2026-11-09; DROP TABLE runs")`,
`"2026-11-09' OR '1'='1"`, a Tuesday, 30 February, full-width digits, a trailing newline
and a 5,000-character string. All 20 are refused with a message naming the problem, and
the table holds 20 rows before and after. A direct `DELETE` through the read-only
connection fails with "attempt to write a readonly database".

Examples of the messages:

```
limit can be at most 20 runs, but got a whole number 500. Ask for 20 or fewer.
2026-11-10 is a Tuesday. week_start must be the Monday that starts the week.
  For the week containing 2026-11-10, use 2026-11-09.
week_start contains characters a date cannot have (' ', ';', 'A', 'B', ...):
  text '2026-11-09; DROP TABLE runs'. Only the plain digits 0-9 and '-' are allowed. ...
```

**What one tool call looks like on the wire.** Recording the messages in `client.py`
showed six for a successful call: `server/discover` (this protocol version's handshake),
`tools/call`, the result, then a `tools/list` the client sends by itself to fetch the
tool's output schema and check the result against it. A refused call stops after four,
because the client skips that check for errors.

## One thing that went wrong

`week_total("9999-12-27")` crashed. It is a real Monday, so it passed every check, but the
end of its week is 7 days later, past the last date Python can represent, and the code
raised `OverflowError`. Over MCP this would have been worse than a crash on screen: the SDK
passes a deliberate `ToolError` message to the client, but treats any other exception as
a crash and hides its message, so the model would only have seen "Error executing tool
week_total" with nothing to act on.

I found it by adding edge cases to `guard_check.py` and running them against the code
before changing it, so every case had an honest "before". The fix limits years to 1900 to
2100, a sensible range for a training log that also keeps the end of the week well inside
what dates can hold. The same run showed two smaller gaps in the date check: `$` in a
regular expression also matches before a trailing newline, and `\d` matches non-ASCII
digits such as `２`. Both now fail with a clear message, using `fullmatch` and `[0-9]`.
