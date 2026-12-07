"""Streamlit page for trying the MCP tools by hand.

Every button goes through client.py, so each click starts the real MCP
server and calls it over stdio, exactly like client.py does. The right
column shows the raw MCP messages from your last click.
Run with: .venv/Scripts/streamlit run app.py
"""

import asyncio
import json
from datetime import date

import streamlit as st

import client

st.set_page_config(page_title="Training log MCP server", layout="wide")
st.title("Training log MCP server")
st.caption("Each request starts server.py and talks to it over MCP. The server is read-only.")

if "messages" not in st.session_state:
    st.session_state.messages = []      # raw MCP messages from the last click
    st.session_state.last_action = None


def run(action: str, coro_fn, *args):
    """Run one client call, recording its MCP messages for the messages panel."""
    log = []
    result = asyncio.run(coro_fn(*args, log=log))
    st.session_state.messages = log
    st.session_state.last_action = action
    return result


def show(outcome: dict) -> None:
    """Show a tool result, or its error message in red."""
    if not outcome["ok"]:
        st.error(outcome["error"])
    elif isinstance(outcome["data"], list):
        st.dataframe(outcome["data"], width="stretch")
    else:
        st.json(outcome["data"])


# --- The raw messages panel --------------------------------------------

def message_label(msg: dict, methods_by_id: dict) -> str:
    """A short heading for one raw JSON-RPC message: direction, id, method."""
    body = msg["json"]
    arrow = "client -> server" if msg["sender"] == "client" else "server -> client"
    if "transport_error" in body:
        return f"{arrow} | transport error"
    if "method" in body:
        if "id" in body:
            methods_by_id[body["id"]] = body["method"]
            return f"{arrow} | request #{body['id']} | {body['method']}"
        return f"{arrow} | notification | {body['method']}"
    method = methods_by_id.get(body.get("id"), "?")
    if "error" in body:
        status = "protocol error"
    elif body.get("result", {}).get("isError"):
        status = "tool error"
    else:
        status = "result"
    return f"{arrow} | response #{body.get('id')} | {method} | {status}"


def messages_panel() -> None:
    """Every MCP message from the last click, each expandable to its full JSON."""
    st.header("MCP messages")
    messages = st.session_state.messages
    if not messages:
        st.info("Click any button on the left to see the messages it causes.")
        return
    st.caption(f"Your last click: {st.session_state.last_action}. {len(messages)} messages over stdin/stdout.")
    methods_by_id: dict = {}
    for msg in messages:
        with st.expander(message_label(msg, methods_by_id)):
            # st.code keeps long lines on one line with a sideways scrollbar.
            st.code(json.dumps(msg["json"], indent=2), language="json", wrap_lines=False)


# --- Page layout: controls on the left, the messages on the right ----------

controls, raw = st.columns([3, 2], gap="large")

with controls:
    st.header("Tools on the server")
    if st.button("List tools"):
        for tool in run("List tools", client.list_tools):
            badge = "read-only" if tool["read_only"] else "CAN WRITE"
            with st.expander(f"{tool['name']} ({badge})", expanded=True):
                st.write(tool["description"])
                st.json(tool["inputs"])

    left, right = st.columns(2)

    with left:
        st.subheader("recent_runs")
        # Deliberately allows 0 to 25 so you can watch the server refuse bad values.
        limit = st.number_input("limit (server accepts 1 to 20)", min_value=0, max_value=25, value=5, step=1)
        if st.button("Call recent_runs"):
            args = {"limit": int(limit)}
            show(run(f"recent_runs {args}", client.call_tool, "recent_runs", args))

    with right:
        st.subheader("week_total")
        week_start = st.text_input("week_start (a Monday, YYYY-MM-DD)", value="2026-11-09")
        if week_start:
            try:
                st.caption(f"That is a {date.fromisoformat(week_start):%A}.")
            except ValueError:
                st.caption("Not a YYYY-MM-DD date yet.")
        if st.button("Call week_total"):
            args = {"week_start": week_start}
            outcome = run(f"week_total {args}", client.call_tool, "week_total", args)
            if outcome["ok"]:
                a, b = st.columns(2)
                a.metric("Distance", f"{outcome['data']['km']} km")
                b.metric("Runs", outcome["data"]["runs"])
            else:
                show(outcome)

# Drawn last so it shows the messages from the click that just happened.
with raw:
    messages_panel()
