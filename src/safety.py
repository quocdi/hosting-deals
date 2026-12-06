"""Validation shared by the importer, stored content, and static publisher."""
from __future__ import annotations

import html
import ipaddress
import re
import socket
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

PLACEHOLDERS = ("THAY_MA_CUA_BAN", "YOUR_AFFILIATE", "YOUR_ID", "REPLACE_ME")


def safe_url(value: str) -> str:
    value = str(value or "").strip()
    if not value or any(ord(c) < 33 for c in value) or "\\" in value:
        return ""
    try:
        parts = urlsplit(value)
        host = parts.hostname or ""
        if parts.scheme not in {"https", "http"} or not host or parts.username or parts.password:
            return ""
        expected_port = 443 if parts.scheme == "https" else 80
        if parts.port not in {None, expected_port} or "." not in host or not re.fullmatch(r"[A-Za-z0-9.-]+", host):
            return ""
        if host.lower().endswith((".local", ".internal", ".localhost", ".test", ".invalid")):
            return ""
        try:
            ipaddress.ip_address(host)
        except ValueError:
            pass
        else:
            return ""
        try:
            socket.inet_aton(host)
        except OSError:
            pass
        else:
            return ""
        return value
    except (ValueError, TypeError):
        return ""


def affiliate_ready(value: str) -> bool:
    return bool(safe_url(value)) and not any(x in value.upper() for x in PLACEHOLDERS)


def outbound_url(affiliate: str, source: str = "") -> str:
    if affiliate_ready(affiliate):
        return affiliate
    return safe_url(source) or "#"


def canonical_url(value: str) -> str:
    if not safe_url(value):
        return ""
    parts = urlsplit(value)
    host = (parts.hostname or "").lower().removeprefix("www.")
    query = sorted((k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
                   if not k.lower().startswith("utm_") and k.lower() not in {"fbclid", "gclid", "msclkid"})
    return urlunsplit((parts.scheme.lower(), host, parts.path.rstrip("/") or "/", urlencode(query), ""))


def parse_date(value: str) -> datetime | None:
    try:
        dt = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    except (ValueError, TypeError):
        return None


def safe_color(value: str) -> str:
    return value if re.fullmatch(r"#[0-9a-fA-F]{6}", value or "") else "#2563eb"


def json_script(value: str) -> str:
    return value.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


class _BodySanitizer(HTMLParser):
    allowed = {"p", "br", "hr", "h2", "h3", "h4", "strong", "b", "em", "i", "ul", "ol", "li", "blockquote", "code", "pre", "a", "table", "thead", "tbody", "tr", "th", "td"}
    blocked = {"script", "style", "iframe", "object", "embed", "svg", "math", "template"}

    def __init__(self, allow_links: bool = True) -> None:
        super().__init__(convert_charrefs=True)
        self.allow_links = allow_links
        self.result: list[str] = []
        self.suppressed: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.blocked:
            self.suppressed.append(tag)
            return
        if self.suppressed or tag not in self.allowed:
            return
        attr = ""
        if tag == "a" and self.allow_links:
            url = safe_url(dict(attrs).get("href") or "")
            if url:
                attr = f' href="{html.escape(url, quote=True)}" rel="nofollow noopener"'
        self.result.append(f"<{tag}{attr}>")

    def handle_endtag(self, tag: str) -> None:
        if self.suppressed:
            if tag == self.suppressed[-1]:
                self.suppressed.pop()
            return
        if tag in self.allowed and tag not in {"br", "hr"}:
            self.result.append(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        if not self.suppressed:
            self.result.append(html.escape(data, quote=False))


def sanitize_html(value: str, *, allow_links: bool = True) -> str:
    parser = _BodySanitizer(allow_links)
    parser.feed(str(value or ""))
    parser.close()
    return "".join(parser.result)
