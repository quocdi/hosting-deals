from __future__ import annotations

import json as json_lib
import http.client
import ipaddress
import socket
import ssl
from dataclasses import dataclass
from typing import Any, Dict, Optional, Set
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen

MAX_FEED_BYTES = 2 * 1024 * 1024
MAX_RESPONSE_BYTES = 16 * 1024 * 1024


def _read_bounded(response: Any, max_bytes: int) -> bytes:
    if max_bytes <= 0:
        raise ValueError("max_bytes must be positive")
    length = response.headers.get("Content-Length", "")
    if str(length).isdigit() and int(length) > max_bytes:
        raise RuntimeError("HTTP response exceeds size limit")
    raw = response.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise RuntimeError("HTTP response exceeds size limit")
    return raw


def _public_target(url: str, allowed_hosts: Optional[Set[str]] = None) -> tuple[str, str]:
    """Validate a feed URL; credentials and non-standard ports are never fetched."""
    if any(ord(char) < 33 or ord(char) == 127 for char in url) or "\\" in url:
        raise ValueError("Invalid public feed URL")
    parsed = urlsplit(url)
    if parsed.scheme.lower() != "https" or not parsed.hostname:
        raise ValueError("Public feeds must use HTTPS")
    if parsed.username is not None or parsed.password is not None or parsed.port not in (None, 443):
        raise ValueError("Feed credentials and non-standard ports are not allowed")
    host = parsed.hostname.encode("idna").decode("ascii").lower().rstrip(".")
    if not host or "." not in host or any(c in host for c in ("%", "[", "]")):
        raise ValueError("Invalid public feed host")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ValueError("IP-literal feed URLs are not allowed")
    if host.endswith((".localhost", ".local", ".internal")):
        raise ValueError("Private feed hosts are not allowed")
    if allowed_hosts is not None and host not in {h.lower().rstrip(".") for h in allowed_hosts}:
        raise ValueError("Feed host is not allowlisted")
    target = parsed.path or "/"
    if parsed.query:
        target += "?" + parsed.query
    return host, target


def _public_addresses(host: str) -> list[str]:
    addresses = list(dict.fromkeys(item[4][0] for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)))
    parsed = [ipaddress.ip_address(address) for address in addresses]
    if not addresses or any(not address.is_global or address.is_multicast or address.is_reserved for address in parsed):
        raise ValueError("Feed DNS must resolve only to public addresses")
    return addresses


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    """Connect to validated addresses without a second hostname DNS lookup."""

    def __init__(self, host: str, addresses: list[str], timeout: int) -> None:
        super().__init__(host, timeout=timeout, context=ssl.create_default_context())
        self.addresses = addresses

    def connect(self) -> None:
        last_error: Optional[Exception] = None
        for address in self.addresses:
            sock = None
            try:
                sock = socket.create_connection((address, 443), self.timeout)
                self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
                return
            except (OSError, ssl.SSLError) as exc:
                last_error = exc
                if sock is not None:
                    sock.close()
        raise OSError("Unable to connect to public feed host") from last_error


def _public_get(
    url: str,
    *,
    headers: Optional[Dict[str, str]],
    timeout: int,
    max_bytes: int,
    allowed_hosts: Optional[Set[str]],
) -> "HttpResponse":
    """Bounded anonymous feed fetch; revalidate and pin DNS on every redirect."""
    request_headers = {
        "User-Agent": "HostingDealsBot/1.1 (+https://vpspromos.com/)",
        "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.5",
        "Accept-Encoding": "identity",
    }
    for key, value in (headers or {}).items():
        if key.lower() in {"accept", "user-agent", "if-none-match", "if-modified-since"}:
            request_headers[key] = value
    for redirect_count in range(4):
        host, target = _public_target(url, allowed_hosts)
        conn = _PinnedHTTPSConnection(host, _public_addresses(host), timeout)
        try:
            conn.request("GET", target, headers=request_headers)
            response = conn.getresponse()
            if response.status in (301, 302, 303, 307, 308):
                location = response.headers.get("Location")
                if not location or redirect_count == 3:
                    raise RuntimeError("Invalid or excessive feed redirects")
                url = urljoin(url, location)
                continue
            if response.headers.get("Content-Encoding", "identity").lower() not in ("", "identity"):
                raise RuntimeError("Compressed feed response refused; server must honor identity encoding")
            raw = _read_bounded(response, max_bytes)
            charset = response.headers.get_content_charset() or "utf-8"
            return HttpResponse(response.status, raw.decode(charset, errors="replace"), dict(response.headers.items()))
        finally:
            conn.close()
    raise RuntimeError("Excessive feed redirects")


