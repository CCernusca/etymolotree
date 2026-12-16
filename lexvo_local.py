#!/usr/bin/env python3
"""Run EtymoloTree locally.

Serves index.html and fetches lexvo.com result pages for it, because browsers do
not let a page read another site's content directly. Needs only Python 3.

Usage:  python3 lexvo_local.py [PORT]      (default 8000; Ctrl+C stops it)
"""
import re
import sys
import urllib.error
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

LEXVO = "http://www.lexvo.com"
PAGE = Path(__file__).resolve().with_name("index.html")
FAVICON = PAGE.parent / "assets" / "favicon.svg"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self.reply(200, "text/html; charset=utf-8", PAGE.read_bytes())
        elif self.path.split("?")[0] == "/assets/favicon.svg":
            self.reply(200, "image/svg+xml", FAVICON.read_bytes())
        elif re.fullmatch(r"/info/[A-Za-z0-9_-]+/[^/?#\s]+", self.path):
            self.lookup()
        else:
            self.reply(404, "text/plain", b"Not found")

    def lookup(self):
        request = urllib.request.Request(
            LEXVO + self.path, headers={"User-Agent": "lexvo-word-search (personal use)"})
        try:
            with urllib.request.urlopen(request, timeout=30) as r:
                self.reply(r.status, r.headers.get("Content-Type", "text/html"), r.read())
        except urllib.error.HTTPError as e:
            self.reply(e.code, "text/plain", b"lexvo.com returned an error")
        except OSError as e:                         # no connection, timeout, ...
            self.reply(502, "text/plain; charset=utf-8", str(e).encode())

    def reply(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Lexvo-Local", "1")       # tells index.html the helper is running
        self.end_headers()
        self.wfile.write(body)


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    except OSError as e:
        sys.exit(f"Cannot use port {port} ({e.strerror}). Try: python3 lexvo_local.py {port + 1}")
    url = f"http://localhost:{port}/"
    print(f"EtymoloTree is running at {url} (Ctrl+C to stop)")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()


if __name__ == "__main__":
    main()