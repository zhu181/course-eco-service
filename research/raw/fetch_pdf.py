"""Download a PDF and print extracted text (helper for evidence gathering).

Usage: python fetch_pdf.py <url> [max_chars] [--grep pattern]
"""
import io
import re
import sys
import urllib.request

import pypdf


def main() -> None:
    url = sys.argv[1]
    max_chars = int(sys.argv[2]) if len(sys.argv) > 2 else 20000
    grep = None
    if "--grep" in sys.argv:
        grep = sys.argv[sys.argv.index("--grep") + 1]
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 research"})
    with urllib.request.urlopen(request, timeout=90) as response:
        data = response.read()
    reader = pypdf.PdfReader(io.BytesIO(data))
    text = "\n".join((page.extract_text() or "") for page in reader.pages)
    print(f"### {url} | pages={len(reader.pages)} | chars={len(text)}")
    if grep:
        pattern = re.compile(grep, re.I)
        for match in pattern.finditer(text):
            start = max(0, match.start() - 400)
            print("-----")
            print(text[start:match.end() + 600].replace("\n", " "))
        return
    print(text[:max_chars])


if __name__ == "__main__":
    main()
