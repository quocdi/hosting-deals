import io
import json
import socket
import unittest
from email.message import Message
from unittest.mock import MagicMock, patch

from src.http_client import (
    _PinnedHTTPSConnection,
    _public_addresses,
    _public_target,
    _read_bounded,
    http_get,
    http_post,
)


class Response(io.BytesIO):
    def __init__(self, body=b"<rss />", status=200, headers=None):
        super().__init__(body)
        self.status = status
        self.headers = Message()
        for key, value in (headers or {}).items():
            self.headers[key] = value

    def getcode(self):
        return self.status


class HttpClientTests(unittest.TestCase):
    def test_public_url_validation_and_exact_allowlist(self):
        for url in (
            "http://example.com/feed", "https://127.0.0.1/feed", "https://[::1]/feed",
            "https://example.com:8080/feed", "https://user:pass@example.com/feed",
            "https://localhost/feed", "https://service.internal/feed",
            "https://example.com\\@127.0.0.1/feed", "https://example.com/\nfeed",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                _public_target(url)
        self.assertEqual(_public_target("https://example.com/feed?x=1", {"example.com"}), ("example.com", "/feed?x=1"))
        with self.assertRaises(ValueError):
            _public_target("https://example.com.attacker.test/feed", {"example.com"})

    def test_dns_rejects_any_private_or_reserved_address(self):
        for address in ("127.0.0.1", "10.0.0.2", "169.254.169.254", "::1", "224.0.0.1"):
            answers = [
                (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443)),
                (socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 443)),
            ]
            with self.subTest(address=address), patch("src.http_client.socket.getaddrinfo", return_value=answers), self.assertRaises(ValueError):
                _public_addresses("example.com")

    def test_connection_pins_checked_address_and_keeps_tls_hostname(self):
        connection = _PinnedHTTPSConnection("example.com", ["93.184.216.34"], 5)
        context = MagicMock()
        connection._context = context
        raw_socket = MagicMock()
        with patch("src.http_client.socket.create_connection", return_value=raw_socket) as create:
            connection.connect()
        create.assert_called_once_with(("93.184.216.34", 443), 5)
        context.wrap_socket.assert_called_once_with(raw_socket, server_hostname="example.com")

    def test_public_get_never_sends_credentials_and_bounds_content(self):
        connection = MagicMock()
        connection.getresponse.return_value = Response()
        with patch("src.http_client._public_addresses", return_value=["93.184.216.34"]), patch("src.http_client._PinnedHTTPSConnection", return_value=connection):
            response = http_get("https://example.com/feed", public_only=True, headers={"Authorization": "secret", "Cookie": "session=secret"})
        headers = connection.request.call_args.kwargs["headers"]
        self.assertNotIn("Authorization", headers)
        self.assertNotIn("Cookie", headers)
        self.assertEqual(response.text, "<rss />")
        self.assertEqual(headers["Accept-Encoding"], "identity")
        connection.close.assert_called_once()

    def test_redirects_revalidate_private_targets_before_connecting(self):
        connection = MagicMock()
        connection.getresponse.return_value = Response(status=302, headers={"Location": "https://127.0.0.1/admin"})
        with patch("src.http_client._public_addresses", return_value=["93.184.216.34"]), patch("src.http_client._PinnedHTTPSConnection", return_value=connection) as factory:
            with self.assertRaises(ValueError):
                http_get("https://example.com/feed", public_only=True)
        self.assertEqual(factory.call_count, 1)

    def test_same_host_redirect_is_supported(self):
        first, second = MagicMock(), MagicMock()
        first.getresponse.return_value = Response(status=301, headers={"Location": "/feed/"})
        second.getresponse.return_value = Response()
        with patch("src.http_client._public_addresses", return_value=["93.184.216.34"]), patch("src.http_client._PinnedHTTPSConnection", side_effect=[first, second]):
            result = http_get("https://example.com/feed", public_only=True)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(second.request.call_args.args[:2], ("GET", "/feed/"))

    def test_body_limit_is_enforced_with_or_without_content_length(self):
        for headers in ({}, {"Content-Length": "6"}):
            with self.subTest(headers=headers), self.assertRaises(RuntimeError):
                _read_bounded(Response(b"123456", headers=headers), 5)
        self.assertEqual(_read_bounded(Response(b"12345"), 5), b"12345")

    def test_authenticated_json_post_contract_unchanged(self):
        with patch("src.http_client.urlopen", return_value=Response(b'{"ok":true}', headers={"Content-Type": "application/json; charset=utf-8"})) as open_url:
            result = http_post("https://api.example.com/chat", headers={"Authorization": "Bearer configured-token"}, json_body={"message": "Xin chào"})
        request = open_url.call_args.args[0]
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.get_header("Authorization"), "Bearer configured-token")
        self.assertEqual(json.loads(request.data), {"message": "Xin chào"})
        self.assertTrue(result.json()["ok"])


if __name__ == "__main__":
    unittest.main()
