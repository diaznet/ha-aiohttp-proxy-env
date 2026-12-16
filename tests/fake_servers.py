"""Fake proxies and a fake local server, so the test needs no network.

- 3128, the proxy of the environment: answers any proxied request "proxy",
  and refuses CONNECT (HTTPS through the proxy) with 403.
- 3129, the proxy set in the integration's options: answers "proxy2" followed
  by the credentials it was sent, and refuses CONNECT with 407.
- 8081, a server reached directly: answers "direct".

Each also names itself in an X-Fake header, which a failed WebSocket handshake
still shows.  The probe tells from the answer which way a request went.
"""

import base64
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def handler(name: str, connect_status: int) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            answer = name
            if name == "proxy2":
                auth = self.headers.get("Proxy-Authorization", "")
                if auth.startswith("Basic "):
                    answer += " " + base64.b64decode(auth[6:]).decode()
            body = answer.encode()
            self.send_response(200)
            self.send_header("X-Fake", name)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_CONNECT(self) -> None:
            self.send_response(connect_status)
            self.send_header("X-Fake", name)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, format: str, *args: object) -> None:
            print(f"[{name}] {format % args}", flush=True)

    return Handler


servers = [
    ThreadingHTTPServer(("0.0.0.0", 3128), handler("proxy", 403)),
    ThreadingHTTPServer(("0.0.0.0", 3129), handler("proxy2", 407)),
    ThreadingHTTPServer(("0.0.0.0", 8081), handler("direct", 405)),
]
for server in servers:
    threading.Thread(target=server.serve_forever, daemon=True).start()
print("fake servers ready", flush=True)
threading.Event().wait()
