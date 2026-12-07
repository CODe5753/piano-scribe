# /// script
# requires-python = ">=3.11"
# dependencies = ["remotezip==0.12.3"]
# ///
"""Acquire the registered full inputs and grades with individual HTTP or ZIP range requests."""

import argparse
import hashlib
import json
import shutil
import subprocess
from contextlib import ExitStack
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen

from remotezip import RemoteZip


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def pcm_digest(path):
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a:0", "-c:a", "copy",
           "-f", "hash", "-hash", "sha256", "-"]
    return subprocess.check_output(cmd, text=True).strip().split("=", 1)[1].lower()


def verify(path, expected):
    actual = digest(path)
    if actual != expected:
        raise ValueError(f"{path}: expected SHA-256 {expected}, saw {actual}")


def fetch(case, base):
    base.mkdir(parents=True, exist_ok=True)
    with ExitStack() as resources:
        archives = {}
        for asset in case["assets"]:
            dest = base / asset["file"]
            if dest.is_file():
                verify(dest, asset["sha256"])
                continue
            with NamedTemporaryFile(dir=base, delete=False) as temp:
                pending = Path(temp.name)
                try:
                    if "zip" in asset:
                        url = asset["zip"]
                        if url not in archives:
                            archives[url] = resources.enter_context(RemoteZip(url, timeout=90))
                        source = archives[url].open(asset["member"])
                    else:
                        req = Request(asset["url"], headers={"User-Agent": "Piano-Scribe-Research/1.0"})
                        source = urlopen(req, timeout=90)
                    with source:
                        shutil.copyfileobj(source, temp)
                    temp.flush()
                    verify(pending, asset["sha256"])
                    pending.replace(dest)
                finally:
                    pending.unlink(missing_ok=True)
    audio = base / "input.wav"
    original = base / "original.mp3"
    if original.is_file() and not audio.exists():
        with NamedTemporaryFile(suffix=".wav", dir=base, delete=False) as temp:
            pending = Path(temp.name)
        try:
            subprocess.run(["ffmpeg", "-v", "error", "-i", str(original), "-map_metadata", "-1",
                            "-c:a", "pcm_s16le", "-y", str(pending)], check=True)
            if pcm_digest(pending) != case["native_pcm_sha256"]:
                raise ValueError(f"{original}: full decoded samples differ from registered WAV")
            pending.replace(audio)
        finally:
            pending.unlink(missing_ok=True)
    if pcm_digest(audio) != case["native_pcm_sha256"]:
        raise ValueError(f"{audio}: native audio samples differ from registered input")
    (base / "mask.json").write_text(json.dumps(case["catalogue_mask"], indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=Path("benchmarks/expanded-audio-assets.json"))
    parser.add_argument("--cache", type=Path, default=Path(".benchmark-cache/expanded-audio"))
    parser.add_argument("--case", type=int, action="append", help="case number, repeatable; default all")
    args = parser.parse_args()
    for row in json.loads(args.manifest.read_text())["cases"]:
        if args.case and row["case"] not in args.case:
            continue
        fetch(row, args.cache / f"c{row['case']}")
        print(f"Case {row['case']} verified.", flush=True)
