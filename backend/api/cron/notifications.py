from __future__ import annotations

import asyncio
import json
import os
from http.server import BaseHTTPRequestHandler

from beraghs.app.bootstrap import build_production_app


class handler(BaseHTTPRequestHandler):  # noqa: N801 — Vercel Python entrypoint naming
    def do_GET(self) -> None:
        app = build_production_app(os.environ)
        headers = {k: v for k, v in self.headers.items()}
        res = asyncio.run(
            app.route("GET", "/api/cron/notifications", headers=headers)
        )
        body = json.dumps(res.body).encode("utf-8")
        self.send_response(res.status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
