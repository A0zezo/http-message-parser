# http-message-parser

Parse raw HTTP/1.1 request and response bytes: start line, headers with lowercase names and comma-joined repeats, and a body framed by Content-Length or by chunked transfer coding.

## Layout

```
httpmsg/parse.py       parse_request, parse_response, decode_chunked
tests/test_parse.py    8 tests
demo.py                the run below
```

## Run it

```
pip install -r requirements.txt
python demo.py
python -m pytest -q
```

## Real output

`python demo.py`:

```
POST /v1/embeddings?trace=abc HTTP/1.1
  host: api.example.com
  repeated header joined: 7f3a, 9c21
  body decoded from chunks: b'{"input": "hello world"}'
  content type: application/json

HTTP/1.1 429 Too Many Requests
  retry after: 12 seconds
  body: {"error": "rate limit exceeded"}

malformed inputs:
  b'GET / HTTP/1.1\r\nHost: x\r\n' -> no blank line separating headers from the body
  b'GET / FTP/1.1\r\n\r\n' -> unknown protocol 'FTP/1.1'
  b'POST / HTTP/1.1\r\nContent-Len' -> body is 5 bytes but Content-Length says 99
```

`python -m pytest -q`:

```
........                                                                 [100%]
8 passed in 0.01s
```

## What the numbers say

- A chunked POST parses to the right method, target, version and headers, with the repeated `X-Request-Id` joined as `7f3a, 9c21` and the body decoded from two chunks.
- A 429 response parses to status 429, reason `Too Many Requests`, with `Retry-After` readable through a case-insensitive lookup.
- Three malformed inputs each fail with a specific message: missing blank line, unknown protocol, and a body shorter than Content-Length.
- A body longer than Content-Length is cut to the declared length instead of being rejected, which is what a real server does.

## Limits

- HTTP/1.1 only. No HTTP/2 framing, no TLS, no connection handling: this parses bytes, it does not talk to anything.
- Obsolete header folding (a continuation line starting with a space) raises instead of being unfolded.
- Chunk extensions are stripped but trailers are dropped rather than parsed.
- No support for multipart bodies, compression, or 100-continue flows.
- Header values are decoded as latin-1, which round-trips any byte but does not interpret non-ASCII per RFC 8187.
