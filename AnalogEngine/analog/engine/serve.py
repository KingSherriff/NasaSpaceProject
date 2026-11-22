"""The engine's local server: what the app (AnalogApp) asks for everything it cannot do alone. Downloading data (analog.download.downloads), defining experiments (define.py) and running the engine (python -m analog.engine, as its own process, so it can be cancelled) are the same code as on the command line.

Run from AnalogEngine/:
    python -m analog.engine.serve                 http://127.0.0.1:8765
    python -m analog.engine.serve --port 8800 --no-browser

The app reaches it in two ways: npm run dev in AnalogApp/ passes /api on to this server (vite.config.ts), and after npm run build this server shows the built app itself, with its data straight from AnalogApp/public/data/.

    GET  /api/state?settings=<set>      the settings sets, the job that is running or ran last, and whether the set's results follow its settings
    GET  /api/downloads                 every dataset, what is on disk, and whether measurements made from it are kept
    GET  /api/define?settings=<set>     what experiments are built from (define.listing)
    POST /api/download {ids}            start downloading datasets            POST /api/cancel            stop the running job
    POST /api/run {steps, settings}     start the engine                      POST /api/factors {settings, factors}
    POST /api/experiment {settings, id, contents, new}                        POST /api/experiment/remove {settings, id}
One job runs at a time. Only this computer can reach the server, and only pages it serves itself (or the dev server) can change anything.
"""
import os
import sys
import json
import time
import argparse
import threading
import subprocess
import webbrowser
from urllib.parse import urlsplit, parse_qs
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from . import files, define
from .run import STEPS
from ..download import downloads


BUILT = files.ROOT.parent / "AnalogApp" / "dist"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".ico": "image/x-icon", ".woff2": "font/woff2"}
NOT_BUILT = "The engine is running. The app is not built yet: in AnalogApp/, run npm install and then either npm run dev (and open the address it prints) or npm run build (and reload this page)."
IDLE = {"kind": "", "running": False, "ok": None, "cancelled": False, "started": 0, "seconds": None, "status": {}, "detail": "", "fraction": None, "steps": [], "step": "", "settings": "", "log": []}
job = dict(IDLE)        # the job that is running or ran last: kind download (status per dataset, detail, fraction) or run (steps, step, log)
running = {}            # the engine's process while a run is on
kept = {}               # define.held per settings set, with the state of the tables it was read from
lock = threading.Lock()


def begin(kind, **start):
    """Mark a job as started, unless one is running."""
    with lock:
        if job["running"]:
            raise ValueError(f"a {job['kind']} is already running")
        job.update({**IDLE, "kind": kind, "running": True, "started": time.time(), "log": []}, **start)


def end(ok):
    job.update(running=False, ok=ok, seconds=round(time.time() - job["started"]), detail="")


def start_download(ids):
    if not ids or any(id not in downloads.DATASETS for id in ids):
        raise ValueError("unknown or empty dataset selection")
    begin("download", status={id: "queued" for id in ids})

    def report(text, fraction=None):        # keeps the last fraction through steps that have none, such as unzipping
        job.update(detail=text, fraction=job["fraction"] if fraction is None else fraction)

    def on_status(id, status):
        job["status"][id] = status
        job.update(detail="", fraction=None)

    def work():
        downloads.run(ids, report=report, on_status=on_status)
        end(not any(status.startswith(("error", "cancelled")) for status in job["status"].values()))

    threading.Thread(target=work, daemon=True).start()


def start_run(steps, settings):
    """Run the engine's steps for a settings set as python -m analog.engine, keeping what it prints."""
    files.settings_folder(settings)
    if not steps or any(step not in STEPS for step in steps):
        raise ValueError(f"steps are {', '.join(STEPS)}")
    steps = [step for step in STEPS if step in steps]
    begin("run", steps=steps, settings=settings)
    process = running["process"] = subprocess.Popen([sys.executable, "-u", "-m", "analog.engine", *steps, "--settings", settings], cwd=files.ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})

    def work():
        for line in process.stdout:
            line = line.rstrip()
            if line[1:-1] in steps and line == f"[{line[1:-1]}]":
                job["step"] = line[1:-1]
            elif job["log"] and job["log"][-1].endswith(", computing"):         # a progress line, replaced by its result
                job["log"][-1] = line
            elif line:
                job["log"].append(line)
        end(process.wait() == 0)
        if not job["ok"]:                                                     # a run that was stopped can leave the file it was writing, unfinished and beside the real one (files.safely)
            for folder in (files.PROCESSED, files.APP):
                for part in folder.rglob("*.part"):
                    part.unlink(missing_ok=True)

    threading.Thread(target=work, daemon=True).start()


