# /// script
# requires-python = ">=3.11,<3.12"
# dependencies = ["mir-eval==0.8.2", "music21==9.9.1", "pretty-midi==0.2.11.post0", "remotezip==0.12.3"]
# ///
"""Find repeated passages by unique, unchanged runs of ten keys in the piano sensor data."""

import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
from itertools import chain
from pathlib import Path

from music21 import converter, stream
from smd import performance_events, written_events


def chord_order(performance):
    chords = []
    for note in performance:
        if not chords or note.onset - chords[-1][0].onset > 0.030:
            chords.append([])
        chords[-1].append(note)
    return list(chain.from_iterable(sorted(chord, key=lambda n: n.pitch) for chord in chords))


def visits(edition, midi, first_bar, last_bar):
    written, _ = written_events(edition, full_edition=True)
    written = sorted(written, key=lambda n: (n.onset, n.pitch))
    performance = chord_order(performance_events(midi, None))
    part = converter.parse(str(edition), forceSource=True).parts[0]
    first_attack = min(obj.offset for obj in part.flatten().notes)
    bars = {measure.number: float(measure.offset) - first_attack
            for measure in part.getElementsByClass(stream.Measure)}
    ons = [note.onset for note in written]
    first = bisect_left(ons, bars[first_bar])
    last = bisect_left(ons, bars.get(last_bar + 1, float('inf')))
    width = 10

    def windows(notes):
        pitches = [note.pitch for note in notes]
        return [tuple(pitches[i:i + width]) for i in range(len(notes) - width + 1)]

    score_windows = windows(written)
    multiplicity = Counter(score_windows)
    sensor_index = defaultdict(list)
    for j, pitches in enumerate(windows(performance)):
        sensor_index[pitches].append(j)
    offsets = []
    for i in range(first, last - width + 1):
        pitches = score_windows[i]
        if multiplicity[pitches] == 1:
            offsets.extend((j - (i - first), i, j) for j in sensor_index[pitches])
    # Missing notes and rolls cause small changes in note-index offset. Multiple
    # distinct anchors support each visit; isolated coincidences are discarded.
    clusters = []
    for item in sorted(offsets):
        if not clusters or item[0] - clusters[-1][-1][0] > 14:
            clusters.append([])
        clusters[-1].append(item)
    for cluster in clusters:
        anchors = len({i for _, i, _ in cluster})
        if anchors >= 3:
            indices = [j for _, _, j in cluster]
            yield anchors, min(performance[j].onset for j in indices), max(performance[j].onset for j in indices)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('edition', type=Path)
    parser.add_argument('sensor_midi', type=Path)
    parser.add_argument('first_bar', type=int)
    parser.add_argument('last_bar', type=int)
    args = parser.parse_args()
    for count, start, end in visits(args.edition, args.sensor_midi, args.first_bar, args.last_bar):
        print(f'{count} unique anchors between {start:.1f} and {end:.1f} seconds')
