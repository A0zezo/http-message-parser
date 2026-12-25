"""Parse raw HTTP/1.1 request and response bytes, including chunked bodies.

Header names are lowercased and repeated names are joined with commas, which is what the spec allows
and what every server does. Bodies are taken either by Content-Length or by chunked framing, and
anything that does not parse raises HTTPParseError rather than producing a half-filled message.
"""
from __future__ import annotations

from dataclasses import dataclass, field

_TERMINATOR = b"\r\n\r\n"


class HTTPParseError(ValueError):
    pass


@dataclass
class Request:
    method: str
    target: str
    version: str
    headers: dict = field(default_factory=dict)
    body: bytes = b""

    def header(self, name: str, default=None):
        return self.headers.get(name.lower(), default)


@dataclass
class Response:
    version: str
    status: int
    reason: str
    headers: dict = field(default_factory=dict)
    body: bytes = b""

    def header(self, name: str, default=None):
        return self.headers.get(name.lower(), default)


def _split_head(data: bytes):
    index = data.find(_TERMINATOR)
    if index < 0:
        raise HTTPParseError("no blank line separating headers from the body")
    head = data[:index].decode("iso-8859-1")
    body = data[index + len(_TERMINATOR):]
    lines = head.split("\r\n")
    if not lines or not lines[0].strip():
        raise HTTPParseError("empty start line")
    headers: dict[str, str] = {}
    for line in lines[1:]:
        if not line:
            continue
        if line[0] in " \t":
            raise HTTPParseError("obsolete header folding is not supported")
        if ":" not in line:
            raise HTTPParseError(f"malformed header line {line!r}")
        name, value = line.split(":", 1)
        key = name.strip().lower()
        if not key:
            raise HTTPParseError("empty header name")
        cleaned = value.strip()
        headers[key] = f"{headers[key]}, {cleaned}" if key in headers else cleaned
    return lines[0], headers, body


def decode_chunked(body: bytes) -> bytes:
    """Decode chunked transfer coding; trailers are ignored."""
    out = bytearray()
    position = 0
    while True:
        end = body.find(b"\r\n", position)
        if end < 0:
            raise HTTPParseError("chunk size line is unterminated")
        size_text = body[position:end].split(b";")[0].strip()
        try:
            size = int(size_text, 16)
        except ValueError:
            raise HTTPParseError(f"bad chunk size {size_text!r}") from None
        position = end + 2
        if size == 0:
            return bytes(out)
        if position + size > len(body):
            raise HTTPParseError("chunk runs past the end of the data")
        out += body[position:position + size]
        position += size
        if body[position:position + 2] != b"\r\n":
            raise HTTPParseError("chunk is not followed by CRLF")
        position += 2


def _body_from_headers(headers: dict, body: bytes) -> bytes:
    if "chunked" in headers.get("transfer-encoding", "").lower():
        return decode_chunked(body)
    if "content-length" in headers:
        try:
            length = int(headers["content-length"])
        except ValueError:
            raise HTTPParseError("Content-Length is not a number") from None
        if length < 0:
            raise HTTPParseError("Content-Length cannot be negative")
        if len(body) < length:
            raise HTTPParseError(f"body is {len(body)} bytes but Content-Length says {length}")
        return body[:length]
    return body


def parse_request(data: bytes) -> Request:
    if not isinstance(data, (bytes, bytearray)):
        raise TypeError("data must be bytes")
    start, headers, body = _split_head(bytes(data))
    parts = start.split(" ")
    if len(parts) != 3:
        raise HTTPParseError(f"malformed request line {start!r}")
    method, target, version = parts
    if not version.startswith("HTTP/"):
        raise HTTPParseError(f"unknown protocol {version!r}")
    return Request(method.upper(), target, version, headers, _body_from_headers(headers, body))


def parse_response(data: bytes) -> Response:
    if not isinstance(data, (bytes, bytearray)):
        raise TypeError("data must be bytes")
    start, headers, body = _split_head(bytes(data))
    parts = start.split(" ", 2)
    if len(parts) < 2 or not parts[0].startswith("HTTP/"):
        raise HTTPParseError(f"malformed status line {start!r}")
    version = parts[0]
    try:
        status = int(parts[1])
    except ValueError:
        raise HTTPParseError(f"status code is not a number: {parts[1]!r}") from None
    reason = parts[2] if len(parts) > 2 else ""
    return Response(version, status, reason, headers, _body_from_headers(headers, body))
