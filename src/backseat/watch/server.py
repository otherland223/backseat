"""Shows the live picture and what the player thinks, and earlier trials.

It reads the folder of the trials and never writes to the game. What the viewer says goes to the
player through `link.py`. The picture comes from a
function `open_eye()`, which gives an object with `frame()` or raises when no game runs.
The sound comes from `open_sound()`, a process that writes 16 bit stereo at 48000 Hz, or None.

@relation(R-TELL-6, R-TELL-7, R-TELL-10, R-TELL-11, R-MEM-8, scope=file)
"""
from __future__ import annotations

import atexit
import json
import pathlib
import re
import sqlite3
import threading
import time
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import cv2

from ..record import cost
from . import link

PAGE = pathlib.Path(__file__).with_name("index.html")
MOST_STREAMS = 8        # pictures and sound of all viewers together
RUN = re.compile(r"[a-z]+-\d{8}-\d{6}")
PER_SECOND = 12


def jpeg(frame, quality=75) -> bytes:
    return cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])[1].tobytes()


class Live:
    """One thread takes pictures for all who watch, and rests when nobody does."""

    def __init__(self, open_eye, keep: pathlib.Path):
        self.open_eye, self.keep = open_eye, keep
        self.picture, self.number, self.running, self.wanted = None, 0, False, 0.0
        self.new = threading.Condition()
        if keep.exists():
            self.picture = keep.read_bytes()
        self._end = threading.Event()
        self._thread = threading.Thread(target=self._work, daemon=True)
        self._thread.start()
        atexit.register(self.stop)

    def stop(self) -> None:
        """Also called when the program ends: a thread that is still inside OpenCV then can crash Python."""
        self._end.set()
        self._thread.join(5)

    def _work(self):
        eye, saved = None, 0.0
        while not self._end.is_set():
            now = time.monotonic()
            # Without a viewer, one picture in 5 seconds is enough for "the last picture".
            pause = 1 / PER_SECOND if now - self.wanted < 5 else 5
            try:
                eye = eye or self.open_eye()
                picture = jpeg(eye.frame())
                with self.new:
                    self.picture, self.running = picture, True
                    self.number += 1
                    self.new.notify_all()
                if now - saved > 5:
                    self.keep.write_bytes(picture)
                    saved = now
            except (Exception, SystemExit):       # the game was closed, or is just starting
                eye, self.running, pause = None, False, 2
            # In short steps, so that a new viewer does not look at nothing.
            while not self._end.wait(min(pause, 0.2)) and pause > 0.2 and self.wanted < now:
                pause -= 0.2

    def next(self, after: int, wait=1.0):
        self.wanted = time.monotonic()
        with self.new:
            self.new.wait_for(lambda: self.number != after, wait)
            return self.picture, self.number


def action(d: dict) -> str:
    """The chosen command in a few words: 'interact: Farmer'."""
    try:
        verb, args = d["options"][d["choice"]]
    except (KeyError, IndexError, TypeError, ValueError):
        return ""
    # People count from 1
    words = [f"answer {v + 1}" if k == "index" and isinstance(v, int) else str(v) for k, v in args.items()]
    return verb.replace("_", " ") + (": " + ", ".join(words) if words else "")


def events(folder: pathlib.Path, after: int = 0) -> list[dict]:
    """The diary of one trial, for the page. Read only."""
    try:
        db = sqlite3.connect(f"file:{folder / 'diary.sqlite'}?mode=ro", uri=True, timeout=1)
    except sqlite3.OperationalError:
        return []
    try:
        turn = db.execute("select count(*) from event where kind='decision' and id<=?", (after,)).fetchone()[0]
        out = []
        for i, at, kind, text, source, data in db.execute(
                "select id, at, kind, text, source, data from event where id>? order by id", (after,)):
            d, e = json.loads(data or "{}"), {"id": i, "at": at, "kind": kind, "text": text, "source": source}
            if kind == "decision":
                turn += 1
                e |= {"thought": d.get("thought", ""), "category": d.get("category", ""), "turn": turn,
                      "action": action(d) or text.split(":")[0], "recalled": d.get("recalled"), "for_goal": d.get("for_goal", "")}
            out.append(e)
        return out
    except sqlite3.OperationalError:              # busy or half written: the page asks again
        return []
    finally:
        db.close()


def trials(root: pathlib.Path) -> list[dict]:
    out = []
    for folder in sorted(root.glob("*-*-*/"), reverse=True):
        if RUN.fullmatch(folder.name) and (folder / "diary.sqlite").exists():
            try:
                with closing(sqlite3.connect(f"file:{folder / 'diary.sqlite'}?mode=ro", uri=True, timeout=1)) as db:
                    first, last, n = db.execute("select min(at), max(at), sum(kind='decision') from event").fetchone()
            except sqlite3.OperationalError:      # busy or half written: the page asks again
                continue
            if first is not None:
                usd, known = cost(folder)
                out.append({"name": folder.name, "from": first, "to": last, "decisions": n, "usd": usd, "usd_known": known})
    return sorted(out, key=lambda t: t["to"], reverse=True)      # an old run can go on


