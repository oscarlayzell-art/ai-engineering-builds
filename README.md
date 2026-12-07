# AI engineering builds

Build quests from Python Concepts, one folder per quest.

| Quest | What it is | What it proves | Measured result |
|---|---|---|---|
| [training-log-server](4-training-log-server/) | A runner's training log (CSV loaded into SQLite) exposed as an MCP server with two read-only tools, plus a test client, a Streamlit page showing the raw MCP messages, and a connection to an AI app | An AI app can read your data through MCP without being able to change it: the database is opened read-only, every query uses placeholders, and bad input gets a message the model can act on | Claude Code (Haiku) called `week_total` and answered 59.5 km over 6 runs, matching the hand-checked total, in 3 turns for $0.0025; all 20 bad and hostile inputs (including SQL injection attempts) refused with the table unchanged; edge-case testing found and fixed one crash |
| [context-budget](3-context-budget/) | Four ways to fit a support chat into a model request: full history, last 6 turns, summary note plus last 6, extracted JSON facts plus last 6 | Context can be cut without losing answers, but only if the facts are kept; a one-off condensing call only pays off past a break-even point | Full 4/4, recent 1/4, summary 4/4 at 71% of full's cost per question (cheaper overall from 8 questions), facts 4/4 at 55% (from 4); facts' schema was built from the test questions, so real use would need a larger one. With prompt caching, full's input cost fell to 40% on the first run and 12% on a repeat; the shorter versions were below the 512-token caching minimum |
