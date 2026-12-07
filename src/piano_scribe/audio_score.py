"""Write a second, independently inferred piano score from the waveform using Rubato."""

import csv
import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from urllib.request import Request, urlopen

from lxml import etree

from .paths import CACHE

RUBATO_VERSION = "0.3.1"
RUBATO_REVISION = "3aa170555dc36d6c6265a0a589e7ef3cd4f15773"
RUBATO_PACKAGE = f"rubato-transcription @ git+https://github.com/nctamer/rubato-transcription.git@{RUBATO_REVISION}"
WEIGHTS_URL = "https://github.com/nctamer/rubato-transcription/releases/download/v1/rubato.ckpt"
WEIGHTS_SHA256 = "131649ff95b80713bd327b63d37b2771e1175b3c1c9aa4242a783c67bf27b1fc"


def _weights(directory):
    directory.mkdir(parents=True, exist_ok=True)
    saved = directory / "rubato-v1.ckpt"
    if saved.is_file():
        with saved.open("rb") as stored:
            if hashlib.file_digest(stored, "sha256").hexdigest() == WEIGHTS_SHA256:
                return saved
    print("Rubato 모델(816 MB)을 받습니다.", file=sys.stderr, flush=True)
    temporary = None
    try:
        request = Request(WEIGHTS_URL, headers={"User-Agent": "Piano-Scribe"})
        with urlopen(request, timeout=45) as source, NamedTemporaryFile(dir=directory, delete=False) as dest:
            temporary = Path(dest.name)
            digest = hashlib.sha256()
            while chunk := source.read(1024 * 1024):
                dest.write(chunk)
                digest.update(chunk)
        if digest.hexdigest() != WEIGHTS_SHA256:
            raise ValueError("Rubato 모델의 SHA-256이 공식 배포본과 다릅니다.")
        os.replace(temporary, saved)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return saved


def _run_tool(prefix, command, *args):
    # uv isolates the tools. An inherited PYTHONPATH would still be honored by
    # Python console scripts and could import packages from the host application.
    env = {key: val for key, val in os.environ.items() if key not in {"PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"}}
    env["PYTHONUTF8"] = "1"
    result = subprocess.run([*prefix, command, *args], env=env, stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE, encoding="utf-8", errors="replace", check=False)
    if result.returncode:
        diagnostic = result.stderr.strip()[-1800:]
        raise ValueError(f"{command} 종료 코드 {result.returncode}. {diagnostic}")


def _bar_boundaries(transcript, beat_times, count):
    # The public beats CSV contains stamped downbeats. The final release of the
    # last bar has no following downbeat, so retain the transcript's last stamp.
    stamp = re.compile(r"<\|(\d+(?:\.\d+)?)\|>")
    seconds = stamp.findall(transcript)
    if not seconds:
        return [None] * (count + 1)
    if len(beat_times) == count:
        return [*beat_times, float(seconds[-1])]
    # If a barline has no stamp, the previous stamped position supplies its time.
    # Read only InterMo's documented bar, interval and timestamp delimiters.
    bars = [b for b in re.split(r"(?:^|\s)\|(?=[^>]|$)", transcript) if b.strip()]
    if len(bars) != count:
        return [None] * (count + 1)
    times = []
    previous = float(seconds[0])
    for bar in bars:
        opening = re.split(r"(?:^|\s)\d+(?:/\d+)?(?=<|\s|$)", bar, maxsplit=1)[0]
        at_start = stamp.findall(opening)
        times.append(float(at_start[-1]) if at_start else previous)
        stamps = stamp.findall(bar)
        if stamps:
            previous = float(stamps[-1])
    return [*times, previous]


def _label_score(raw_xml, transcript, beats_csv, dest, title):
    # rubato-convert exposes a hidden event clock or --no-tempo. Publish the
    # historical, visible per-bar tempi from its time-stamped score and beat CSV.
    doc = etree.parse(raw_xml, etree.XMLParser(remove_blank_text=True, no_network=True))
    root = doc.getroot()
    work = etree.Element("work")
    etree.SubElement(work, "work-title").text = title
    root.insert(0, work)
    bars = root.findall("part/measure")
    with beats_csv.open(encoding="utf-8", newline="") as stream:
        beats = [float(row["time"]) for row in csv.DictReader(stream) if row["is_downbeat"] == "1"]
    times = _bar_boundaries(transcript.read_text(encoding="utf-8"), beats, len(bars))
    divisions, previous = 1, None
    for bar, start, stop in zip(bars, times[:-1], times[1:], strict=True):
        divisions = int(bar.findtext("attributes/divisions", str(divisions)))
        if start is None or stop is None or stop - start <= 0.001:
            continue
        cursor = extent = 0
        for event in bar:
            duration = int(event.findtext("duration", "0"))
            if event.tag == "backup":
                cursor -= duration
            elif event.tag == "forward" or (event.tag == "note" and event.find("chord") is None):
                cursor += duration
                extent = max(extent, cursor)
        if not extent:
            continue
        bpm = 60 * (extent / divisions) / (stop - start)
        if previous is not None and abs(bpm - previous) <= previous * 0.1:
            continue
        mark = etree.Element("direction", placement="above")
        metronome = etree.SubElement(etree.SubElement(mark, "direction-type"), "metronome", parentheses="no")
        etree.SubElement(metronome, "beat-unit").text = "quarter"
        etree.SubElement(metronome, "per-minute").text = str(round(bpm))
        etree.SubElement(mark, "staff").text = "1"
        etree.SubElement(mark, "sound", tempo=f"{bpm:.2f}")
        attributes = bar.find("attributes")
        bar.insert(bar.index(attributes) + 1 if attributes is not None else 0, mark)
        previous = bpm
    doc.write(str(dest), encoding="UTF-8", xml_declaration=True, standalone=False, pretty_print=True)


def write_audio_score(wav, xml, title):
    import torch

    from .notation import _audit

    uv = shutil.which("uv")
    if not uv:
        raise ValueError("Rubato 비교 실행에는 uv가 필요합니다.")
    device = "mps" if sys.platform == "darwin" and torch.backends.mps.is_available() else "cpu"
    prefix = [uv, "tool", "run", "--isolated", "--python", "3.11", "--from", RUBATO_PACKAGE,
              "--with", "torch==2.8.0", "--with", "numpy==2.4.6", "--with", "scipy==1.17.1"]
    if sys.platform != "darwin":
        prefix.extend(["--torch-backend", "cpu"])
    weights = _weights(CACHE / "models")
    with TemporaryDirectory(prefix=".rubato-", dir=xml.parent) as temporary:
        scratch = Path(temporary).resolve()
        _run_tool(prefix, "rubato", weights, wav.resolve(), "--mode", "score", "--device", device,
                  "--slots", "5", "--enc-batch", "2", "--out-dir", scratch)
        transcript = scratch / f"{wav.stem}.score.txt"
        raw_xml = scratch / "notes.musicxml"
        beats = scratch / "beats.csv"
        _run_tool(prefix, "rubato-convert", "score", transcript, raw_xml, "--no-tempo")
        _run_tool(prefix, "rubato-convert", "score", transcript, beats)
        final_xml = scratch / "final.musicxml"
        _label_score(raw_xml, transcript, beats, final_xml, title)
        _, detail = _audit(final_xml)
        if not detail["score_notes"]:
            raise ValueError("Rubato의 출력에 음표가 없습니다.")
        final_xml.replace(xml)
    return dict(detail, engine="Rubato", device=device, weights_sha256=WEIGHTS_SHA256,
                version=RUBATO_VERSION, revision=RUBATO_REVISION)
