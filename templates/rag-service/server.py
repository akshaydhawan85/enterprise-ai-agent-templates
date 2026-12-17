"""Tiny HTTP API: POST /ingest {doc_id,text}, POST /query {question}, GET /health. Standard library only."""
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

from pipeline import RagPipeline

PIPE = RagPipeline()


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            return self._send(200, {"status": "ok", "chunks": PIPE.store.count()})
        self._send(404, {"error": "not found"})

    def do_POST(self):
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            if self.path == "/ingest":
                return self._send(200, {"chunks": PIPE.ingest_text(body["doc_id"], body["text"])})
            if self.path == "/query":
                return self._send(200, PIPE.query(body["question"]))
            self._send(404, {"error": "not found"})
        except (KeyError, ValueError):
            self._send(400, {"error": "invalid request"})


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()
