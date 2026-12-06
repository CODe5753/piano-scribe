# /// script
# requires-python = ">=3.11,<3.12"
# dependencies = [
#   "mir-eval==0.8.2", "music21==9.9.1", "pretty-midi==0.2.11.post0",
#   "remotezip==0.12.3", "parangonar==3.4.1", "tqdm==4.67.1",
# ]
# ///
"""Audit differences between the edition and the instrument's own key events."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

import numpy as np
from parangonar import DualDTWNoteMatcher
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching
from smd import PIECES, metric, performance_events, pitch_ceiling, written_events


def align(printed, played):
    score = np.array(
        [(str(i), n.pitch, n.onset, n.end - n.onset, False) for i, n in enumerate(printed)],
        dtype=[("id", "U16"), ("pitch", "i4"), ("onset_beat", "f8"), ("duration_beat", "f8"), ("is_grace", "?")],
    )
    performance = np.array(
        [(str(i), n.pitch, n.onset, n.end - n.onset) for i, n in enumerate(played)],
        dtype=[("id", "U16"), ("pitch", "i4"), ("onset_sec", "f8"), ("duration_sec", "f8")],
    )
    aligned = DualDTWNoteMatcher()(score, performance)
    candidates = [(int(a["score_id"]), int(a["performance_id"])) for a in aligned if a["label"] == "match"]
    # A returned link may be repeated, including several links to one physical attack.
    # Find a one-to-one subset using only the links the sequence aligner actually proposed.
    valid = sorted({(i, j) for i, j in candidates if printed[i].pitch == played[j].pitch})
    if not valid:
        raise ValueError("The score and performance have no aligned keys.")
    rows, cols = zip(*valid)
    graph = coo_matrix((np.ones(len(valid), dtype=np.int8), (rows, cols)), shape=(len(printed), len(played)))
    matches = maximum_bipartite_matching(graph.tocsr(), perm_type="column")
    return [(i, int(j)) for i, j in enumerate(matches) if j >= 0]


def audit(piece, directory, playback_order=False, predicted_midi=None):
    printed, _ = written_events(directory / piece.edition, full_edition=True, playback_order=playback_order)
    played = performance_events(directory / f"{piece.recording}.mid", until=None)
    pairs = align(printed, played)
    score_ids = {i for i, _ in pairs}
    played_ids = {j for _, j in pairs}
    groups = defaultdict(list)
    for i, j in pairs:
        groups[printed[i].onset].append(played[j].onset)
    positions = sorted(groups)
    times = [median(groups[q]) for q in positions]
    boundary = piece.first_16_bars_quarters
    left, right = max(q for q in groups if q < boundary), min(q for q in groups if q >= boundary)
    # Separate two neighboring attacks, not individual keys within an arpeggiated chord.
    cutoff = (median(groups[left]) + median(groups[right])) / 2
    prefix_edition = [n for n in printed if n.onset < boundary]
    prefix_played = [n for n in played if n.onset < cutoff]
    prefix_pairs = [(i, j) for i, j in pairs if i < len(prefix_edition) and j < len(prefix_played)]
    multiplicity = Counter((n.onset, n.pitch) for n in printed)
    unmatched_printed = []
    for i, n in enumerate(printed):
        if i in score_ids:
            continue
        t = float(np.interp(n.onset, positions, times))
        unmatched_printed.append({
            "quarter": round(n.onset, 4), "pitch": n.pitch, "staff": n.staff,
            "printed_simultaneously_on_same_key": multiplicity[n.onset, n.pitch],
            "projected_sensor_seconds": round(t, 4),
            "same_key_within_50ms": [round(p.onset, 4) for p in played if p.pitch == n.pitch and abs(p.onset - t) <= 0.05],
        })
    report = {
        "piece": piece.recording,
        "reading_order": "expanded_repeats" if playback_order else "as_written",
        "sensor_pitch_count_ceiling": pitch_ceiling(printed, played),
        "score_assisted_matches": metric(len(printed), len(played), pairs),
        "extra_simultaneous_printed_voices": sum(count - 1 for count in multiplicity.values()),
        "first_16_bars": {
            "quarters": boundary, "estimated_sensor_cutoff_seconds": round(cutoff, 4),
            "pitch_count_ceiling_at_estimated_cutoff": pitch_ceiling(prefix_edition, prefix_played),
            "score_assisted_matches": metric(len(prefix_edition), len(prefix_played), prefix_pairs),
            "extra_simultaneous_printed_voices": sum(count - 1 for (q, _), count in multiplicity.items() if q < boundary),
        },
        "unmatched_printed": unmatched_printed,
        "unmatched_played": [
            {"seconds": round(n.onset, 4), "pitch": n.pitch} for j, n in enumerate(played) if j not in played_ids
        ],
    }
    if predicted_midi is not None:
        predicted = performance_events(predicted_midi, until=None)
        report["detected_pitch_count_ceiling"] = pitch_ceiling(printed, predicted)
        report["first_16_bars"]["detected_pitch_count_ceiling_at_estimated_cutoff"] = pitch_ceiling(
            prefix_edition, [n for n in predicted if n.onset < cutoff],
        )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("piece", choices=PIECES)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--predicted-midi", type=Path, help="compare raw acoustic MIDI using the same estimated excerpt boundary")
    parser.add_argument("--playback-order", action="store_true", help="use the published repeat signs for alignment")
    args = parser.parse_args()
    print(json.dumps(audit(PIECES[args.piece], args.directory, args.playback_order, args.predicted_midi), indent=2))