def cancel():
    if not job["running"]:
        return
    job["cancelled"] = True
    if job["kind"] == "download":
        downloads.STOP.set()
    else:
        running["process"].terminate()


def datasets():
    """Every dataset and what is on disk, and whether measurements made from it are kept (the layers step then needs no download)."""
    kept = {path.stem for path in (files.PROCESSED / "layers").glob("*/grid-*/*/*/*.parquet")}
    return [{**dataset, "measured": dataset["id"] in kept} for dataset in downloads.listing()]


def listing(settings):
    """define.listing, reading the tables again only when one of them changed."""
    paths = [*(files.PROCESSED / "layers").glob("*.parquet"), *files.results(settings, "compare").glob("*/*.parquet")]
    state = sorted((str(path), path.stat().st_mtime_ns) for path in paths)
    with lock:
        if kept.get(settings, (None, None))[0] != state:
            kept[settings] = (state, define.held(settings))
    return define.listing(settings, kept[settings][1])


def state(settings):
    try:
        status = define.status(settings)
    except (ValueError, KeyError, FileNotFoundError) as error:
        status = {"settings": settings, "error": str(error.args[0] if error.args else error)}
    return {"sets": files.settings_sets(), "steps": STEPS, "raw_dir": str(downloads.RAW), "job": {**job, "log": job["log"][-500:]}, "status": status}


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def file(self, folder, name):
        """Reply with a file of a folder, never one outside it."""
        path = (folder / name).resolve()
        if folder.resolve() not in path.parents or not path.is_file():
            return self.reply(404, {"error": "not found"})
        self.reply(200, path.read_bytes(), TYPES.get(path.suffix, "application/octet-stream"))

    def local(self):
        """Whether the request names this computer, so no other site's page can pose as the app."""
        return (self.headers.get("Host") or "").rsplit(":", 1)[0] in ("127.0.0.1", "localhost", "[::1]")

    def do_GET(self):
        url = urlsplit(self.path)
        settings = parse_qs(url.query).get("settings", ["default"])[0]
        if not self.local():
            return self.reply(403, {"error": "this server only answers on this computer"})
        try:
            if url.path == "/api/state":
                self.reply(200, state(settings))
            elif url.path == "/api/downloads":
                self.reply(200, {"datasets": datasets()})
            elif url.path == "/api/define":
                self.reply(200, listing(settings))
            elif url.path.startswith("/api/"):
                self.reply(404, {"error": "not found"})
            elif url.path.startswith("/data/"):
                self.file(files.APP, url.path[6:])
            elif not BUILT.is_dir():
                self.reply(200, NOT_BUILT.encode(), "text/plain; charset=utf-8")
            else:
                self.file(BUILT, url.path.lstrip("/") or "index.html")
        except (ValueError, KeyError, TypeError, FileNotFoundError) as error:
            self.reply(400, {"error": str(error.args[0] if error.args else error)})

    def do_POST(self):
        if not self.local() or self.headers.get("Origin") not in (None, f"http://{self.headers['Host']}"):
            return self.reply(403, {"error": "requests from other sites are not allowed"})
        try:
            sent = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or "{}")
            settings = sent.get("settings", "default")
            if self.path == "/api/download":
                start_download(sent.get("ids", []))
            elif self.path == "/api/run":
                start_run(sent.get("steps", STEPS), settings)
            elif self.path == "/api/cancel":
                cancel()
            elif self.path == "/api/experiment":
                define.save(sent.get("id", ""), sent.get("contents"), settings, new=bool(sent.get("new")))
            elif self.path == "/api/experiment/remove":
                define.remove(sent.get("id", ""), settings)
            elif self.path == "/api/factors":
                define.save_factors(sent.get("factors", []), settings)
            else:
                return self.reply(404, {"error": "not found"})
            self.reply(200, {})
        except (ValueError, KeyError, TypeError, AttributeError, FileNotFoundError) as error:
            self.reply(400, {"error": str(error.args[0] if error.args else error)})

    def log_message(self, *args):       # progress is shown in the app; keep the terminal quiet
        pass


def main():
    parser = argparse.ArgumentParser(prog="python -m analog.engine.serve", description="The engine's local server, for the app: downloads, experiment definitions and engine runs.")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true", help="don't open the built app in a browser tab")
    args = parser.parse_args()

    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{args.port}"
    print(f"Engine server: {url}   (Ctrl+C to stop)")
    print(f"  the built app is shown at that address" if BUILT.is_dir() else "  for the app: npm run dev in AnalogApp/ and open the address it prints (or npm run build, and this address shows it)")
    if BUILT.is_dir() and not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        cancel()


if __name__ == "__main__":
    main()