@dataclass
class HttpResponse:
    status_code: int
    text: str
    headers: Dict[str, str]

    def json(self) -> Any:
        return json_lib.loads(self.text)

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}: {self.text[:300]}")


def _request(
    method: str,
    url: str,
    *,
    params: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
    data: Optional[Dict[str, Any] | bytes | str] = None,
    json_body: Optional[Any] = None,
    timeout: int = 20,
    max_bytes: int = MAX_RESPONSE_BYTES,
) -> HttpResponse:
    final_url = url
    if params:
        clean = {k: v for k, v in params.items() if v is not None}
        if clean:
            sep = "&" if "?" in final_url else "?"
            final_url = f"{final_url}{sep}{urlencode(clean)}"

    req_headers: Dict[str, str] = {
        "User-Agent": "Mozilla/5.0 (compatible; HostingDealsBot/1.0)"
    }
    if headers:
        req_headers.update(headers)

    body_bytes: Optional[bytes] = None
    if json_body is not None:
        body_bytes = json_lib.dumps(json_body, ensure_ascii=False).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json; charset=utf-8")
    elif isinstance(data, dict):
        body_bytes = urlencode(data).encode("utf-8")
        req_headers.setdefault(
            "Content-Type", "application/x-www-form-urlencoded; charset=utf-8"
        )
    elif isinstance(data, str):
        body_bytes = data.encode("utf-8")
    elif isinstance(data, bytes):
        body_bytes = data

    req = Request(final_url, data=body_bytes, headers=req_headers, method=method.upper())
    try:
        with urlopen(req, timeout=timeout) as resp:
            raw = _read_bounded(resp, max_bytes)
            charset = resp.headers.get_content_charset() or "utf-8"
            return HttpResponse(
                status_code=resp.getcode(),
                text=raw.decode(charset, errors="replace"),
                headers=dict(resp.headers.items()),
            )
    except HTTPError as err:
        raw = _read_bounded(err, max_bytes) if err.fp else b""
        return HttpResponse(
            status_code=err.code,
            text=raw.decode("utf-8", errors="replace"),
            headers=dict(err.headers.items()) if err.headers else {},
        )
    except URLError as err:
        raise RuntimeError(f"Lỗi kết nối tới {urlsplit(url).hostname}: {err.reason}") from err


def http_get(
    url: str,
    *,
    params: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
    timeout: int = 20,
    public_only: bool = False,
    max_bytes: int = MAX_FEED_BYTES,
    allowed_hosts: Optional[Set[str]] = None,
) -> HttpResponse:
    if public_only:
        if params:
            clean = {key: val for key, val in params.items() if val is not None}
            if clean:
                url += ("&" if "?" in url else "?") + urlencode(clean)
        return _public_get(url, headers=headers, timeout=timeout, max_bytes=max_bytes, allowed_hosts=allowed_hosts)
    return _request("GET", url, params=params, headers=headers, timeout=timeout, max_bytes=max_bytes)


def http_post(
    url: str,
    *,
    params: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
    data: Optional[Dict[str, Any] | bytes | str] = None,
    json_body: Optional[Any] = None,
    timeout: int = 25,
) -> HttpResponse:
    return _request(
        "POST",
        url,
        params=params,
        headers=headers,
        data=data,
        json_body=json_body,
        timeout=timeout,
    )
