#!/usr/bin/env python3
"""Cizhenyu CRM MCP — stdio newline-delimited JSON-RPC (MCP standard).

Auth: Deploy CRM login session (CIZHENYU_CRM_SESSION_DIR / app data auth/crm).
Deploy only injects origin/session path; all CRM tools live here.
"""

from __future__ import annotations

import json
import os
import sys
import traceback
from typing import Any

import tools_crm
import tools_ga
import tools_kb
from crm_api import CrmClient

SERVER_NAME = "cizhenyu-crm"
SERVER_VERSION = "0.3.0"
SUPPORTED_PROTOCOLS = ("2026-07-28", "2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
DEFAULT_PROTOCOL = "2025-06-18"
MAX_OUTPUT_CHARS = 80_000

_CONFIRM = {"type": "boolean", "description": "Must be true after user approval"}

INSTRUCTIONS = (
    "Cizhenyu CRM MCP：使用 Deploy 本机已登录的 CRM 坐席会话调用 CRM API。"
    "写操作必须 confirm=true；删除客户与写入 GA 设置需要管理员角色。"
    "知识库工具（crm_kb_*）权限完全跟随当前 CRM 登录账号，MCP/工作台不做额外拦权；需传 site_id。"
    "GA 为全账号一套（ga_measurement_id / ga_property_id）；写前先 crm_ga_status。"
    "挂件事件上报只需启用 + G- 衡量 ID；询盘内嵌报表需 Worker 服务账号 Secrets。"
    "本机 Google Analytics MCP / ADC 不足时提示用户去 Deploy → Google Analytics 设置，不必打开 CRM 后台设置页。"
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "crm_whoami",
        "description": "Check whether the local CRM login session works",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "crm_stats",
        "description": "CRM dashboard stats",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "crm_customers_list",
        "description": "List CRM customers (optional search/stage/group_id/owner_id)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "search": {"type": "string"},
                "stage": {"type": "string"},
                "group_id": {"type": "string"},
                "owner_id": {"type": "string"},
            },
        },
    },
    {
        "name": "crm_customer_get",
        "description": "Get one customer by id",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "string"}},
            "required": ["id"],
        },
    },
    {
        "name": "crm_customer_create",
        "description": "Create a CRM customer (confirm=true required)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "contact": {"type": "string"},
                "company": {"type": "string"},
                "group_id": {"type": "string"},
                "tag": {"type": "string"},
                "stage": {"type": "string"},
                "country": {"type": "string"},
                "city": {"type": "string"},
                "source": {"type": "string"},
                "remark": {"type": "string"},
                "confirm": _CONFIRM,
            },
            "required": ["name", "confirm"],
        },
    },
    {
        "name": "crm_customer_update",
        "description": "Update a CRM customer (confirm=true required)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "name": {"type": "string"},
                "contact": {"type": "string"},
                "company": {"type": "string"},
                "stage": {"type": "string"},
                "tag": {"type": "string"},
                "remark": {"type": "string"},
                "confirm": _CONFIRM,
            },
            "required": ["id", "confirm"],
        },
    },
    {
        "name": "crm_customer_delete",
        "description": "Delete a CRM customer (admin only; confirm=true required)",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "string"}, "confirm": _CONFIRM},
            "required": ["id", "confirm"],
        },
    },
    {
        "name": "crm_followups_list",
        "description": "List follow-ups (optional customer_id / cycle_number)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string"},
                "cycle_number": {"type": "number"},
            },
        },
    },
    {
        "name": "crm_followup_create",
        "description": "Create a follow-up note (confirm=true required)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string"},
                "content": {"type": "string"},
                "next_followup_time": {"type": "number"},
                "new_stage": {"type": "string"},
                "confirm": _CONFIRM,
            },
            "required": ["customer_id", "content", "confirm"],
        },
    },
    {
        "name": "crm_customer_new_cycle",
        "description": "Start a new follow-up cycle for a customer (confirm=true required)",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "string"}, "confirm": _CONFIRM},
            "required": ["id", "confirm"],
        },
    },
    {
        "name": "crm_settings_get",
        "description": "Read CRM system settings snapshot focused on account-wide Google Analytics (ga_*) keys",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "crm_ga_status",
        "description": "GA status: measurement/property/auth_mode. Account-wide by default; optional site_id for merged view",
        "inputSchema": {
            "type": "object",
            "properties": {
                "site_id": {
                    "type": "string",
                    "description": "Optional site id; omit to read global GA settings",
                }
            },
        },
    },
    {
        "name": "crm_ga_settings_update",
        "description": "Update account-wide GA settings (admin). Whitelist: ga_enabled, ga_measurement_id, ga_property_id, ga_report_enabled. confirm=true required",
        "inputSchema": {
            "type": "object",
            "properties": {
                "ga_enabled": {
                    "type": "string",
                    "description": "Enable widget gtag chat events: 0/1 or true/false",
                },
                "ga_measurement_id": {
                    "type": "string",
                    "description": "GA4 Measurement ID starting with G-",
                },
                "ga_property_id": {
                    "type": "string",
                    "description": "GA4 property id (digits or properties/123)",
                },
                "ga_report_enabled": {
                    "type": "string",
                    "description": "Allow Inquiry analytics to pull GA reports: 0/1 or true/false",
                },
                "confirm": _CONFIRM,
            },
            "required": ["confirm"],
        },
    },
    {
        "name": "crm_ga_properties",
        "description": "List GA4 properties via CRM Worker auth (admin). Needs Worker SA secrets or CRM OAuth; else returns next_step crm_worker_ga_secrets",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "crm_ga_bind_property",
        "description": "Bind account-wide GA4 property_id for Inquiry analytics (admin; confirm=true)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "property_id": {"type": "string"},
                "report_enabled": {
                    "type": "string",
                    "description": "0/1 or true/false; API defaults to enabled when omitted",
                },
                "confirm": _CONFIRM,
            },
            "required": ["property_id", "confirm"],
        },
    },
    {
        "name": "crm_kb_categories_list",
        "description": "List CRM knowledge-base categories for a site",
        "inputSchema": {
            "type": "object",
            "properties": {"site_id": {"type": "string", "description": "CRM site id"}},
            "required": ["site_id"],
        },
    },
    {
        "name": "crm_kb_documents_list",
        "description": "List CRM knowledge documents (optional domain/search/productId)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "site_id": {"type": "string"},
                "domain": {"type": "string"},
                "search": {"type": "string"},
                "productId": {"type": "string"},
            },
            "required": ["site_id"],
        },
    },
    {
        "name": "crm_kb_documents_get",
        "description": "Get one CRM knowledge document by id",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "string"}, "site_id": {"type": "string"}},
            "required": ["id"],
        },
    },
    {
        "name": "crm_kb_documents_save",
        "description": "Create or update a CRM knowledge document and trigger indexing (confirm=true). Permission follows CRM login.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "site_id": {"type": "string"},
                "id": {"type": "string", "description": "Omit to create"},
                "title": {"type": "string"},
                "content": {"type": "string"},
                "domain": {"type": "string", "description": "e.g. product / policy"},
                "lang": {"type": "string"},
                "rel_product_id": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}},
                "confirm": _CONFIRM,
            },
            "required": ["site_id", "title", "content", "confirm"],
        },
    },
    {
        "name": "crm_kb_documents_delete",
        "description": "Delete a CRM knowledge document and vectors (confirm=true)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "site_id": {"type": "string"},
                "confirm": _CONFIRM,
            },
            "required": ["id", "confirm"],
        },
    },
    {
        "name": "crm_kb_reindex",
        "description": "Re-index one CRM knowledge document (confirm=true)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "site_id": {"type": "string"},
                "confirm": _CONFIRM,
            },
            "required": ["id", "confirm"],
        },
    },
    {
        "name": "crm_kb_search",
        "description": "Semantic search over CRM knowledge chunks for a site",
        "inputSchema": {
            "type": "object",
            "properties": {
                "site_id": {"type": "string"},
                "query": {"type": "string"},
                "domain": {"type": "string"},
                "productId": {"type": "string"},
                "topK": {"type": "number"},
            },
            "required": ["site_id", "query"],
        },
    },
    {
        "name": "crm_kb_ask",
        "description": "RAG Q&A against CRM knowledge base for a site",
        "inputSchema": {
            "type": "object",
            "properties": {
                "site_id": {"type": "string"},
                "question": {"type": "string"},
                "lang": {"type": "string"},
                "history": {"type": "array"},
            },
            "required": ["site_id", "question"],
        },
    },
    {
        "name": "crm_kb_sync_from_cms",
        "description": "Import CMS products/articles into CRM knowledge base for a site (confirm=true)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "site_id": {"type": "string"},
                "confirm": _CONFIRM,
            },
            "required": ["site_id", "confirm"],
        },
    },
]


