import json
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from piano_scribe.gui import Studio


def test_studio_validates_requests_before_transcribing():
    with Studio(0) as studio:
        thread = threading.Thread(target=studio.serve_forever)
        thread.start()
        try:
            headers = {"Origin": studio.origin, "X-Studio-Key": studio.token}
            cases = [("/link", b"not a video", headers, 400),
                     ("/file", b"test", {**headers, "X-Filename": "test.txt"}, 400),
                     ("/link", b"test", {**headers, "Origin": "https://example.org"}, 403)]
            for path, body, request_headers, status in cases:
                request = Request(studio.origin + path, data=body, headers=request_headers)
                with pytest.raises(HTTPError) as error:
                    urlopen(request, timeout=5)
                assert error.value.code == status
            with urlopen(Request(studio.origin + "/status", headers=headers), timeout=5) as response:
                assert json.load(response)["status"] == "error"
            with urlopen(studio.origin, timeout=5) as response:
                assert studio.token.encode() in response.read()
        finally:
            studio.shutdown()
            thread.join()


def test_uploaded_midi_produces_downloadable_score(tmp_path, monkeypatch):
    from io import BytesIO
    from pathlib import Path
    import time

    from pypdf import PdfReader

    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("HF_HOME", str(tmp_path / "model-cache"))
    midi = Path(__file__).resolve().parents[1] / "docs/examples/four-notes.mid"
    with Studio(0, output=tmp_path) as studio:
        thread = threading.Thread(target=studio.serve_forever)
        thread.start()
        try:
            headers = {"Origin": studio.origin, "X-Studio-Key": studio.token, "X-Filename": midi.name}
            request = Request(studio.origin + "/file", data=midi.read_bytes(), headers=headers)
            with urlopen(request, timeout=5) as response:
                assert response.status == 202
            deadline = time.monotonic() + 180
            while time.monotonic() < deadline:
                with urlopen(Request(studio.origin + "/status", headers=headers), timeout=5) as response:
                    state = json.load(response)
                if state["status"] != "running":
                    break
                time.sleep(0.25)
            assert state["status"] == "done", state
            prefix = studio.origin + "/result/" + state["key"] + "/"
            with urlopen(prefix + "score.pdf", timeout=5) as response:
                assert len(PdfReader(BytesIO(response.read())).pages) == 1
            with urlopen(prefix + "score.musicxml", timeout=5) as response:
                assert b"score-partwise" in response.read()
            with urlopen(prefix + "performance.mid", timeout=5) as response:
                assert response.read().startswith(b"MThd")
        finally:
            studio.shutdown()
            thread.join()


def test_desktop_launcher_starts_installed_gui(tmp_path):
    import shutil
    import subprocess
    import sys
    from pathlib import Path

    if not shutil.which("uv"):
        pytest.skip("The source-checkout launchers require uv")
    root = Path(__file__).resolve().parents[1]
    if sys.platform == "win32":
        command = ["cmd.exe", "/d", "/c", "call", str(root / "Open Piano Scribe.cmd"), "--help"]
    else:
        extension = "command" if sys.platform == "darwin" else "sh"
        command = ["/bin/sh", str(root / f"Open Piano Scribe.{extension}"), "--help"]
    result = subprocess.run(command, cwd=tmp_path, input=b"", capture_output=True, timeout=60)
    assert result.returncode == 0, result.stderr
    assert b"--no-browser" in result.stdout
