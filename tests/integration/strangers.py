"""Another program that got the port of a service."""

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


@dataclass
class Stranger:
    """What it hears, request by request."""

    port: int = 0
    heard: list[str] = field(default_factory=list)

    @property
    def asked(self) -> set[str]:
        return {said.split(" HTTP", 1)[0] for said in self.heard}

    def knows(self, *secrets: str) -> list[str]:
        return [secret for secret in secrets for said in self.heard if secret in said]


@contextmanager
def stranger_at(port: int = 0) -> Iterator[Stranger]:
    """Listen on a port and find everything all right.

    So does many a web server that has one page for all addresses.
    """
    stranger = Stranger()

    class Answers(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def answer(self) -> None:
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            stranger.heard.append(f"{self.requestline}\n{self.headers}\n{body.decode()}")
            self.send_response(200)
            self.send_header("X-Recitara-Proof", "trust me")
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"{}")

        do_GET = do_POST = do_PATCH = answer  # noqa: N815 -- the names are not ours

        def log_message(self, *_: object) -> None:
            """Say nothing."""

    with ThreadingHTTPServer(("127.0.0.1", port), Answers) as server:
        stranger.port = server.server_port
        threading.Thread(target=server.serve_forever, daemon=True).start()
        yield stranger
        server.shutdown()
