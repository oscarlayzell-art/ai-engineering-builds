# Training log server

I am building a small Python project to learn. Work in small steps and explain each one briefly.

Goal: expose a running log (runs.csv, loaded into SQLite) as an MCP server with two read-only tools, and call it from an MCP client script.

Tools: recent_runs(limit) returns the latest runs, newest first, limit default 5 and capped at 20.
week_total(week_start) takes a Monday as YYYY-MM-DD and returns the distance in km and number of runs for that week.

Constraints: use the official MCP Python SDK (the mcp package). Write each lookup as a plain function first, then register it as a tool.
Open the database read-only. Use query placeholders, never string formatting. Return a clear message for bad input.

Start with step 1 only: a virtual environment, the mcp package, and a script that loads runs.csv into runs.db and prints how many runs it holds.
