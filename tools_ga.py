"""CRM Google Analytics settings tools (account-wide ga_* system settings)."""

from __future__ import annotations

import re
from typing import Any

from crm_api import CrmClient

GA_SETTING_KEYS = (
    "ga_enabled",
    "ga_measurement_id",
    "ga_property_id",
    "ga_report_enabled",
)

_MEASUREMENT_RE = re.compile(r"^G-[A-Z0-9]+$", re.IGNORECASE)

_NEXT = {
    "deploy_crm_login": "未找到或失效 CRM 登录会话。请在 Deploy「运营」登录 CRM 后重试。",
    "deploy_crm_login_as_admin": "当前坐席不是管理员。请用管理员账号在 Deploy 登录 CRM 后再写 GA 设置。",
    "crm_worker_ga_secrets": (
        "CRM Worker 尚未配置报表鉴权（无服务账号且未 OAuth）。"
        "事件上报只需 G- 衡量 ID；若要询盘分析内嵌流量图，请运维配置 Worker Secrets："
        "GA_CLIENT_EMAIL、GA_PRIVATE_KEY，可选 GA4_PROPERTY_ID / GA_MEASUREMENT_ID。"
    ),
    "paste_measurement_id": (
        "缺少 G- 衡量 ID。请在 Google Analytics → 管理 → 数据流中复制测量 ID（G- 开头），"
        "再调用 crm_ga_settings_update。"
    ),
    "deploy_ga_setup": (
        "本机 Google Analytics MCP / ADC 未就绪时，请到 Deploy → Google Analytics 设置"
        "（沿用 Ads / 补授权），与 CRM 写入无关。"
    ),
}


def _api_error_text(exc: BaseException) -> str:
    return str(exc)


def _classify_http_error(exc: BaseException) -> tuple[str | None, str]:
    text = _api_error_text(exc)
    lower = text.lower()
    if "→ 401" in text or "401:" in text or "unauthorized" in lower:
        return "deploy_crm_login", _NEXT["deploy_crm_login"]
    if "→ 403" in text or "403:" in text or "forbidden" in lower or "admin" in lower:
        return "deploy_crm_login_as_admin", _NEXT["deploy_crm_login_as_admin"]
    return None, text


def _flag01(raw: Any, field: str) -> str:
    if isinstance(raw, bool):
        return "1" if raw else "0"
    if isinstance(raw, (int, float)):
        return "1" if raw else "0"
    if isinstance(raw, str):
        v = raw.strip().lower()
        if v in ("1", "true", "yes", "on"):
            return "1"
        if v in ("0", "false", "no", "off"):
            return "0"
    raise ValueError(f"{field} 须为 0/1 或 true/false")


def _normalize_measurement_id(raw: Any) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("ga_measurement_id 不能为空")
    mid = raw.strip().upper()
    if not _MEASUREMENT_RE.match(mid):
        raise ValueError("ga_measurement_id 须为 G- 开头的 GA4 衡量 ID（例如 G-XXXXXXXX）")
    return mid


def _normalize_property_id(raw: Any) -> str:
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        raise ValueError("需要 property_id")
    pid = str(raw).strip().replace("properties/", "")
    if not pid.isdigit():
        raise ValueError("property_id 须为数字（可带 properties/ 前缀）")
    return pid


def _ga_snapshot_from_settings(settings: dict[str, Any], status: dict[str, Any] | None = None) -> dict[str, Any]:
    status = status or {}
    mid = (settings.get("ga_measurement_id") or status.get("measurement_id") or "").strip()
    pid = (
        str(settings.get("ga_property_id") or status.get("property_id") or "")
        .replace("properties/", "")
        .strip()
    )
    enabled = str(settings.get("ga_enabled") or "").strip() == "1" or bool(status.get("event_enabled"))
    report = str(settings.get("ga_report_enabled") or "").strip() == "1" or bool(
        status.get("report_enabled")
    )
    auth_mode = status.get("auth_mode") or "none"
    sa_ready = bool(status.get("service_account_ready"))
    return {
        "enabled": enabled,
        "measurement_id": mid,
        "property_id": pid,
        "report_enabled": report,
        "auth_mode": auth_mode,
        "service_account_ready": sa_ready,
        "oauth_configured": bool(status.get("oauth_configured")),
        "connected": bool(status.get("connected")),
        "email": (status.get("email") or settings.get("ga_connected_email") or "").strip(),
    }


