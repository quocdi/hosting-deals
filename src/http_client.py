from __future__ import annotations

import json as json_lib
from dataclasses import dataclass
from typing import Any, Dict, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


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
            raw = resp.read()
            charset = resp.headers.get_content_charset() or "utf-8"
            return HttpResponse(
                status_code=resp.getcode(),
                text=raw.decode(charset, errors="replace"),
                headers=dict(resp.headers.items()),
            )
    except HTTPError as err:
        raw = err.read() if err.fp else b""
        return HttpResponse(
            status_code=err.code,
            text=raw.decode("utf-8", errors="replace"),
            headers=dict(err.headers.items()) if err.headers else {},
        )
    except URLError as err:
        raise RuntimeError(f"Lỗi kết nối tới {url}: {err.reason}") from err


def http_get(
    url: str,
    *,
    params: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
    timeout: int = 20,
) -> HttpResponse:
    return _request("GET", url, params=params, headers=headers, timeout=timeout)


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
