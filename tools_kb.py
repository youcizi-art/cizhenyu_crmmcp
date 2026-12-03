"""CRM knowledge-base tools — session → /api/admin/kb/*."""

from __future__ import annotations

from typing import Any

from crm_api import CrmClient


def _site_id(args: dict[str, Any]) -> str:
    for key in ("site_id", "siteId", "crm_site_id"):
        v = args.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
    raise ValueError("需要 site_id（CRM 站点 ID）")


def _unwrap(res: Any) -> Any:
    if isinstance(res, dict) and "data" in res:
        return res.get("data")
    return res


def _headers(site_id: str) -> dict[str, str]:
    return {"X-Site-Id": site_id}


def categories_list(client: CrmClient, args: dict[str, Any]) -> dict[str, Any]:
    site_id = _site_id(args)
    res = client.get(
        "/api/admin/kb/categories",
        query={"site_id": site_id},
        headers=_headers(site_id),
    )
    data = _unwrap(res)
    items = data if isinstance(data, list) else []
    return {
        "crmOrigin": client.origin,
        "site_id": site_id,
        "count": len(items),
        "categories": items,
    }


def documents_list(client: CrmClient, args: dict[str, Any]) -> dict[str, Any]:
    site_id = _site_id(args)
    query: dict[str, str] = {"site_id": site_id}
    domain = args.get("domain")
    if isinstance(domain, str) and domain.strip():
        query["domain"] = domain.strip()
    search_q = args.get("search")
    if isinstance(search_q, str) and search_q.strip():
        query["search"] = search_q.strip()
    product_id = args.get("productId") or args.get("product_id")
    if isinstance(product_id, str) and product_id.strip():
        query["productId"] = product_id.strip()
    res = client.get("/api/admin/kb/documents", query=query, headers=_headers(site_id))
    data = _unwrap(res)
    items = data if isinstance(data, list) else []
    return {
        "crmOrigin": client.origin,
        "site_id": site_id,
        "count": len(items),
        "documents": items,
        "filter": {k: v for k, v in query.items() if k != "site_id"},
    }


def documents_get(client: CrmClient, args: dict[str, Any]) -> dict[str, Any]:
    doc_id = args.get("id")
    if not isinstance(doc_id, str) or not doc_id.strip():
        raise ValueError("需要 id")
    site_id = ""
    try:
        site_id = _site_id(args)
    except ValueError:
        pass
    headers = _headers(site_id) if site_id else None
    res = client.get(f"/api/admin/kb/documents/{doc_id.strip()}", headers=headers)
    return {"crmOrigin": client.origin, "document": _unwrap(res)}


def documents_save(client: CrmClient, args: dict[str, Any]) -> dict[str, Any]:
    site_id = _site_id(args)
    title = args.get("title")
    content = args.get("content")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("需要 title")
    if not isinstance(content, str) or not content.strip():
        raise ValueError("需要 content")
    body: dict[str, Any] = {
        "site_id": site_id,
        "title": title.strip(),
        "content": content.strip(),
        "domain": str(args.get("domain") or "product").strip() or "product",
        "lang": str(args.get("lang") or "en").strip() or "en",
    }
    if isinstance(args.get("id"), str) and args["id"].strip():
        body["id"] = args["id"].strip()
    rel = args.get("rel_product_id") or args.get("productId") or args.get("product_id")
    if isinstance(rel, str) and rel.strip():
        body["rel_product_id"] = rel.strip()
    if args.get("tags") is not None:
        body["tags"] = args.get("tags")
    res = client.post("/api/admin/kb/documents", body, headers=_headers(site_id))
    return {"crmOrigin": client.origin, "site_id": site_id, "result": res, "data": _unwrap(res)}


def documents_delete(client: CrmClient, args: dict[str, Any]) -> dict[str, Any]:
    doc_id = args.get("id")
    if not isinstance(doc_id, str) or not doc_id.strip():
        raise ValueError("需要 id")
    site_id = ""
    try:
        site_id = _site_id(args)
    except ValueError:
        pass
    headers = _headers(site_id) if site_id else None
    res = client.delete(f"/api/admin/kb/documents/{doc_id.strip()}", headers=headers)
    return {"crmOrigin": client.origin, "result": res, "data": _unwrap(res)}


def reindex(client: CrmClient, args: dict[str, Any]) -> dict[str, Any]:
    doc_id = args.get("id")
    if not isinstance(doc_id, str) or not doc_id.strip():
        raise ValueError("需要 id")
    site_id = ""
    try:
        site_id = _site_id(args)
    except ValueError:
        pass
    headers = _headers(site_id) if site_id else None
    res = client.post(
        f"/api/admin/kb/documents/{doc_id.strip()}/reindex",
        {},
        headers=headers,
    )
    return {"crmOrigin": client.origin, "result": res, "data": _unwrap(res)}


def search(client: CrmClient, args: dict[str, Any]) -> dict[str, Any]:
    site_id = _site_id(args)
    query = args.get("query")
    if not isinstance(query, str) or not query.strip():
        raise ValueError("需要 query")
    body: dict[str, Any] = {
        "site_id": site_id,
        "query": query.strip(),
        "topK": int(args.get("topK") or args.get("top_k") or 5),
    }
    domain = args.get("domain")
    if isinstance(domain, str) and domain.strip():
        body["domain"] = domain.strip()
    product_id = args.get("productId") or args.get("product_id")
    if isinstance(product_id, str) and product_id.strip():
        body["productId"] = product_id.strip()
    res = client.post("/api/admin/kb/test-query", body, headers=_headers(site_id))
    data = _unwrap(res)
    hits = data if isinstance(data, list) else []
    return {
        "crmOrigin": client.origin,
        "site_id": site_id,
        "query": query.strip(),
        "count": len(hits),
        "hits": hits,
    }


def sync_from_cms(client: CrmClient, args: dict[str, Any]) -> dict[str, Any]:
    site_id = _site_id(args)
    res = client.post(
        "/api/admin/kb/sync-from-cms",
        {"site_id": site_id},
        headers=_headers(site_id),
    )
    return {
        "crmOrigin": client.origin,
        "site_id": site_id,
        "result": res,
        "data": _unwrap(res),
    }


def ask(client: CrmClient, args: dict[str, Any]) -> dict[str, Any]:
    site_id = _site_id(args)
    question = args.get("question") or args.get("query")
    if not isinstance(question, str) or not question.strip():
        raise ValueError("需要 question")
    body: dict[str, Any] = {
        "site_id": site_id,
        "question": question.strip(),
    }
    if isinstance(args.get("lang"), str) and args["lang"].strip():
        body["lang"] = args["lang"].strip()
    history = args.get("history")
    if isinstance(history, list):
        body["history"] = history
    res = client.post("/api/admin/kb/ask", body, headers=_headers(site_id))
    return {
        "crmOrigin": client.origin,
        "site_id": site_id,
        "result": _unwrap(res),
        "raw": res,
    }