def _next_for_ga(ga: dict[str, Any]) -> str | None:
    if not (ga.get("measurement_id") or "").strip():
        return "paste_measurement_id"
    if ga.get("report_enabled") and ga.get("auth_mode") == "none" and not ga.get("service_account_ready"):
        return "crm_worker_ga_secrets"
    return None


def _fail(next_step: str | None, message: str, **extra: Any) -> dict[str, Any]:
    out: dict[str, Any] = {"ok": False, "message": message, "next_step": next_step}
    if next_step and next_step in _NEXT and message == _NEXT[next_step]:
        pass
    elif next_step and next_step in _NEXT:
        out["hint"] = _NEXT[next_step]
    out.update(extra)
    return out


def _ok(client: CrmClient, ga: dict[str, Any], **extra: Any) -> dict[str, Any]:
    next_step = _next_for_ga(ga)
    out: dict[str, Any] = {
        "ok": True,
        "crmOrigin": client.origin,
        "ga": ga,
        "next_step": next_step,
    }
    if next_step:
        out["hint"] = _NEXT[next_step]
    out.update(extra)
    return out


def settings_get(client: CrmClient) -> dict[str, Any]:
    try:
        res = client.get("/api/admin/settings")
    except RuntimeError as exc:
        step, msg = _classify_http_error(exc)
        return _fail(step, msg, crmOrigin=client.origin)

    data = res.get("data") if isinstance(res, dict) else None
    if not isinstance(data, dict):
        return _fail(None, "settings 响应异常", crmOrigin=client.origin, result=res)

    ga_keys = {k: data.get(k, "") for k in GA_SETTING_KEYS}
    ga_keys["ga_connected_email"] = data.get("ga_connected_email") or ""
    # 脱敏标记是否已配 OAuth 客户端（不回传 secret）
    secret = data.get("ga_oauth_client_secret") or ""
    ga_keys["ga_oauth_client_id"] = data.get("ga_oauth_client_id") or ""
    ga_keys["ga_oauth_client_secret_configured"] = secret == "__configured__" or bool(
        secret and secret != "__configured__"
    )

    status_payload: dict[str, Any] = {}
    try:
        st = client.get("/api/analytics/ga/status")
        if isinstance(st, dict) and isinstance(st.get("data"), dict):
            status_payload = st["data"]
    except RuntimeError:
        pass

    ga = _ga_snapshot_from_settings(ga_keys, status_payload)
    return _ok(client, ga, settings={k: ga_keys[k] for k in GA_SETTING_KEYS})


def ga_status(client: CrmClient, args: dict[str, Any] | None = None) -> dict[str, Any]:
    args = args or {}
    query: dict[str, str] = {}
    site_id = args.get("site_id")
    if isinstance(site_id, str) and site_id.strip():
        query["site_id"] = site_id.strip()

    try:
        res = client.get("/api/analytics/ga/status", query=query or None)
    except RuntimeError as exc:
        step, msg = _classify_http_error(exc)
        return _fail(step, msg, crmOrigin=client.origin)

    data = res.get("data") if isinstance(res, dict) else None
    if not isinstance(data, dict):
        return _fail(None, "ga/status 响应异常", crmOrigin=client.origin, result=res)

    settings_like = {
        "ga_enabled": "1" if data.get("event_enabled") else "0",
        "ga_measurement_id": data.get("measurement_id") or "",
        "ga_property_id": data.get("property_id") or "",
        "ga_report_enabled": "1" if data.get("report_enabled") else "0",
        "ga_connected_email": data.get("email") or "",
    }
    ga = _ga_snapshot_from_settings(settings_like, data)
    return _ok(client, ga, status=data)


