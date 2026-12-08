"""Loopback browser interface to the same transcription CLI used in the terminal."""

import argparse
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from .source import youtube_url

FORMATS = {
    ".wav",
    ".flac",
    ".mp3",
    ".m4a",
    ".ogg",
    ".aiff",
    ".aif",
    ".mp4",
    ".mov",
    ".webm",
    ".mid",
    ".midi",
    ".mkv",
    ".aac",
}
OUTPUTS = {
    "score.pdf": "application/pdf",
    "score.musicxml": "application/vnd.recordare.musicxml+xml",
    "performance.mid": "audio/midi",
}


class Studio(ThreadingHTTPServer):
    def __init__(self, port, output=None):
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = f"http://{self.host}"
        self.token = secrets.token_urlsafe(32)
        self.busy = threading.Lock()
        self.state = {"status": "idle"}
        self.results = {}
        self.output = output

    def convert(self, source, scratch):
        try:
            command = [sys.executable, "-u", "-m", "piano_scribe.cli"]
            if self.output is not None:
                command.extend(["-o", str(self.output)])
            with subprocess.Popen(
                [*command, "--", source],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            ) as child:
                last = ""
                for line in child.stdout:
                    last = line.strip() or last
                    if match := re.match(r"\[([1-4])/4\]", line):
                        self.state = {"status": "running", "step": int(match[1])}
                if (
                    child.wait()
                    or Path(last).name != "score.pdf"
                    or not Path(last).is_file()
                ):
                    raise ValueError(last[-700:] or "The score could not be created.")
            folder = Path(last).parent
            key = secrets.token_urlsafe(16)
            self.results[key] = folder
            display_folder = folder
            if folder.is_relative_to(Path.home()):
                display_folder = Path("~") / folder.relative_to(Path.home())
            self.state = {"status": "done", "key": key, "folder": str(display_folder)}
        except (OSError, ValueError) as exc:
            self.state = {"status": "error", "message": str(exc)}
        finally:
            try:
                scratch.cleanup()
            finally:
                self.busy.release()


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body, kind):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def valid_host(self):
        if self.headers.get("Host") == self.server.host:
            return True
        self.send_error(403)
        return False

    def do_GET(self):
        if not self.valid_host():
            return
        if self.path == "/":
            page = Path(__file__).with_name("studio.html").read_text(encoding="utf8")
            return self.reply(
                200,
                page.replace("{{TOKEN}}", self.server.token).encode(),
                "text/html; charset=utf-8",
            )
        if (
            self.path == "/status"
            and self.headers.get("X-Studio-Key") == self.server.token
        ):
            return self.reply(
                200, json.dumps(self.server.state).encode(), "application/json"
            )
        parts = self.path.split("/")
        if (
            len(parts) == 4
            and parts[1] == "result"
            and parts[2] in self.server.results
            and parts[3] in OUTPUTS
        ):
            path = self.server.results[parts[2]] / parts[3]
            if path.is_file():
                return self.reply(200, path.read_bytes(), OUTPUTS[parts[3]])
        self.send_error(404)

    def do_POST(self):
        if not self.valid_host():
            return
        if (
            self.headers.get("Origin") != self.server.origin
            or self.headers.get("X-Studio-Key") != self.server.token
        ):
            return self.send_error(403)
        if self.path not in {"/link", "/file"}:
            return self.send_error(404)
        if not self.server.busy.acquire(blocking=False):
            return self.reply(409, b"A transcription is already running.", "text/plain")
        scratch = None
        try:
            scratch = tempfile.TemporaryDirectory(prefix="piano-scribe-upload-")
            length = int(self.headers.get("Content-Length", 0))
            limit = 8192 if self.path == "/link" else 1024**3
            if not 0 < length <= limit:
                raise ValueError("Enter a link or choose a nonempty file up to 1 GiB.")
            if self.path == "/link":
                try:
                    source = youtube_url(self.rfile.read(length).decode().strip())
                except ValueError as exc:
                    raise ValueError("Enter a YouTube video link.") from exc
                if not source:
                    raise ValueError("Enter a YouTube video link.")
            else:
                name = unquote(self.headers.get("X-Filename", ""))
                suffix = Path(name).suffix.lower()
                if suffix not in FORMATS:
                    raise ValueError("Choose an audio, video or MIDI file.")
                stem = (
                    re.sub(r"[^\w -]", "_", Path(name).stem)[:80].strip() or "Recording"
                )
                path = Path(scratch.name) / (stem + suffix)
                if os.name == "nt" and path.is_reserved():
                    path = path.with_name("_" + path.name)
                with path.open("wb") as stream:
                    while length:
                        chunk = self.rfile.read(min(length, 1024**2))
                        if not chunk:
                            raise ValueError("Upload interrupted.")
                        stream.write(chunk)
                        length -= len(chunk)
                source = str(path)
            self.server.state = {"status": "running", "step": 1}
            threading.Thread(target=self.server.convert, args=(source, scratch)).start()
        except (OSError, ValueError, RuntimeError) as exc:
            self.server.state = {"status": "error", "message": str(exc)}
            try:
                if scratch is not None:
                    scratch.cleanup()
            finally:
                self.server.busy.release()
            return self.reply(400, str(exc).encode(), "text/plain; charset=utf-8")
        self.reply(202, b"{}", "application/json")

    def log_message(self, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description="Open Piano Scribe in your browser.")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument(
        "-o", "--output", type=Path, help="Parent folder for generated scores"
    )
    args = parser.parse_args()
    with Studio(args.port, args.output) as server:
        print(server.origin, flush=True)
        if not args.no_browser:
            webbrowser.open(server.origin)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
