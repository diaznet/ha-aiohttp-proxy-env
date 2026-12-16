"""A fake proxy and a fake local server, so the test needs no network.

Port 3128 is the proxy: it answers any proxied request with "proxy" and
refuses CONNECT (HTTPS through the proxy) with 403.  Port 8081 is a server
reached directly: it answers "direct".  The probe tells from the answer which
way a request went.
"""

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def handler(answer: bytes) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200)
            self.send_header("Content-Length", str(len(answer)))
            self.end_headers()
            self.wfile.write(answer)

        def do_CONNECT(self) -> None:
            self.send_response(403)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, format: str, *args: object) -> None:
            print(f"[{answer.decode()}] {format % args}", flush=True)

    return Handler


servers = [
    ThreadingHTTPServer(("0.0.0.0", 3128), handler(b"proxy")),
    ThreadingHTTPServer(("0.0.0.0", 8081), handler(b"direct")),
]
for server in servers:
    threading.Thread(target=server.serve_forever, daemon=True).start()
print("fake servers ready", flush=True)
threading.Event().wait()