def _require_confirm(args: dict[str, Any], action: str) -> None:
    if args.get("confirm") is True:
        return
    raise PermissionError(
        f"已拒绝执行「{action}」。请先向用户展示将写入/删除的内容，获得明确同意后，以 confirm=true 再次调用。"
    )


def _client(fallback_origin: str | None = None) -> CrmClient:
    return CrmClient.from_active(fallback_origin)


def call_tool(name: str, args: dict[str, Any]) -> Any:
    fallback = (os.environ.get("CRM_ORIGIN") or os.environ.get("CIZHENYU_CRM_ORIGIN") or "").strip()

    if name == "crm_whoami":
        return tools_crm.whoami(_client(fallback))
    if name == "crm_stats":
        return tools_crm.stats(_client(fallback))
    if name == "crm_customers_list":
        return tools_crm.customers_list(_client(fallback), args)
    if name == "crm_customer_get":
        return tools_crm.customer_get(_client(fallback), args)
    if name == "crm_customer_create":
        _require_confirm(args, "创建客户")
        return tools_crm.customer_create(_client(fallback), args)
    if name == "crm_customer_update":
        _require_confirm(args, "更新客户")
        return tools_crm.customer_update(_client(fallback), args)
    if name == "crm_customer_delete":
        _require_confirm(args, "删除客户")
        return tools_crm.customer_delete(_client(fallback), args)
    if name == "crm_followups_list":
        return tools_crm.followups_list(_client(fallback), args)
    if name == "crm_followup_create":
        _require_confirm(args, "创建跟进")
        return tools_crm.followup_create(_client(fallback), args)
    if name == "crm_customer_new_cycle":
        _require_confirm(args, "开启新跟进周期")
        return tools_crm.customer_new_cycle(_client(fallback), args)
    if name == "crm_settings_get":
        return tools_ga.settings_get(_client(fallback))
    if name == "crm_ga_status":
        return tools_ga.ga_status(_client(fallback), args)
    if name == "crm_ga_settings_update":
        _require_confirm(args, "更新 GA 设置")
        return tools_ga.ga_settings_update(_client(fallback), args)
    if name == "crm_ga_properties":
        return tools_ga.ga_properties(_client(fallback))
    if name == "crm_ga_bind_property":
        _require_confirm(args, "绑定 GA4 媒体资源")
        return tools_ga.ga_bind_property(_client(fallback), args)
    if name == "crm_kb_categories_list":
        return tools_kb.categories_list(_client(fallback), args)
    if name == "crm_kb_documents_list":
        return tools_kb.documents_list(_client(fallback), args)
    if name == "crm_kb_documents_get":
        return tools_kb.documents_get(_client(fallback), args)
    if name == "crm_kb_documents_save":
        _require_confirm(args, "保存知识库文档")
        return tools_kb.documents_save(_client(fallback), args)
    if name == "crm_kb_documents_delete":
        _require_confirm(args, "删除知识库文档")
        return tools_kb.documents_delete(_client(fallback), args)
    if name == "crm_kb_reindex":
        _require_confirm(args, "重索引知识库文档")
        return tools_kb.reindex(_client(fallback), args)
    if name == "crm_kb_search":
        return tools_kb.search(_client(fallback), args)
    if name == "crm_kb_ask":
        return tools_kb.ask(_client(fallback), args)
    if name == "crm_kb_sync_from_cms":
        _require_confirm(args, "从 CMS 同步知识库")
        return tools_kb.sync_from_cms(_client(fallback), args)

    raise KeyError(name)


