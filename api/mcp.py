"""Vercel Python function entry: Support Desk MCP server (S5) plus
the S8 console backend API.

Vercel serves the ASGI `app` defined here; vercel.json rewrites /mcp
to this function and bundles tools/ + mcp_server/ into it. The
console paths (/api/console/*) dispatch to mcp_server/console_api.py — same
bearer token, same gate code, same Neon store. (One Python function
catches every path in this project, so dispatch lives here.)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mcp_server.server import app as _mcp_app  # noqa: E402
from mcp_server import console_api as _console  # noqa: E402
from slack import handlers as _slack  # noqa: E402


async def app(scope, receive, send):
    if scope.get("type") == "http" and scope.get("path", "").startswith("/api/console"):
        await _console.app(scope, receive, send)
    elif scope.get("type") == "http" and scope.get("path", "").startswith("/api/slack"):
        await _slack.app(scope, receive, send)
    else:
        await _mcp_app(scope, receive, send)
