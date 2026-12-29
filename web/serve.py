"""Crossfire offline launcher. Bind solely to this computer and serve static game files."""

import sys, os, webbrowser
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import urlopen
from functools import partial


class Server(ThreadingHTTPServer):
    request_queue_size = 64


class Files(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".wasm": "application/wasm",
        ".js": "text/javascript",
        ".whl": "application/octet-stream",
    }

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def list_directory(self, path):
        self.send_error(404)

    def log_message(self, *args):
        pass


def launch():
    site = Path(__file__).resolve().parent / "site"
    port = int(os.getenv("PORT", 8787))
    while True:
        url = "http://127.0.0.1:%s/" % port
        try:
            server = Server(("127.0.0.1", port), partial(Files, directory=str(site)))
            break
        except OSError:
            try:
                with urlopen(url, timeout=0.5) as r:
                    if b"Primal Instinct" in r.read(800):
                        print("Already running at", url)
                        if "--no-open" not in sys.argv:
                            webbrowser.open(url)
                        return
            except OSError:
                pass
            port += 1
    print(
        "Primal Instinct   |   Lost Territory\n",
        url,
        "\nKeep this window open while playing. Press Control-C to stop.",
        flush=True,
    )
    if "--no-open" not in sys.argv:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    launch()