def _truncate(payload: Any) -> str:
    text = json.dumps(payload, ensure_ascii=False, default=str)
    if len(text) <= MAX_OUTPUT_CHARS:
        return text
    return text[: MAX_OUTPUT_CHARS - 80] + f"…(truncated, {len(text)} chars)"


def _result(request_id: Any, result: Any) -> None:
    print(json.dumps({"jsonrpc": "2.0", "id": request_id, "result": result}, ensure_ascii=False), flush=True)


def _error(request_id: Any, code: int, message: str, data: Any = None) -> None:
    err: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    print(json.dumps({"jsonrpc": "2.0", "id": request_id, "error": err}, ensure_ascii=False), flush=True)


def handle(request: dict[str, Any]) -> None:
    method = request.get("method", "")
    request_id = request.get("id")
    params = request.get("params") or {}

    if method == "initialize":
        requested = params.get("protocolVersion")
        protocol = requested if requested in SUPPORTED_PROTOCOLS else DEFAULT_PROTOCOL
        _result(
            request_id,
            {
                "protocolVersion": protocol,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                "instructions": INSTRUCTIONS,
            },
        )
        return

    if method in ("notifications/initialized", "notifications/cancelled", "initialized"):
        return

    if method == "ping":
        _result(request_id, {})
        return

    if method == "tools/list":
        _result(request_id, {"tools": TOOLS})
        return

    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            arguments = {}
        try:
            payload = call_tool(str(name), arguments)
            _result(
                request_id,
                {"content": [{"type": "text", "text": _truncate(payload)}], "isError": False},
            )
        except KeyError:
            _error(request_id, -32602, f"unknown tool: {name}", {"available": [t["name"] for t in TOOLS]})
        except (ValueError, PermissionError, RuntimeError) as exc:
            _result(
                request_id,
                {
                    "content": [{"type": "text", "text": json.dumps({"error": str(exc)}, ensure_ascii=False)}],
                    "isError": True,
                },
            )
        except Exception as exc:  # noqa: BLE001
            print(f"[{SERVER_NAME}] tool {name} failed: {exc}", file=sys.stderr)
            traceback.print_exc(file=sys.stderr)
            _result(
                request_id,
                {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                {"error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False
                            ),
                        }
                    ],
                    "isError": True,
                },
            )
        return

    if method == "resources/list":
        _result(request_id, {"resources": []})
        return

    if request_id is None:
        return

    _error(request_id, -32601, f"method not found: {method}")


def main() -> int:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass

    print(f"[{SERVER_NAME}] ready (stdio NDJSON)", file=sys.stderr)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except ValueError as exc:
            _error(None, -32700, f"parse error: {exc}")
            continue
        if not isinstance(request, dict):
            _error(None, -32600, "request must be a JSON object")
            continue
        try:
            handle(request)
        except Exception as exc:  # pragma: no cover
            print(f"[{SERVER_NAME}] handler crashed: {exc}", file=sys.stderr)
            traceback.print_exc(file=sys.stderr)
            if request.get("id") is not None:
                _error(request.get("id"), -32603, f"internal error: {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
