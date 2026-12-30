"""Dalil: a campus guide robot that plans, drives, and replans around new walls.

Standard library server. The planner lives in planner.py.
"""

import json
import mimetypes
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

import planner

ROOT = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(ROOT, "static")
FONTS = os.path.join(ROOT, "fonts")
if not os.path.isdir(FONTS):
    # When the web upload puts the font files at the repo root, serve them from there.
    FONTS = ROOT
PORT = int(os.environ.get("PORT", "8096"))


def plan(goal, blocked):
    grid = [row[:] for row in planner.GRID]
    for x, y in blocked:
        if 0 <= x < planner.W and 0 <= y < planner.H:
            grid[y][x] = 1
    t0 = time.perf_counter()
    path, expanded = planner.astar(grid, planner.START, tuple(goal))
    ms = (time.perf_counter() - t0) * 1000.0
    if path is None:
        return {"ok": False, "reason": "no path", "expanded": expanded, "ms": round(ms, 3)}
    length = planner.path_len(path) * planner.RES_M
    straight = planner.straight(planner.START, tuple(goal)) * planner.RES_M
    return {
        "ok": True,
        "path": [list(p) for p in path],
        "dist_m": round(length, 2),
        "straight_m": round(straight, 2),
        "ratio": round(length / max(0.01, straight), 3),
        "expanded": expanded,
        "ms": round(ms, 3),
        "cells": len(path),
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj).encode(), "application/json")

    def do_GET(self):
        p = urlparse(self.path).path
        if p == "/api/map":
            return self._json(planner.map_payload())
        if p == "/api/results":
            with open(os.path.join(ROOT, "results.json")) as f:
                return self._json(json.load(f))
        if p.startswith("/fonts/"):
            return self._file(os.path.join(FONTS, os.path.basename(p)))
        if p == "/":
            return self._file(os.path.join(STATIC, "index.html"))
        return self._file(os.path.join(STATIC, p.lstrip("/")))

    def _file(self, path):
        if not os.path.isfile(path):
            return self._send(404, b"not found", "text/plain")
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        with open(path, "rb") as f:
            self._send(200, f.read(), ctype)

    def do_POST(self):
        p = urlparse(self.path).path
        if p != "/api/plan":
            return self._send(404, b"not found", "text/plain")
        n = int(self.headers.get("Content-Length", "0"))
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except json.JSONDecodeError:
            return self._json({"ok": False, "reason": "bad json"}, 400)
        goal = body.get("goal")
        blocked = body.get("blocked") or []
        if not goal or len(goal) != 2:
            return self._json({"ok": False, "reason": "goal required"}, 400)
        return self._json(plan([int(goal[0]), int(goal[1])], blocked))


if __name__ == "__main__":
    print("Dalil on http://127.0.0.1:%d" % PORT)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
