#!/usr/bin/env python3
"""CRM MCP launcher — runs mcp_server.py (tool logic lives in this repo)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    here = Path(__file__).resolve().parent
    server = here / "mcp_server.py"
    if not server.is_file():
        print(f"crmmcp: missing {server}", file=sys.stderr)
        return 3

    origin = (
        os.environ.get("CRM_ORIGIN")
        or os.environ.get("CIZHENYU_CRM_ORIGIN")
        or ""
    ).strip()
    env = os.environ.copy()
    if origin:
        env.setdefault("CRM_ORIGIN", origin)
        env.setdefault("CIZHENYU_CRM_ORIGIN", origin)
    env.setdefault("PYTHONUTF8", "1")

    return subprocess.call([sys.executable, str(server)], env=env, cwd=str(here))


if __name__ == "__main__":
    raise SystemExit(main())
