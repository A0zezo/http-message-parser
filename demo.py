"""Parse a raw request and a raw response, then show what malformed input does."""
from httpmsg import HTTPParseError, parse_request, parse_response

raw_request = (
    b"POST /v1/embeddings?trace=abc HTTP/1.1\r\n"
    b"Host: api.example.com\r\n"
    b"Content-Type: application/json\r\n"
    b"X-Request-Id: 7f3a\r\n"
    b"X-Request-Id: 9c21\r\n"
    b"Transfer-Encoding: chunked\r\n"
    b"\r\n"
    b"18\r\n{\"input\": \"hello world\"}\r\n"
    b"0\r\n\r\n"
)

request = parse_request(raw_request)
print(f"{request.method} {request.target} {request.version}")
print(f"  host: {request.header('host')}")
print(f"  repeated header joined: {request.header('x-request-id')}")
print(f"  body decoded from chunks: {request.body!r}")
print(f"  content type: {request.header('Content-Type')}")

print()
raw_response = (
    b"HTTP/1.1 429 Too Many Requests\r\n"
    b"Content-Type: application/json\r\n"
    b"Retry-After: 12\r\n"
    b"Content-Length: 32\r\n"
    b"\r\n"
    b"{\"error\": \"rate limit exceeded\"}"
)
response = parse_response(raw_response)
print(f"{response.version} {response.status} {response.reason}")
print(f"  retry after: {response.header('retry-after')} seconds")
print(f"  body: {response.body.decode()}")

print()
print("malformed inputs:")
for raw in (b"GET / HTTP/1.1\r\nHost: x\r\n",
            b"GET / FTP/1.1\r\n\r\n",
            b"POST / HTTP/1.1\r\nContent-Length: 99\r\n\r\nshort"):
    try:
        parse_request(raw)
        print(f"  {raw[:28]!r} parsed (unexpected)")
    except HTTPParseError as exc:
        print(f"  {raw[:28]!r} -> {exc}")
