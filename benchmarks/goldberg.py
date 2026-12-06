# /// script
# requires-python = ">=3.11,<3.12"
# dependencies = ["mido==1.3.3", "mir-eval==0.8.2", "music21==9.9.1", "pretty-midi==0.2.11.post0", "remotezip==0.12.3"]
# ///
"""Score an entire concert recording against an independently engraved edition."""

import argparse
import hashlib
import json
from pathlib import Path

import mido
from smd import Event, matching, metric, written_events

MIDI_SHA256 = "9750c1fee267637e2a0301441f7b3bf3e92d85063c347ba39603f1f272665ced"


def gold(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != MIDI_SHA256:
        raise ValueError("Expected the JD Erickson / Mutopia 980 reference MIDI.")
    midi = mido.MidiFile(path)
    tick = 0
    notes = []
    for event in mido.merge_tracks(midi.tracks):
        tick += event.time
        if event.type == "note_on" and event.velocity:
            q = tick / midi.ticks_per_beat
            notes.append((q, event.note))
    # Mutopia's LilyPond score has two 16-measure sections in 3/4, each
    # marked repeat-volta 2. Its published MIDI encodes each section once.
    result = []
    for start, shift in ((0, 0), (0, 48), (48, 48), (48, 96)):
        for q, pitch in notes:
            if start <= q < start + 48:
                result.append(Event(q + shift, q + shift + 0.25, pitch))
    return sorted(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mutopia_midi", type=Path)
    parser.add_argument("scores", nargs="+", type=Path)
    args = parser.parse_args()
    reference = gold(args.mutopia_midi)
    for score in args.scores:
        predicted, _ = written_events(score)
        pairs = matching(reference, predicted, 1 / 16)
        print(json.dumps(dict(score=str(score), **metric(len(reference), len(predicted), pairs)), ensure_ascii=False))


if __name__ == "__main__":
    main()
