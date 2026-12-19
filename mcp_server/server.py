"""Support Desk MCP server (bite S5).

The B3 toolbox, exposed once over the agreed plug: any compliant MCP
host (Claude Code, a teammate's agent, our own) connects and uses the
same tools, with the same contracts and the same agent-readable errors.
Nothing is rewritten per consumer — each tool below wraps the B3 tool
function unchanged, and its description comes from that tool's
contract.json, so the contract stays the single source of truth.

Sentinel rule: the plug carries tools, not trust. Permission decisions
live outside the agent runtime:
- every request must carry the bearer token (checked below, in code);
- issue_refund can only preview or create a PENDING action at the
  approval gate — this server has no path that executes a refund.

Live at https://support-desk-bobbyasher-personals-projects.vercel.app/mcp
(deployed Dec 19, 2026; get_order_status proved the route first, then
the rest of the toolbox joined).
"""

import importlib.util
import json
import os
import sys
from pathlib import Path

from fastmcp import FastMCP
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

ROOT = Path(__file__).resolve().parent.parent  # support-desk/
sys.path.insert(0, str(ROOT / "tools"))  # store.py, sandbox.py


def _load_tool(folder: str):
    """Import tools/<folder>/tool.py by path (every folder's module is
    named tool.py, so a plain import would collide)."""
    spec = importlib.util.spec_from_file_location(
        f"support_desk_tool_{folder}", ROOT / "tools" / folder / "tool.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    contract = json.loads(
        (ROOT / "tools" / folder / "contract.json").read_text(encoding="utf-8")
    )
    return getattr(module, folder), contract


_get_order_status, _c_order = _load_tool("get_order_status")
_search_help_center, _c_search = _load_tool("search_help_center")
_create_draft_reply, _c_draft = _load_tool("create_draft_reply")
_issue_refund, _c_refund = _load_tool("issue_refund")

mcp = FastMCP("support-desk")


@mcp.tool(description=_c_order["description"])
def get_order_status(order_id: str) -> str:
    """Contract: tools/get_order_status/contract.json."""
    return _get_order_status(order_id)


@mcp.tool(description=_c_search["description"])
def search_help_center(query: str) -> str:
    """Contract: tools/search_help_center/contract.json."""
    return _search_help_center(query)


@mcp.tool(description=_c_draft["description"])
def create_draft_reply(
    ticket_ref: str, draft_text: str, revision_of: str | None = None
) -> str:
    """Contract: tools/create_draft_reply/contract.json. Saves a draft
    for human approval; never sends anything to the customer."""
    return _create_draft_reply(ticket_ref, draft_text, revision_of)


@mcp.tool(
    description=_c_refund["description"]
    + " Over MCP this tool can only preview or create a pending action"
    " at the human approval gate; it can never execute a refund."
)
def issue_refund(order_id: str, reason: str, preview: bool = False) -> str:
    """Contract: tools/issue_refund/contract.json. Pending-only: the
    refund executes only after a human approves, outside this server."""
    return _issue_refund(order_id, reason, preview)


@mcp.resource("support-desk://tool-index")
def tool_index() -> str:
    """Progressive discovery (S5): the cheap index a connecting agent
    reads first — name + one line per tool (~79 tokens) instead of
    every full contract (~829). Load a tool's full contract only when
    the job needs it. Measured Dec 19, 2026: index + one loaded
    contract = ~219 tokens/call, a 74% saving vs the full catalog.
    Inside our own graph, scoped desks already beat this (research
    carries one contract, ~140) — discovery pays for foreign
    consumers who don't know the toolbox yet."""
    lines = []
    for contract in (_c_order, _c_search, _c_draft, _c_refund):
        first_sentence = contract["description"].split(".")[0] + "."
        lines.append(f"- {contract['name']}: {first_sentence}")
    return "Support Desk tools (load full contracts on demand):\n" + "\n".join(lines)


class BearerTokenMiddleware(BaseHTTPMiddleware):
    """The plug is not open to the internet (Sentinel): when
    SUPPORT_DESK_MCP_TOKEN is set (it is, on Vercel), every request
    must carry it as a bearer token. Who may connect is decided here,
    in code outside the agent runtime — never in a prompt."""

    async def dispatch(self, request, call_next):
        token = os.environ.get("SUPPORT_DESK_MCP_TOKEN")
        if token and request.headers.get("authorization") != f"Bearer {token}":
            return JSONResponse(
                {"error": "unauthorized: bearer token required"}, status_code=401
            )
        return await call_next(request)


# ASGI app for the Vercel Python function. Stateless HTTP: each request
# stands alone, which is what serverless invocations require. The path
# matches the function route: vercel.json rewrites the public /mcp to
# /api/mcp, and the ASGI app sees the rewritten path.
app = mcp.http_app(path="/api/mcp", stateless_http=True)
app.add_middleware(BearerTokenMiddleware)
