#!/usr/bin/env python3
"""Serves the built kiosk on localhost and keeps the grievances it submits.

    python3 serve.py <dist-folder> <grievance-file>

Without this the grievance form only wrote to the browser's own storage,
where nobody could read it. Reports hold names, so the file is private to
this user.
"""
import functools
import json
import os
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

FIELDS = ("id", "createdAt", "category", "categoryLabel",
          "studentInfo", "department", "description")
MAX_BODY = 16 * 1024


class Handler(SimpleHTTPRequestHandler):
    store = None

    def do_POST(self):
        if self.path != "/api/grievance":
            return self.send_error(404)
        # JSON only: another web page cannot send that cross-site.
        if not self.headers.get("Content-Type", "").startswith("application/json"):
            return self.send_error(415)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= MAX_BODY:
                return self.send_error(413)
            data = json.loads(self.rfile.read(size))
            ticket = {k: str(data.get(k, "")) for k in FIELDS}
        except (ValueError, AttributeError):
            return self.send_error(400)
        if not ticket["description"].strip():
            return self.send_error(400)
        fd = os.open(self.store, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as out:
            out.write(json.dumps(ticket, ensure_ascii=False) + "\n")
        self.send_response(204)
        self.end_headers()


def make_server(dist, store, port=4173):
    handler = type("Bound", (Handler,), {"store": store})
    return ThreadingHTTPServer(("127.0.0.1", port),
                               functools.partial(handler, directory=dist))


if __name__ == "__main__":
    make_server(sys.argv[1], sys.argv[2]).serve_forever()
