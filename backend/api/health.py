from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler

from beraghs.app.cron.handlers import handle_health_request


class handler(BaseHTTPRequestHandler):  # noqa: N801 — Vercel Python entrypoint naming
    def do_GET(self) -> None:
        res = handle_health_request()
        body = json.dumps(res.body).encode("utf-8")
        self.send_response(res.status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
