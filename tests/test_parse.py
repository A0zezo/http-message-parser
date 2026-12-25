import pytest

from httpmsg import HTTPParseError, decode_chunked, parse_request, parse_response


def test_simple_get():
    raw = b"GET /items?page=2 HTTP/1.1\r\nHost: example.com\r\nAccept: */*\r\n\r\n"
    request = parse_request(raw)
    assert request.method == "GET"
    assert request.target == "/items?page=2"
    assert request.version == "HTTP/1.1"
    assert request.header("host") == "example.com"
    assert request.body == b""


def test_header_names_are_case_insensitive():
    raw = b"POST / HTTP/1.1\r\nContent-Type: application/json\r\nContent-Length: 2\r\n\r\n{}"
    request = parse_request(raw)
    assert request.header("CONTENT-TYPE") == "application/json"
    assert request.headers["content-type"] == "application/json"


def test_repeated_headers_are_joined():
    raw = b"GET / HTTP/1.1\r\nAccept: text/html\r\nAccept: application/json\r\n\r\n"
    assert parse_request(raw).header("accept") == "text/html, application/json"


def test_body_is_cut_to_content_length():
    raw = b"POST /upload HTTP/1.1\r\nContent-Length: 5\r\n\r\nhelloEXTRA"
    assert parse_request(raw).body == b"hello"


def test_chunked_request_body():
    raw = (b"POST / HTTP/1.1\r\nTransfer-Encoding: chunked\r\n\r\n"
           b"5\r\nhello\r\n6\r\n world\r\n0\r\n\r\n")
    assert parse_request(raw).body == b"hello world"


def test_chunked_decoder_directly():
    assert decode_chunked(b"3\r\nabc\r\n0\r\n\r\n") == b"abc"
    assert decode_chunked(b"0\r\n\r\n") == b""


def test_response_parsing():
    raw = b"HTTP/1.1 404 Not Found\r\nContent-Type: text/plain\r\nContent-Length: 3\r\n\r\nno!"
    response = parse_response(raw)
    assert response.status == 404 and response.reason == "Not Found"
    assert response.body == b"no!"
    assert response.header("content-type") == "text/plain"


def test_errors():
    for raw in (b"GET / HTTP/1.1\r\nHost: x\r\n",
                b"GET /\r\n\r\n",
                b"GET / FTP/1.1\r\n\r\n",
                b"GET / HTTP/1.1\r\nNoColonHere\r\n\r\n",
                b"POST / HTTP/1.1\r\nContent-Length: 10\r\n\r\nshort"):
        with pytest.raises(HTTPParseError):
            parse_request(raw)
    with pytest.raises(HTTPParseError):
        parse_response(b"HTTP/1.1 abc Nope\r\n\r\n")
    with pytest.raises(HTTPParseError):
        decode_chunked(b"zz\r\n")
    with pytest.raises(TypeError):
        parse_request("GET / HTTP/1.1\r\n\r\n")
