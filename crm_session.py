"""Load Deploy CRM login session (permission follows the logged-in agent account)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def _default_session_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or ""
    if base:
        return Path(base) / "cizhenyu-deploy" / "auth" / "crm"
    return Path.home() / "AppData" / "Local" / "cizhenyu-deploy" / "auth" / "crm"


def session_dir() -> Path:
    env = (
        os.environ.get("CIZHENYU_CRM_SESSION_DIR")
        or os.environ.get("CRM_SESSION_DIR")
        or ""
    ).strip()
    if env:
        return Path(env)
    return _default_session_dir()


def _origin_key(origin: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in origin)


def _normalize_origin(origin: str) -> str:
    s = (origin or "").strip()
    if not s:
        raise ValueError("CRM 地址不能为空")
    if "://" not in s:
        s = f"https://{s}"
    return s.rstrip("/")


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        raw = path.read_text(encoding="utf-8-sig")
        data = json.loads(raw)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError, TypeError):
        return None


def load_active_session(
    fallback_origin: str | None = None,
) -> dict[str, str]:
    """
    Returns {origin, token, username?}.
    Prefers Deploy active.json → matching session file.
    """
    dir_ = session_dir()
    active = _read_json(dir_ / "active.json")
    origin = ""
    if active:
        origin = str(active.get("origin") or "").strip()

    if not origin and fallback_origin:
        origin = _normalize_origin(fallback_origin)

    if origin:
        origin = _normalize_origin(origin)
        session = _read_json(dir_ / f"{_origin_key(origin)}.json")
        if session and str(session.get("token") or "").strip():
            return {
                "origin": _normalize_origin(str(session.get("origin") or origin)),
                "token": str(session.get("token")).strip(),
                "username": str(session.get("username") or (active or {}).get("username") or ""),
            }

    newest: dict[str, Any] | None = None
    newest_at = -1
    if dir_.is_dir():
        for path in dir_.glob("*.json"):
            if path.name == "active.json":
                continue
            data = _read_json(path)
            if not data or not str(data.get("token") or "").strip():
                continue
            saved = int(data.get("savedAt") or data.get("saved_at") or 0)
            if saved >= newest_at:
                newest_at = saved
                newest = data

    if newest:
        return {
            "origin": _normalize_origin(str(newest.get("origin") or "")),
            "token": str(newest.get("token")).strip(),
            "username": str(newest.get("username") or ""),
        }

    hint = str(dir_)
    raise RuntimeError(
        f"未找到 CRM 登录会话。请在 Deploy「运营」登录 CRM 后重试（会话目录：{hint}）"
    )
