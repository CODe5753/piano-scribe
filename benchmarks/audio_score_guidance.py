"""Engrave a full piano performance with a score clock estimated directly from the waveform.

Run in the Piano Scribe environment. The Sync Toolbox feature extractor runs in its
separate, pinned script environment. The gold edition is never an argument.
"""

import argparse
import csv
import json
import subprocess
from pathlib import Path

import numpy as np
from duet.midi import read_performance_midi
from music21 import converter

from piano_scribe.reference import (
    _decorated_attacks,
    _nearby,
    _warp,
    _write,
    read_guide,
)
from piano_scribe.reference_multistaff import multistaff_readings
from piano_scribe.render import write_pdf


def project(wav, midi, edition, directory):
    score = converter.parse(edition, forceSource=True)
    if len(score.parts) == 2:
        guide = read_guide(score)
    else:
        readings = list(multistaff_readings(score, certified_solo_piano=True))
        if len(readings) != 1:
            raise ValueError("This experiment requires one unambiguous staff reading in the supplied edition.")
        guide = readings[0].guide
    directory.mkdir(parents=True, exist_ok=True)
    chart = directory / "sync-guide.csv"
    with chart.open("w") as stream:
        writer = csv.writer(stream)
        writer.writerow(["start", "duration", "pitch"])
        writer.writerows(zip(guide.onsets, guide.ends - guide.onsets, guide.pitches))
    clock = directory / "sync-clock.npz"
    script = Path(__file__).with_name("audio_score_sync_trial.py")
    subprocess.run(["uv", "run", "--script", str(script), str(wav), str(chart), str(clock)], check=True)
    with np.load(clock) as raw:
        anchors = raw["seconds"], raw["quarters"]
        tuning = int(raw["tuning"])
    data = read_performance_midi(midi)
    pitches, seconds = data["ref_pitch"], data["ref_onset"]
    matched = _nearby(pitches, _warp(seconds, anchors), guide)
    decorations = _decorated_attacks(pitches, seconds, guide, matched, anchors)
    xml = directory / "sync.musicxml"
    _write(data, guide, (matched, anchors, decorations), xml, wav.stem)
    pages = write_pdf(xml, xml.with_suffix(".pdf"), title=wav.stem)
    result = {"pages": pages, "matched_to_guide": len(matched), "attacks": len(pitches),
              "score_heads": len(guide.pitches), "tuning_cents": tuning, "anchors": len(anchors[0])}
    (directory / "sync.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("wav", "midi", "edition", "directory"):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    project(args.wav, args.midi, args.edition, args.directory)
