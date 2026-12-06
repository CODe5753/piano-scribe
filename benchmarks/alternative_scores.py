# /// script
# requires-python = ">=3.11,<3.12"
# dependencies = [
#   "mido==1.3.3",
#   "mir-eval==0.8.2",
#   "music21==9.9.1",
#   "pretty-midi==0.2.11.post0",
#   "remotezip==0.12.3",
# ]
# ///
"""Compare a quantized score MIDI or MusicXML with a printed edition on the SMD metric.

The input must contain *quantized score ticks*. A performed MIDI's default tempo map
cannot represent its printed quarter positions. Only note-on messages are needed
here, so pedal, shortened releases and voice-to-channel conventions do not affect
the comparison. Run with uv for the same pinned dependencies as smd.py.
"""

import argparse
import json
from pathlib import Path

import mido
from smd import PIECES, Event, matching, metric, written_events


def midi_attacks(path: Path) -> list[Event]:
    midi = mido.MidiFile(path)
    if midi.ticks_per_beat <= 0:
        raise ValueError("Expected musical ticks per quarter in the quantized MIDI.")
    attacks = []
    for track in midi.tracks:
        ticks = 0
        for message in track:
            ticks += message.time
            if message.type == "note_on" and message.velocity and message.channel != 9:
                attacks.append((ticks, message.note))
    if not attacks:
        raise ValueError(f"No pitched attacks in {path}.")
    origin = min(tick for tick, _ in attacks)
    events = []
    for tick, pitch in sorted(attacks):
        quarter = (tick - origin) / midi.ticks_per_beat
        # mir_eval requires positive-length intervals even in onset-only mode.
        events.append(Event(quarter, quarter + 1 / midi.ticks_per_beat, pitch))
    return events


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--piece", choices=PIECES, required=True)
    parser.add_argument("edition", type=Path, help="First-edition .krn or MusicXML from smd.py prepare")
    parser.add_argument("quantized_score", type=Path, nargs="+", help="Score MIDI or MusicXML")
    args = parser.parse_args()
    quarters = PIECES[args.piece].first_16_bars_quarters
    reference, _ = written_events(args.edition)
    reference = [note for note in reference if note.onset < quarters]
    for path in args.quantized_score:
        draft = midi_attacks(path) if path.suffix.lower() in {".mid", ".midi"} else written_events(path)[0]
        predicted = [note for note in draft if note.onset < quarters]
        pairs = matching(reference, predicted, 1 / 16)
        print(json.dumps({
            "path": str(path),
            "quarters": quarters,
            "pitch_and_written_onset": metric(len(reference), len(predicted), pairs),
        }, ensure_ascii=False))


if __name__ == "__main__":
    main()
