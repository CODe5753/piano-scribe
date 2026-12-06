"""Compare blind rhythm methods on fixed acoustic MIDI using printed notes only for scoring.

From the project directory, run
    uv run --frozen --with remotezip==0.12.3 python benchmarks/blind_trials.py \
        performance.mid first-edition.krn --quarters 64

Omit --quarters to measure the complete written edition. An existing DuET inference
folder for this exact MIDI can optionally be reused with --duet-output.
"""

import argparse
import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
from duet.midi import read_performance_midi
from duet.readable.meter import parse
from smd import Event, metric, pitchwise_matching, written_events

from piano_scribe.notation import _audit, _load_model
from piano_scribe.score_patterns import (
    _decode,
    _hands,
    _regular_passages,
    _repeat_votes,
    align_repeated_figures,
)
from piano_scribe.score_rhythm import performance_quarters, place_runs


def ablations(starts, ends, times, pitches, staves, bar_quarters):
    """Apply simpler objectives to the same candidate passages as the combined model."""
    votes_only, viterbi_only, global_viterbi = starts.copy(), starts.copy(), starts.copy()
    hands = _hands(times, starts, ends, pitches, staves)
    for number, hand in enumerate(hands):
        other = hands[1 - number]
        positions, strengths = _repeat_votes(hand, bar_quarters)
        for first, stop, division in _regular_passages(hand, starts):
            nearby = (other.time >= hand.time[first] - 1) & (other.time <= hand.time[stop - 1] + 1)
            peer = other.divisions[nearby]
            if len(peer) < 4 or np.mean((peer > 0) & ((peer % 3 == 0) != (division % 3 == 0))) < 0.3:
                continue
            section = slice(first, stop)
            weights = strengths[section]
            disputed = (weights > 0) & (abs(positions[section] - hand.written[section]) > 0.07)
            if np.count_nonzero(disputed) < 3:
                continue
            independent = _decode(hand.time[section], hand.written[section], hand.duration[section], division,
                                  positions[section], np.zeros_like(weights))
            one_pass = _decode(hand.time[section], hand.written[section], hand.duration[section], division,
                               positions[section], weights)
            for i, group in enumerate(hand.groups[section]):
                if weights[i] > 0:
                    votes_only[group] = positions[first + i]
                viterbi_only[group] = independent[i]
                global_viterbi[group] = one_pass[i]
    return votes_only, viterbi_only, global_viterbi


def alternatives(midi, model_dir):
    data = read_performance_midi(midi)
    with np.load(model_dir / "score.npz", allow_pickle=False) as prediction:
        score = dict(prediction.items())
    pitches = data['ref_pitch']
    if not np.array_equal(pitches, score['notes'][:, 0]):
        raise ValueError('DuET output and the MIDI have different attack sequences.')
    signatures = set(score['meters'])
    if len(signatures) != 1:
        raise ValueError('This polyrhythm experiment requires one model meter (as in production).')
    meter = str(next(iter(signatures)))
    starts, grid = performance_quarters(data, score, pd.read_csv(model_dir / 'frames.csv'), meter)
    played = np.interp(data['ref_onset'], grid, np.arange(len(grid)))
    releases = np.interp(data['ref_offset'], grid, np.arange(len(grid)))
    staves = score['notes'][:, 3].astype(int)
    starts = np.maximum(0, starts)
    ends = starts + np.maximum(0, score['notes'][:, 2])
    place_runs(starts, ends, played, releases, staves)
    bar_quarters = float(parse(meter).bar_q)
    votes, timing, global_viterbi = ablations(starts, ends, played, pitches, staves, bar_quarters)
    combined = starts.copy()
    align_repeated_figures(combined, ends.copy(), played, pitches, staves, bar_quarters)

    def events(positions):
        normalized = positions - positions.min()
        return sorted(Event(float(q), float(q + 1), int(p)) for q, p in zip(normalized, pitches))

    methods = {
        'native_DuET': written_events(model_dir / 'score.musicxml')[0],
        'existing_run_recovery': events(starts),
        'repetition_votes_only': events(votes),
        'interval_Viterbi_without_votes': events(timing),
        'whole_piece_votes_and_interval_Viterbi_A': events(global_viterbi),
        'local_then_whole_piece_interval_Viterbi_B': events(combined),
    }
    retained = _audit(model_dir / 'score.musicxml')[0] == Counter(map(int, pitches))
    baseline = 'native_DuET' if retained else 'existing_run_recovery'
    selected = 'native_DuET' if retained else 'local_then_whole_piece_interval_Viterbi_B'
    return methods, baseline, selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('performance_midi', type=Path)
    parser.add_argument('edition', type=Path)
    parser.add_argument('--duet-output', type=Path, help='reuse intermediate files from this exact MIDI')
    parser.add_argument('--quarters', type=float, help='score from first played note to this quarter (exclusive)')
    args = parser.parse_args()
    with TemporaryDirectory(prefix='blind-rhythm-') as temporary:
        root = args.duet_output or Path(temporary) / 'duet'
        if not args.duet_output:
            _load_model().transcribe(args.performance_midi, root, title='Piano', engraving_config={
                'auto_gliss': False, 'min_note_dur': 0.125, 'compound_snap': False,
            })
        estimates, baseline, selected = alternatives(args.performance_midi, root)
    reference = written_events(args.edition, full_edition=True)[0]

    def window(notes):
        return [n for n in notes if args.quarters is None or n.onset < args.quarters]

    reference = window(reference)
    results = {}
    for label, notes in estimates.items():
        predicted = window(notes)
        matches = pitchwise_matching(reference, predicted, 1 / 16)
        results[label] = metric(len(reference), len(predicted), matches)
    print(json.dumps({'quarters': args.quarters, 'methods': results, 'production_baseline': baseline,
                      'production_candidate': selected}, indent=2))


if __name__ == '__main__':
    main()
