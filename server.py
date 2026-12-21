#!/usr/bin/env python3
"""Desk radar: serves the scope page and live aircraft around one point.

usage: ./server.py LAT LON [--port 8000] [--host 127.0.0.1]
"""

import argparse
import http.client
import json
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

API = "https://opendata.adsb.fi/api/v3/lat/{lat}/lon/{lon}/dist/{nm}"
FETCH_NM = 100  # must cover MAX_RANGE in index.html
MIN_INTERVAL = 5.0  # seconds between API calls, however many pages are open
TIMEOUT = 8.0
PAGE = Path(__file__).with_name("index.html")


def parse_aircraft(a):
    """One API record -> only what the page draws. Missing values become None."""
    return {
        "hex": a["hex"],
        "callsign": a.get("flight", "").strip() or a.get("r") or a["hex"],
        "type": a.get("desc") or a.get("t"),
        "dist": a["dst"],  # nm from the center
        "bearing": a["dir"],  # degrees from the center
        "alt": a.get("alt_baro", a.get("alt_geom")),
        "speed": a.get("gs"),
        "heading": a.get("track", a.get("true_heading")),
        "vrate": a.get("baro_rate", a.get("geom_rate")),
    }


class Feed:
    """Last good aircraft list, refreshed on demand."""

    def __init__(self, lat, lon):
        # cloudflare answers 403 to urllib's default user agent
        self.request = urllib.request.Request(
            API.format(lat=lat, lon=lon, nm=FETCH_NM),
            headers={"User-Agent": "adsb-client/1.0"})
        self.lock = threading.Lock()
        self.last_try = -MIN_INTERVAL
        self.ok = False
        self.planes = []

    def get(self):
        with self.lock:
            if time.monotonic() - self.last_try >= MIN_INTERVAL:
                self.last_try = time.monotonic()
                self.refresh()
            return {"ok": self.ok, "planes": self.planes}

    def refresh(self):
        try:
            with urllib.request.urlopen(self.request, timeout=TIMEOUT) as r:
                aircraft = json.load(r)["ac"]
            # parked and taxiing aircraft would bury the scope near an airport
            self.planes = [parse_aircraft(a) for a in aircraft
                           if a.get("alt_baro") != "ground"]
            self.ok = True
        except (OSError, http.client.HTTPException, ValueError, KeyError) as e:
            self.ok = False
            print(f"api: {e!r}", file=sys.stderr)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/":
            self.reply("text/html; charset=utf-8", PAGE.read_bytes())
        elif self.path == "/planes":
            self.reply("application/json", json.dumps(self.server.feed.get()).encode())
        else:
            self.send_error(404)

    def reply(self, content_type, body):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass  # a line per poll is just noise


def main():
    p = argparse.ArgumentParser(description="live aircraft on a radar scope")
    p.add_argument("lat", type=float)
    p.add_argument("lon", type=float)
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--host", default="127.0.0.1",
                   help="use 0.0.0.0 to open it from other devices on your network")
    args = p.parse_args()
    if not (-90 <= args.lat <= 90 and -180 <= args.lon <= 180):
        p.error("lat is -90..90, lon is -180..180")

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    server.feed = Feed(args.lat, args.lon)
    print(f"radar on http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
