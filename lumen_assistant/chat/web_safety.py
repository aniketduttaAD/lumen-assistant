# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""SSRF-safe web fetch and a small search helper.

Callers: plugins/core/tools/web_search.py and fetch_web_page.py.
Reads site_config lumen_search_url, lumen_web_block, lumen_web_allow.
User instruction: Implement the plan as specified.
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urljoin, urlparse

import frappe
import requests
from frappe import _

MAX_BYTES = 1_000_000
MAX_REDIRECTS = 5
TIMEOUT = 10
ALLOWED_TYPES = ("text/html", "application/xhtml+xml", "text/plain", "application/json")


def fetch_page(url: str, offset: int = 0) -> dict:
    problem = refuse_url(url)
    if problem:
        return {"success": False, "error": problem}
    current = url
    for _hop in range(MAX_REDIRECTS + 1):
        problem = refuse_url(current)
        if problem:
            return {"success": False, "error": problem}
        try:
            response = requests.get(
                current,
                timeout=TIMEOUT,
                allow_redirects=False,
                headers={"User-Agent": "LumenAssistant/1.0"},
            )
        except requests.RequestException:
            return {"success": False, "error": _("The page could not be fetched.")}
        if response.is_redirect or response.status_code in (301, 302, 303, 307, 308):
            location = response.headers.get("Location")
            if not location:
                return {"success": False, "error": _("The page redirected without a Location.")}
            current = urljoin(current, location)
            continue
        content_type = (response.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if content_type and content_type not in ALLOWED_TYPES:
            return {"success": False, "error": _("That content type is not fetched.")}
        body = response.content[:MAX_BYTES]
        text = body.decode(response.encoding or "utf-8", errors="replace")
        start = max(0, int(offset or 0))
        sliced = text[start : start + 8000]
        return {
            "success": True,
            "url": current,
            "title": _title(text),
            "content": sliced,
            "truncated": start + 8000 < len(text),
        }
    return {"success": False, "error": _("Too many redirects.")}


def search_web(query: str) -> dict:
    query = (query or "").strip()
    if not query:
        return {"success": False, "error": _("A search query is required.")}
    endpoint = frappe.conf.get("lumen_search_url")
    try:
        if endpoint:
            problem = refuse_url(str(endpoint))
            if problem:
                return {"success": False, "error": problem}
            response = requests.get(endpoint, params={"q": query, "format": "json"}, timeout=TIMEOUT)
            payload = response.json()
            hits = payload.get("results") or payload.get("hits") or []
        else:
            response = requests.get(
                "https://api.duckduckgo.com/",
                params={"q": query, "format": "json", "no_html": 1, "skip_disambig": 1},
                timeout=TIMEOUT,
            )
            payload = response.json()
            hits = []
            if payload.get("AbstractURL"):
                hits.append(
                    {
                        "title": payload.get("Heading") or query,
                        "url": payload.get("AbstractURL"),
                        "content": payload.get("AbstractText") or "",
                    }
                )
            for topic in payload.get("RelatedTopics") or []:
                if isinstance(topic, dict) and topic.get("FirstURL"):
                    hits.append(
                        {
                            "title": topic.get("Text") or topic.get("FirstURL"),
                            "url": topic.get("FirstURL"),
                            "content": topic.get("Text") or "",
                        }
                    )
        cleaned = []
        for hit in hits[:5]:
            url = hit.get("url") or hit.get("href") or ""
            if url and not refuse_url(url):
                cleaned.append(
                    {
                        "title": hit.get("title") or url,
                        "url": url,
                        "content": (hit.get("content") or hit.get("body") or "")[:300],
                    }
                )
        return {"success": True, "results": cleaned}
    except Exception:
        return {"success": False, "error": _("Web search failed.")}


def refuse_url(url: str) -> str | None:
    parsed = urlparse(url or "")
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return _("Only http and https URLs can be fetched.")
    host = parsed.hostname.lower()
    if host in {"localhost", "metadata.google.internal"} or host.endswith(".localhost") or host.endswith(".local"):
        return _("That address cannot be fetched.")
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))
    except socket.gaierror:
        return _("The host could not be resolved.")
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified:
            return _("That address cannot be fetched.")
    blocked = _domain_list("lumen_web_block")
    allowed = _domain_list("lumen_web_allow")
    if any(host == item or host.endswith("." + item) for item in blocked):
        return _("That domain is blocked.")
    if allowed and not any(host == item or host.endswith("." + item) for item in allowed):
        return _("That domain is not on the allow list.")
    return None


def _domain_list(key: str) -> list[str]:
    raw = frappe.conf.get(key) or ""
    if isinstance(raw, (list, tuple)):
        return [str(item).strip().lower() for item in raw if str(item).strip()]
    return [part.strip().lower() for part in str(raw).split(",") if part.strip()]


def _title(html: str) -> str:
    lower = html.lower()
    start = lower.find("<title>")
    end = lower.find("</title>")
    if start == -1 or end == -1 or end <= start:
        return ""
    return html[start + 7 : end].strip()[:200]
