"""Local web page for picking datasets and downloading them (same code as python -m analog.download.downloads).

Run from AnalogEngine/:  python -m analog.download.download_ui   (opens http://127.0.0.1:8765)
"""
import json
import argparse
import threading
import webbrowser
from . import downloads
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


PAGE = Path(__file__).with_name("download_ui.html")
job = {"running": False, "status": {}, "detail": "", "fraction": None}        # what the page polls while a download runs


def start(ids):
    job.update(running=True, status={i: "queued" for i in ids}, detail="", fraction=None)

    def report(text, fraction=None):        # keeps the last fraction through steps that have none, such as unzipping
        job.update(detail=text, fraction=job["fraction"] if fraction is None else fraction)

    def on_status(id, status):
        job["status"][id] = status
        job.update(detail="", fraction=None)

    def work():
        downloads.run(ids, report=report, on_status=on_status)
        job.update(running=False, detail="")

    threading.Thread(target=work, daemon=True).start()


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            self.reply(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/state":
            self.reply(200, {"raw_dir": str(downloads.RAW), "datasets": downloads.listing(), **job})
        else:
            self.reply(404, {"error": "not found"})

    def do_POST(self):
        if self.headers.get("Origin") not in (None, f"http://{self.headers['Host']}"):
            return self.reply(403, {"error": "requests from other sites are not allowed"})
        if self.path == "/api/download":
            ids = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or "{}").get("ids", [])
            if job["running"]:
                return self.reply(409, {"error": "a download is already running"})
            if not ids or any(i not in downloads.DATASETS for i in ids):
                return self.reply(400, {"error": "unknown or empty dataset selection"})
            start(ids)
            self.reply(202, {})
        elif self.path == "/api/cancel":
            downloads.STOP.set()
            self.reply(202, {})
        else:
            self.reply(404, {"error": "not found"})

    def log_message(self, *args):       # progress is shown on the page; keep the terminal quiet
        pass


def main():
    p = argparse.ArgumentParser(description="Web page for downloading the raw datasets.")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--no-browser", action="store_true", help="don't open a browser tab")
    a = p.parse_args()

    server = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    url = f"http://127.0.0.1:{a.port}"
    print(f"Download page: {url}   (Ctrl+C to stop)")
    if not a.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
