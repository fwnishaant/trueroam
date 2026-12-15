import httpx
import pytest

from travel_agent.ingest.download import DownloadError, download

URL = "https://example.test/f.bz2"
BODY = bytes(range(256)) * 4


class Server:
    """A fake file server that records requests."""

    def __init__(self, *, ranges=True, truncate=False, etag='"v1"'):
        self.ranges, self.truncate, self.etag = ranges, truncate, etag
        self.requests: list[httpx.Request] = []
        self.client = httpx.Client(transport=httpx.MockTransport(self.handle))

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        headers = {"Last-Modified": "Tue, 01 Dec 2026 11:48:02 GMT", "ETag": self.etag}
        asked = request.headers.get("Range")
        fresh = request.headers.get("If-Range") in (None, self.etag)
        if asked and self.ranges and fresh:
            start = int(asked.removeprefix("bytes=").rstrip("-"))
            if start >= len(BODY):
                return httpx.Response(416, headers=headers)
            part = BODY[start:]
            headers["Content-Range"] = f"bytes {start}-{len(BODY) - 1}/{len(BODY)}"
            return httpx.Response(206, content=part, headers=headers)
        if self.truncate:
            headers["Content-Length"] = str(len(BODY))
            return httpx.Response(200, stream=httpx.ByteStream(BODY[:50]), headers=headers)
        return httpx.Response(200, content=BODY, headers=headers)


def leave_partial(dest, data, etag='"v1"'):
    dest.with_name(dest.name + ".part").write_bytes(data)
    dest.with_name(dest.name + ".part.etag").write_text(etag)


def test_interrupted_download_resumes(tmp_path):
    server, dest = Server(), tmp_path / "f.bz2"
    leave_partial(dest, BODY[:100])
    download(URL, dest, server.client)
    assert dest.read_bytes() == BODY
    assert server.requests[-1].headers["Range"] == "bytes=100-"


def test_restarts_when_server_ignores_range(tmp_path):
    server, dest = Server(ranges=False), tmp_path / "f.bz2"
    leave_partial(dest, BODY[:100])
    download(URL, dest, server.client)
    assert dest.read_bytes() == BODY


def test_partial_from_an_older_file_is_not_mixed_in(tmp_path):
    server, dest = Server(etag='"v2"'), tmp_path / "f.bz2"
    leave_partial(dest, b"x" * 100, etag='"v1"')
    download(URL, dest, server.client)
    assert dest.read_bytes() == BODY


def test_wrong_size_is_not_accepted(tmp_path):
    server, dest = Server(truncate=True), tmp_path / "f.bz2"
    with pytest.raises(DownloadError):
        download(URL, dest, server.client)
    assert not dest.exists()


def test_finished_file_is_not_downloaded_again_and_keeps_its_date(tmp_path):
    server, dest = Server(), tmp_path / "f.bz2"
    download(URL, dest, server.client)
    download(URL, dest, server.client)
    assert len(server.requests) == 1
    assert (tmp_path / "f.bz2.date").read_text() == "Tue, 01 Dec 2026 11:48:02 GMT"


def test_refresh_replaces_an_old_file(tmp_path):
    dest = tmp_path / "f.bz2"
    dest.write_bytes(b"OLD")
    assert download(URL, dest, Server().client, refresh=True).read_bytes() == BODY


def test_refresh_keeps_the_file_when_nothing_is_newer(tmp_path):
    dest = tmp_path / "f.bz2"
    dest.write_bytes(b"SAME")
    (tmp_path / "f.bz2.date").write_text("Tue, 01 Dec 2026 11:48:02 GMT")

    def handle(request):
        assert request.headers["If-Modified-Since"] == "Tue, 01 Dec 2026 11:48:02 GMT"
        return httpx.Response(304)

    client = httpx.Client(transport=httpx.MockTransport(handle))
    assert download(URL, dest, client, refresh=True).read_bytes() == b"SAME"


def test_failed_refresh_keeps_the_old_file(tmp_path):
    dest = tmp_path / "f.bz2"
    dest.write_bytes(b"OLD")
    with pytest.raises(DownloadError):
        download(URL, dest, Server(truncate=True).client, refresh=True)
    assert dest.read_bytes() == b"OLD"
