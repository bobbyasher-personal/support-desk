"""Vercel Python function entry: the Support Desk MCP server (S5).

Vercel serves the ASGI `app` defined here; vercel.json rewrites /mcp
to this function and bundles tools/ + mcp_server/ into it.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp_server.server import app  # noqa: E402,F401
