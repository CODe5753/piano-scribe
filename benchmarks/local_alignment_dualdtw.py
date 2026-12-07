"""Compare Parangonar's published DualDTW aligner on the same guide, MIDI and engraver."""

import argparse
import json
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import numpy as np
from duet.midi import read_performance_midi
from music21 import converter

from piano_scribe.reference import _anchors, _decorated_attacks, _write, read_guide
from piano_scribe.reference_multistaff import VERIFIED_MULTISTAFF, multistaff_readings


def compare(midi, source, output):
    from hashlib import file_digest

    from parangonar import DualDTWNoteMatcher

    score = converter.parse(str(source), forceSource=True)
    if len(score.parts) == 2:
        guide = read_guide(score)
    else:
        with source.open("rb") as handle:
            verified = file_digest(handle, "sha256").hexdigest() in VERIFIED_MULTISTAFF
        reading, = multistaff_readings(score, certified_solo_piano=verified)
        guide = reading.guide
    data = read_performance_midi(midi)
    score_notes = np.zeros(len(guide.pitches), dtype=[
        ("id", "i8"), ("pitch", "i4"), ("onset_beat", "f8"), ("duration_beat", "f8"), ("is_grace", "?"),
    ])
    score_notes["id"] = np.arange(len(score_notes))
    score_notes["pitch"] = guide.pitches
    score_notes["onset_beat"] = guide.onsets
    score_notes["duration_beat"] = guide.ends - guide.onsets
    notes = np.zeros(len(data["ref_pitch"]), dtype=[
        ("id", "i8"), ("pitch", "i4"), ("onset_sec", "f8"), ("duration_sec", "f8"),
    ])
    notes["id"] = np.arange(len(notes))
    notes["pitch"] = data["ref_pitch"]
    notes["onset_sec"] = data["ref_onset"]
    notes["duration_sec"] = data["ref_offset"] - data["ref_onset"]
    start = perf_counter()
    rows = DualDTWNoteMatcher()(score_notes, notes)
    elapsed = perf_counter() - start
    matched = {int(row["performance_id"]): int(row["score_id"]) for row in rows if row["label"] == "match"}
    assert len(matched) == len(set(matched.values()))
    assert all(notes["pitch"][p] == guide.pitches[g] for p, g in matched.items())
    anchors = _anchors(matched.items(), data["ref_onset"], guide.onsets)
    decorated = _decorated_attacks(data["ref_pitch"], data["ref_onset"], guide, matched, anchors)
    details = _write(data, guide, (matched, anchors, decorated), output, "DualDTW")
    print(json.dumps({
        "parangonar": version("parangonar"), "alignment_seconds": round(elapsed, 2), "reference": len(score_notes),
        "detected": len(notes), "matched": len(matched), "graces": len(decorated), "measures": details["measures"],
    }))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("midi", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    compare(args.midi, args.source, args.output)