def ga_settings_update(client: CrmClient, args: dict[str, Any]) -> dict[str, Any]:
    body: dict[str, str] = {}

    if "ga_enabled" in args and args["ga_enabled"] is not None:
        body["ga_enabled"] = _flag01(args["ga_enabled"], "ga_enabled")
    if "ga_report_enabled" in args and args["ga_report_enabled"] is not None:
        body["ga_report_enabled"] = _flag01(args["ga_report_enabled"], "ga_report_enabled")
    if "ga_measurement_id" in args and args["ga_measurement_id"] is not None:
        mid = str(args["ga_measurement_id"]).strip()
        if mid == "":
            body["ga_measurement_id"] = ""
        else:
            body["ga_measurement_id"] = _normalize_measurement_id(mid)
    if "ga_property_id" in args and args["ga_property_id"] is not None:
        raw = args["ga_property_id"]
        if raw == "" or raw is None:
            body["ga_property_id"] = ""
        else:
            body["ga_property_id"] = _normalize_property_id(raw)

    if not body:
        raise ValueError(
            "请至少提供 ga_enabled / ga_measurement_id / ga_property_id / ga_report_enabled 之一"
        )

    try:
        res = client.post("/api/admin/settings", body)
    except RuntimeError as exc:
        step, msg = _classify_http_error(exc)
        return _fail(step, msg, crmOrigin=client.origin, attempted=body)

    if isinstance(res, dict) and res.get("success") is False:
        return _fail(None, str(res.get("message") or "写入失败"), crmOrigin=client.origin, result=res)

    follow = settings_get(client)
    follow["updated"] = body
    if follow.get("ok"):
        follow["message"] = (
            "已写入全局 GA 设置。挂件配置约 5 分钟内刷新；"
            "可在 Google Analytics 实时报告中验证 chat 事件。"
        )
    return follow


def ga_properties(client: CrmClient) -> dict[str, Any]:
    try:
        res = client.get("/api/analytics/ga/properties")
    except RuntimeError as exc:
        step, msg = _classify_http_error(exc)
        text = _api_error_text(exc)
        if step is None and (
            "service account" in text.lower()
            or "oauth" in text.lower()
            or "client id" in text.lower()
            or "400:" in text
        ):
            return _fail("crm_worker_ga_secrets", _NEXT["crm_worker_ga_secrets"], crmOrigin=client.origin)
        return _fail(step, msg, crmOrigin=client.origin)

    if isinstance(res, dict) and res.get("success") is False:
        msg = str(res.get("message") or "无法列出 GA 属性")
        lower = msg.lower()
        if "secret" in lower or "oauth" in lower or "service account" in lower or "client" in lower:
            return _fail("crm_worker_ga_secrets", msg, crmOrigin=client.origin)
        return _fail(None, msg, crmOrigin=client.origin)

    data = res.get("data") if isinstance(res, dict) else None
    items = data if isinstance(data, list) else []
    return {
        "ok": True,
        "crmOrigin": client.origin,
        "count": len(items),
        "properties": items,
        "next_step": None,
        "hint": "选定 property_id 后调用 crm_ga_bind_property（confirm=true）。"
        "本机 Google Analytics MCP 亦可 get_account_summaries；ADC 不足时去 Deploy → GA 设置。",
    }


def ga_bind_property(client: CrmClient, args: dict[str, Any]) -> dict[str, Any]:
    pid = _normalize_property_id(args.get("property_id"))
    body: dict[str, Any] = {"property_id": pid}
    if "report_enabled" in args and args["report_enabled"] is not None:
        body["report_enabled"] = _flag01(args["report_enabled"], "report_enabled") == "1"

    try:
        res = client.post("/api/analytics/ga/property", body)
    except RuntimeError as exc:
        step, msg = _classify_http_error(exc)
        return _fail(step, msg, crmOrigin=client.origin, attempted=body)

    if isinstance(res, dict) and res.get("success") is False:
        return _fail(None, str(res.get("message") or "绑定失败"), crmOrigin=client.origin, result=res)

    follow = ga_status(client, {})
    follow["bound_property_id"] = pid
    if follow.get("ok"):
        ga = follow.get("ga") or {}
        if ga.get("auth_mode") == "none" and not ga.get("service_account_ready"):
            follow["next_step"] = "crm_worker_ga_secrets"
            follow["hint"] = _NEXT["crm_worker_ga_secrets"]
        follow["message"] = f"已绑定 GA4 媒体资源 {pid}（全账号共享）。"
    return follow
