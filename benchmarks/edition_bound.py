# /// script
# requires-python = ">=3.11,<3.12"
# dependencies = ["mir-eval==0.8.2", "music21==9.9.1", "pretty-midi==0.2.11.post0", "remotezip==0.12.3"]
# ///
"""Bound the average F1 one score could receive against two editions of the same work."""

import argparse
from collections import defaultdict
from pathlib import Path

from smd import written_events


def onsets_by_pitch(events):
    result = defaultdict(list)
    for event in events:
        result[event.pitch].append(event.onset)
    return {key: sorted(values) for key, values in result.items()}


def shared_heads(first, second, tolerance):
    a, b = onsets_by_pitch(first), onsets_by_pitch(second)
    matches = 0
    for pitch in a.keys() & b.keys():
        x, y = a[pitch], b[pitch]
        i = j = 0
        while i < len(x) and j < len(y):
            if x[i] < y[j] - tolerance:
                i += 1
            elif y[j] < x[i] - tolerance:
                j += 1
            else:
                matches += 1
                i += 1
                j += 1
    return matches


def bound(first, second, tolerance=1 / 16):
    a, b = sorted((len(first), len(second)))
    # The main scorer rounds times to four decimals. Widen this necessary
    # condition to allow both comparisons their rounding error.
    common = shared_heads(first, second, 2 * tolerance + 0.0002)
    upper = 0.0
    for n in range(a + b + 1):
        # Each predicted note can match once in each edition. At most 'common'
        # notes can match both, so the two match counts sum to at most n+common.
        # Give the smaller denominator its maximum share for a safe upper bound.
        matched_a = min(n, a)
        matched_b = min(n, b, n + common - matched_a)
        upper = max(upper, matched_a / (a + n) + matched_b / (b + n))
    return {"edition_heads": [len(first), len(second)], "possible_shared_heads": common,
            "mean_f1_upper_bound": upper}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("edition", nargs=2, type=Path)
    args = parser.parse_args()
    print(bound(*(written_events(path, full_edition=True)[0] for path in args.edition)))
