"""CRM tools: whoami, customers, followups, stats."""

from __future__ import annotations

from typing import Any

from crm_api import CrmClient


def whoami(client: CrmClient) -> dict[str, Any]:
    me = client.get("/api/auth/me")
    data = me.get("data") if isinstance(me, dict) else None
    return {
        "ok": True,
        "crmOrigin": client.origin,
        "me": data or me,
        "message": "已使用本机保存的 CRM 登录态；权限跟随当前坐席账号",
    }


def stats(client: CrmClient) -> dict[str, Any]:
    res = client.get("/api/crm/stats")
    return {"crmOrigin": client.origin, "result": res}


def customers_list(client: CrmClient, args: dict[str, Any]) -> dict[str, Any]:
    query: dict[str, str] = {}
    for key in ("search", "stage", "group_id", "owner_id"):
        v = args.get(key)
        if isinstance(v, str) and v.strip():
            query[key] = v.strip()
    res = client.get("/api/crm/customers", query=query or None)
    data = res.get("data") if isinstance(res, dict) else res
    items = data if isinstance(data, list) else []
    return {
        "crmOrigin": client.origin,
        "count": len(items),
        "customers": items,
        "filter": query,
    }


def customer_get(client: CrmClient, args: dict[str, Any]) -> dict[str, Any]:
    cid = args.get("id")
    if not isinstance(cid, str) or not cid.strip():
        raise ValueError("需要 id")
    cid = cid.strip()
    listed = customers_list(client, {})
    for row in listed.get("customers") or []:
        if isinstance(row, dict) and str(row.get("id") or "") == cid:
            return {"crmOrigin": client.origin, "customer": row}
    raise RuntimeError(f"未找到客户 id={cid}")


def customer_create(client: CrmClient, args: dict[str, Any]) -> dict[str, Any]:
    name = args.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("需要 name")
    body: dict[str, Any] = {"name": name.strip()}
    for key in (
        "contact",
        "company",
        "group_id",
        "tag",
        "stage",
        "country",
        "city",
        "ip",
        "source",
        "source_conv_id",
        "remark",
        "owner_id",
        "owner_name",
        "owner_username",
    ):
        if key in args and args[key] is not None:
            body[key] = args[key]
    res = client.post("/api/crm/customers", body)
    return {"crmOrigin": client.origin, "result": res}


def customer_update(client: CrmClient, args: dict[str, Any]) -> dict[str, Any]:
    cid = args.get("id")
    if not isinstance(cid, str) or not cid.strip():
        raise ValueError("需要 id")
    body = {k: v for k, v in args.items() if k not in ("id", "confirm") and v is not None}
    res = client.put(f"/api/crm/customers/{cid.strip()}", body)
    return {"crmOrigin": client.origin, "result": res}


def customer_delete(client: CrmClient, args: dict[str, Any]) -> dict[str, Any]:
    cid = args.get("id")
    if not isinstance(cid, str) or not cid.strip():
        raise ValueError("需要 id")
    res = client.delete(f"/api/crm/customers/{cid.strip()}")
    return {"crmOrigin": client.origin, "result": res}


def followups_list(client: CrmClient, args: dict[str, Any]) -> dict[str, Any]:
    query: dict[str, str] = {}
    cid = args.get("customer_id")
    if isinstance(cid, str) and cid.strip():
        query["customer_id"] = cid.strip()
    cycle = args.get("cycle_number")
    if cycle is not None and str(cycle).strip():
        query["cycle_number"] = str(cycle).strip()
    res = client.get("/api/crm/followups", query=query or None)
    data = res.get("data") if isinstance(res, dict) else res
    items = data if isinstance(data, list) else []
    return {
        "crmOrigin": client.origin,
        "count": len(items),
        "followups": items,
        "filter": query,
    }


def followup_create(client: CrmClient, args: dict[str, Any]) -> dict[str, Any]:
    customer_id = args.get("customer_id")
    content = args.get("content")
    if not isinstance(customer_id, str) or not customer_id.strip():
        raise ValueError("需要 customer_id")
    if not isinstance(content, str) or not content.strip():
        raise ValueError("需要 content")
    body: dict[str, Any] = {
        "customer_id": customer_id.strip(),
        "content": content.strip(),
    }
    if args.get("next_followup_time") is not None:
        body["next_followup_time"] = args.get("next_followup_time")
    if isinstance(args.get("new_stage"), str) and args["new_stage"].strip():
        body["new_stage"] = args["new_stage"].strip()
    res = client.post("/api/crm/followups", body)
    return {"crmOrigin": client.origin, "result": res}


def customer_new_cycle(client: CrmClient, args: dict[str, Any]) -> dict[str, Any]:
    cid = args.get("id")
    if not isinstance(cid, str) or not cid.strip():
        raise ValueError("需要 id")
    res = client.post(f"/api/crm/customers/{cid.strip()}/new-cycle", {})
    return {"crmOrigin": client.origin, "result": res}
