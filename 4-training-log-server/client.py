"""MCP client: starts server.py, lists its tools and calls both of them.

This is what any AI app does with an MCP server. It launches the server
as a separate process and talks to it over stdin/stdout. It never
imports server.py or runs_lookup.py directly.
"""

import asyncio
import json
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from mcp import Client, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = Path(__file__).parent

# Start the server with the same Python (the venv) running this script.
SERVER = StdioServerParameters(command=sys.executable, args=[str(HERE / "server.py")], cwd=HERE)


# --- Recording the raw MCP messages -------------------------------------
# A transport is just a pair of streams: one the client reads server
# messages from, one it writes its own messages to. These wrappers pass
# every message straight through and keep a copy in a plain list.

def _as_json(item) -> dict:
    """A message as the JSON that actually travels over stdin/stdout."""
    if isinstance(item, Exception):
        return {"transport_error": str(item)}
    return item.message.model_dump(mode="json", by_alias=True, exclude_none=True)


class _RecordingRead:
    """Wraps the stream of messages coming from the server."""

    def __init__(self, inner, log: list):
        self._inner, self._log = inner, log

    async def receive(self):
        item = await self._inner.receive()
        self._log.append({"sender": "server", "json": _as_json(item)})
        return item

    def __aiter__(self):
        return self

    async def __anext__(self):
        item = await self._inner.__anext__()
        self._log.append({"sender": "server", "json": _as_json(item)})
        return item

    async def aclose(self):
        await self._inner.aclose()

    async def __aenter__(self):
        await self._inner.__aenter__()
        return self

    async def __aexit__(self, *exc):
        return await self._inner.__aexit__(*exc)


class _RecordingWrite:
    """Wraps the stream of messages going to the server."""

    def __init__(self, inner, log: list):
        self._inner, self._log = inner, log

    async def send(self, item, /):
        self._log.append({"sender": "client", "json": _as_json(item)})
        await self._inner.send(item)

    async def aclose(self):
        await self._inner.aclose()

    async def __aenter__(self):
        await self._inner.__aenter__()
        return self

    async def __aexit__(self, *exc):
        return await self._inner.__aexit__(*exc)


@asynccontextmanager
async def recording_stdio(log: list):
    """Start the server over stdio, recording every message into log."""
    async with stdio_client(SERVER) as (read, write):
        yield _RecordingRead(read, log), _RecordingWrite(write, log)


def _connection(log: list | None):
    """Plain stdio, or stdio with recording when a log list is given."""
    return SERVER if log is None else recording_stdio(log)


def tool_summary(tool) -> dict:
    """Pull out the parts of a tool listing worth showing."""
    return {
        "name": tool.name,
        "description": tool.description,
        "inputs": tool.input_schema.get("properties", {}),
        "read_only": bool(tool.annotations and tool.annotations.read_only_hint),
    }


def result_summary(result) -> dict:
    """Turn a tool result into ok/data or ok/error."""
    text = result.content[0].text if result.content else ""
    if result.is_error:
        return {"ok": False, "error": text}
    data = result.structured_content
    # A list result is wrapped as {"result": [...]} because structured output must be an object.
    if isinstance(data, dict) and set(data) == {"result"}:
        data = data["result"]
    return {"ok": True, "data": data}


async def list_tools(log: list | None = None) -> list[dict]:
    """Start the server, list its tools, then shut it down.

    Pass a list as log to collect every MCP message exchanged.
    """
    async with Client(_connection(log)) as client:
        listing = await client.list_tools()
    return [tool_summary(t) for t in listing.tools]


async def call_tool(name: str, arguments: dict, log: list | None = None) -> dict:
    """Start the server, call one tool, then shut it down.

    Pass a list as log to collect every MCP message exchanged.
    """
    async with Client(_connection(log)) as client:
        result = await client.call_tool(name, arguments)
    return result_summary(result)


async def main() -> None:
    # One connection for the whole demo: one server process, several requests.
    async with Client(SERVER) as client:
        print("Tools on the server:")
        for tool in (await client.list_tools()).tools:
            info = tool_summary(tool)
            print(f"  {info['name']} (read-only: {info['read_only']})")
            print(f"    {info['description'].splitlines()[0]}")
            print(f"    inputs: {json.dumps(info['inputs'])}")

        calls = [
            ("recent_runs", {"limit": 3}),
            ("week_total", {"week_start": "2026-11-09"}),
            ("week_total", {"week_start": "2026-11-10"}),  # bad input on purpose
        ]
        for name, args in calls:
            outcome = result_summary(await client.call_tool(name, args))
            print(f"\n{name}({args})")
            if outcome["ok"]:
                data = outcome["data"]
                rows = data if isinstance(data, list) else [data]
                for row in rows:
                    print(f"  {row}")
            else:
                print(f"  ERROR: {outcome['error']}")


if __name__ == "__main__":
    asyncio.run(main())