def make_server(address, root: pathlib.Path, live: Live, hosts: set[str],
                open_sound=lambda: None) -> ThreadingHTTPServer:
    streams = threading.BoundedSemaphore(MOST_STREAMS)

    class Handler(BaseHTTPRequestHandler):
        timeout = 20

        def log_message(self, *a): pass

        def _send(self, body: bytes, kind: str, status=200):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'unsafe-inline'; "
                             "script-src 'unsafe-inline'; worker-src blob:; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            try:
                self._get()
            except (BrokenPipeError, ConnectionResetError, TimeoutError):
                pass

        def do_POST(self):
            try:
                self._post()
            except (BrokenPipeError, ConnectionResetError, TimeoutError):
                pass

        def _known_host(self) -> bool:
            # A foreign web page must not read this one through a name of its own.
            return self.headers.get("Host", "").rsplit(":", 1)[0] in hosts

        def _post(self):
            """The viewer says something to the player that runs now."""
            self.close_connection = True         # the rest of a refused message is not read
            # Every browser names the page that sends, so a foreign page cannot speak to the player.
            if not self._known_host() or self.headers.get("Origin") != f"http://{self.headers['Host']}":
                return self._send(b"not for other pages", "text/plain", 403)
            url, size = urlsplit(self.path), self.headers.get("Content-Length", "")
            name = parse_qs(url.query).get("trial", [""])[0]
            if url.path != "/tell" or not RUN.fullmatch(name):
                return self._send(b"not found", "text/plain", 404)
            if not size.isdecimal() or int(size) > 8000:
                return self._send(b"too long", "text/plain", 413)
            try:
                message = json.loads(self.rfile.read(int(size)))
            except ValueError:
                message = None
            if wrong := link.problem(message):
                return self._send(wrong.encode(), "text/plain", 400)
            if not link.state(root / name):
                return self._send(b"nobody is playing", "text/plain", 409)
            link.tell(root / name, message)
            self._json({})

        def _get(self):
            if not self._known_host():
                return self._send(b"unknown host", "text/plain", 403)
            # It could not read an answer, but it could start a stream here again and again.
            if self.headers.get("Sec-Fetch-Site") == "cross-site" and self.headers.get("Sec-Fetch-Mode") != "navigate":
                return self._send(b"not for other pages", "text/plain", 403)
            url = urlsplit(self.path)
            query = {k: v[0] for k, v in parse_qs(url.query).items()}
            name = query.get("trial", "")
            if name and not RUN.fullmatch(name):
                return self._send(b"unknown trial", "text/plain", 404)
            if url.path == "/":
                return self._send(PAGE.read_bytes(), "text/html; charset=utf-8")
            if url.path == "/trials":
                return self._json({"running": live.running, "started": started, "trials": trials(root)})
            if url.path == "/events" and name:
                after = query.get("after", "0")
                doing = root / name / "doing.txt"
                fresh = doing.exists() and time.time() - doing.stat().st_mtime < 120
                return self._json({"running": live.running, "doing": doing.read_text() if fresh else "", "now": time.time(), "player": link.state(root / name),
                                   "events": events(root / name, int(after) if after.isdecimal() else 0)})
            if url.path == "/mind" and name:
                f = root / name / "mind.json"
                try:
                    return self._json(json.loads(f.read_text()))
                except (OSError, ValueError):     # an old trial, or just being written
                    return self._json({"memory": None, "pages": []})
            if url.path == "/picture" and name and query.get("turn", "").isdecimal():
                frame = cv2.imread(str(root / name / f"{int(query['turn']):02}.png"))
                if frame is not None:
                    return self._send(jpeg(frame, 85), "image/jpeg")
            if url.path == "/live":
                return self._limited(self._live)
            if url.path == "/sound":
                return self._limited(self._sound)
            self._send(b"not found", "text/plain", 404)

        def _json(self, data):
            self._send(json.dumps(data).encode(), "application/json")

        def _limited(self, stream):
            if not streams.acquire(blocking=False):
                return self._send(b"too many viewers", "text/plain", 503)
            try:
                stream()
            finally:
                streams.release()

        def _live(self):
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=picture")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            number, sent = -1, 0.0
            while True:
                picture, new = live.next(number)
                # Also repeat an old picture now and then, so that a closed window is noticed.
                if picture and (new != number or time.monotonic() - sent > 5):
                    self.wfile.write(b"--picture\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n"
                                     % len(picture) + picture + b"\r\n")
                    number, sent = new, time.monotonic()

        def _sound(self):
            recorder = open_sound()              # one for each listener, and none when nobody listens
            if recorder is None:
                return self._send(b"no sound", "text/plain", 503)
            try:
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                while data := recorder.stdout.read1(8192):
                    self.wfile.write(data)
            finally:
                recorder.kill()
                recorder.wait()
                recorder.stdout.close()

    started = time.time()
    server = ThreadingHTTPServer(address, Handler)
    server.daemon_threads = True
    return server
