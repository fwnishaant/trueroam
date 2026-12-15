"""Downloads that can be interrupted and resumed safely."""

from pathlib import Path

import httpx

USER_AGENT = "travel-research-agent/0.1"


class DownloadError(Exception):
    """A download did not finish correctly. The partial file is kept for resuming."""


def _beside(path: Path, suffix: str) -> Path:
    return path.with_name(path.name + suffix)


def download(url: str, dest: Path, client: httpx.Client, *, refresh: bool = False) -> Path:
    """Download `url` to `dest`, continuing a partial download of the same version.

    A finished file is kept, unless `refresh` is set and the server has a newer one.
    """
    if dest.exists() and not refresh:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    part, tag_file = _beside(dest, ".part"), _beside(dest, ".part.etag")
    date_file = _beside(dest, ".date")

    headers = {"User-Agent": USER_AGENT, "Accept-Encoding": "identity"}
    if dest.exists() and date_file.exists() and (saved := date_file.read_text()):
        headers["If-Modified-Since"] = saved
    start = part.stat().st_size if part.exists() and tag_file.exists() else 0
    if start:
        # If the file changed since, If-Range makes the server send all of it again.
        headers |= {"Range": f"bytes={start}-", "If-Range": tag_file.read_text()}

    try:
        with client.stream("GET", url, headers=headers, follow_redirects=True) as response:
            if response.status_code == 304:
                return dest
            if response.status_code == 416:
                part.unlink(missing_ok=True)
                raise DownloadError(f"Partial file for {url} was invalid. Run again to restart.")
            response.raise_for_status()
            resumed = response.status_code == 206
            expected = _expected_size(response, start if resumed else 0)
            tag = response.headers.get("ETag") or response.headers.get("Last-Modified")
            if tag:
                tag_file.write_text(tag)
            with part.open("ab" if resumed else "wb") as file:
                for chunk in response.iter_bytes():
                    file.write(chunk)
            modified = response.headers.get("Last-Modified", "")
    except httpx.HTTPError as error:
        raise DownloadError(f"Could not download {url}: {error}") from error

    size = part.stat().st_size
    if expected is not None and size != expected:
        raise DownloadError(f"{url}: expected {expected} bytes but have {size}. Run again.")
    date_file.write_text(modified)
    part.replace(dest)
    tag_file.unlink(missing_ok=True)
    return dest


def _expected_size(response: httpx.Response, already: int) -> int | None:
    length = response.headers.get("Content-Length")
    return already + int(length) if length is not None else None
