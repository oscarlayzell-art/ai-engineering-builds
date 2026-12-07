"""MCP server exposing the training log as two read-only tools.

The lookups live in runs_lookup.py as plain functions. This file only
registers them with the server and translates their errors.
"""

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from typing_extensions import TypedDict  # pydantic needs this version before 3.12

import runs_lookup


# These describe the shape of each result, so the SDK can publish an
# output schema and clients know which fields to expect.
class Run(TypedDict):
    date: str
    km: float
    minutes: int
    type: str
    note: str


class WeekTotal(TypedDict):
    week_start: str
    km: float
    runs: int


server = MCPServer(
    name="training-log",
    instructions="Read-only access to a runner's training log. Distances are in km.",
)

# Tells clients these tools never change anything.
READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True)


@server.tool(annotations=READ_ONLY)
def recent_runs(limit: int = runs_lookup.DEFAULT_LIMIT) -> list[Run]:
    """Return the latest runs, newest first. limit is 1 to 20, default 5.

    Each run has date (YYYY-MM-DD), km, minutes, type and note.
    """
    # A plain ValueError would be treated as a crash and its message hidden
    # from the client. ToolError means "bad input, show the message".
    try:
        return runs_lookup.recent_runs(limit)
    except ValueError as err:
        raise ToolError(str(err)) from err


@server.tool(annotations=READ_ONLY)
def week_total(week_start: str) -> WeekTotal:
    """Return total km and number of runs for one week.

    week_start must be a Monday as YYYY-MM-DD. The week runs Monday to Sunday.
    """
    try:
        return runs_lookup.week_total(week_start)
    except ValueError as err:
        raise ToolError(str(err)) from err


if __name__ == "__main__":
    # stdio: the client starts this script and talks to it over stdin/stdout.
    server.run("stdio")
