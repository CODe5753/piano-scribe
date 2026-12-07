"""Replay all previously public multistaff ASAP performances with strict, relaxed and local matching."""

import argparse
import json
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pretty_midi
from duet.midi import read_performance_midi
from multistaff_corpus import DIRECTORIES
from music21 import converter

from piano_scribe import reference as ref
from piano_scribe.reference_multistaff import multistaff_readings


@contextmanager
def relaxed_windows():
    def relaxed(ids, n):
        mask = np.zeros(n, dtype=bool)
        mask[list(ids)] = True
        edge = min(n, 24)
        return min(mask[:edge].mean(), mask[-edge:].mean()) >= 0.72 and all(
            part.mean() >= 0.60 for part in np.array_split(mask, max(1, n // 96))
        )

    with patch.object(ref, "_covered", relaxed), patch.object(ref, "recover_passages", return_value=None):
        yield


def select(data, readings):
    choices = []
    for reading in readings:
        guide, aligned = ref._match_route(data, reading.guide, reading.repeat_part)
        if aligned and reading.auxiliary_supported(aligned[0], guide.measure_map or None):
            choices.append((not guide.local_passages, ref._rank(data, guide, aligned), guide, aligned))
    if choices:
        return max(choices, key=lambda choice: choice[:2])
    return None


def read_beats(path):
    rows = [row.split("\t") for row in path.read_text().splitlines() if row.strip()]
    return np.array([float(row[0]) for row in rows]), [row[-1].strip().split(",")[0] for row in rows]


def annotated_downbeats(midi, candidate):
    guide, (_, anchors, _) = candidate[2:]
    annotation = midi.with_name(f"{midi.stem}_annotations.txt")
    if not annotation.exists() or guide.measure_map:
        return None
    score_times, score_kinds = read_beats(midi.with_name("midi_score_annotations.txt"))
    played_times, played_kinds = read_beats(annotation)
    if score_kinds != played_kinds:
        return None
    score_midi = pretty_midi.PrettyMIDI(str(midi.with_name("midi_score.mid")))
    down = np.array(score_kinds) == "db"
    score_q = np.array([score_midi.time_to_tick(t) / score_midi.resolution for t in score_times[down]])
    bars = np.array([m.start / guide.ticks for m in guide.bars])
    # MIDI and XML exports can have cumulatively different bar lengths. Compare
    # only markers which the score MIDI itself places on a written bar line.
    distances = abs(bars[None, :] - score_q[:, None])
    indices = np.argmin(distances, axis=1)
    on_bar = np.min(distances, axis=1) <= 1 / 48
    if np.mean(on_bar) < 0.98 or np.any(np.diff(indices[on_bar]) <= 0):
        return None
    actual = played_times[down][on_bar]
    predicted = np.interp(score_q[on_bar], anchors[1], anchors[0])
    error = abs(actual - predicted)
    return {"paired": len(error), "annotated": len(score_q), "within_100ms": int(np.sum(error <= 0.1)),
            "median_abs_seconds": round(float(np.median(error)), 4)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asap", type=Path)
    parser.add_argument("--piece", choices=DIRECTORIES)
    args = parser.parse_args()
    for name in (args.piece,) if args.piece else DIRECTORIES:
        directory = args.asap / name
        score = converter.parse(str(directory / "xml_score.musicxml"), forceSource=True)
        readings = list(multistaff_readings(score, certified_solo_piano=True))
        for midi in sorted(directory.glob("*.mid")):
            if midi.name == "midi_score.mid":
                continue
            data = read_performance_midi(midi)
            selected = select(data, readings)
            # The production selector gives every strict route precedence.
            strict = bool(selected and selected[0])
            if strict:
                relaxed = True
            else:
                with relaxed_windows():
                    relaxed = select(data, readings) is not None
            row = {"piece": name, "midi": midi.name, "attacks": len(data["ref_pitch"]),
                   "strict": strict, "relaxed_60": relaxed, "local": bool(selected)}
            if selected:
                guide, aligned = selected[2:]
                row.update({"matched": len(aligned[0]), "ornaments": len(aligned[2]),
                            "passages": [asdict(p) for p in guide.local_passages],
                            "annotated_downbeats": annotated_downbeats(midi, selected)})
            print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
