"""Probe a list of URLs for HTTP status, content type and length.

Usage: python probe_urls.py urls.txt
"""
import sys
import urllib.request
import urllib.error


def probe(url: str) -> None:
    request = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0 (research probe)"}
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            head = response.read(400)
            print(
                f"OK   {response.status} {response.headers.get('Content-Type')} "
                f"{response.headers.get('Content-Length')} {url}"
            )
            print(f"     head: {head[:160]!r}")
    except urllib.error.HTTPError as error:
        print(f"HTTP {error.code} {url} ({error.reason})")
    except Exception as error:  # noqa: BLE001
        print(f"FAIL {type(error).__name__} {url} :: {error}")


def main() -> None:
    path = sys.argv[1]
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line and not line.startswith("#"):
                probe(line)


if __name__ == "__main__":
    main()
