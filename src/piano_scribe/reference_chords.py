"""Recover a score clock when performed chords contain only some printed heads."""

from collections import Counter

import numpy as np

from .reference_passages import _landmarks


def _chords(pitches, onsets, span):
    order = np.argsort(onsets, kind="stable")
    groups = []
    times = []
    start = 0
    while start < len(order):
        stop = start + 1
        while stop < len(order) and onsets[order[stop]] - onsets[order[start]] <= span:
            stop += 1
        members = order[start:stop]
        groups.append(np.unique(pitches[members]).astype(int))
        times.append(np.median(onsets[members]))
        start = stop
    return np.asarray(times), groups


def _chord_clock(seconds, played, quarters, written):
    """Maximum-weight common subsequence of chord pitch sets, allowing insertions and omissions."""
    if len(played) * len(written) > 16_000_000:
        return None
    present = np.zeros((128, len(written)), dtype=bool)
    for column, keys in enumerate(written):
        present[keys, column] = True
    counts = np.asarray([len(keys) for keys in written], dtype=np.int16)
    previous = np.zeros(len(written) + 1, dtype=np.int32)
    trace = np.zeros((len(played), len(written)), dtype=np.uint8)
    for row, keys in enumerate(played):
        common = present[keys].sum(axis=0, dtype=np.int16)
        # Four points for a shared key, minus one for each key on only one side.
        diagonal = previous[:-1] + 6 * common - len(keys) - counts
        paired = (common > 0) & (diagonal > previous[1:])
        best = np.where(paired, diagonal, previous[1:])
        scores = np.maximum.accumulate(best)
        trace[row] = np.where(scores > best, 0, np.where(paired, 1, 2))
        previous[1:] = scores
    row, column = len(played) - 1, len(written) - 1
    pairs = []
    while row >= 0 and column >= 0:
        direction = trace[row, column]
        if direction == 1:
            pairs.append((seconds[row], quarters[column]))
            row -= 1
            column -= 1
        elif direction == 2:
            row -= 1
        else:
            column -= 1
    if len(pairs) < 16:
        return None
    return np.asarray(pairs[::-1]).T


def align_chords(data, guide):
    from .reference import _anchors, _chord_order, _decorated_attacks, _nearby, _warp

    pitches, seconds = data["ref_pitch"], data["ref_onset"]
    sounding = set(zip(guide.onsets, guide.pitches))
    shared = (Counter(pitches) & Counter(p for _, p in sounding)).total()
    # This path handles a thinned performance, not an isolated excerpt of another piece.
    if len(pitches) < 64 or shared < 0.8 * max(len(pitches), len(sounding)):
        return None, {"accepted": False, "reason": "pitch inventory"}
    quarters, written = _chords(guide.pitches, guide.onsets, 0)
    clocks = []
    for span in (0.035, 0.065):
        times, chords = _chords(pitches, seconds, span)
        clock = _chord_clock(times, chords, quarters, written)
        if clock is None:
            return None, {"accepted": False, "reason": "chord sequence"}
        clocks.append(clock)
    disagreement = np.quantile(abs(_warp(seconds, clocks[0]) - _warp(seconds, clocks[1])), 0.95)
    evidence = {"accepted": False, "clock_disagreement_q95": round(float(disagreement), 4)}
    if disagreement > 0.125:
        return None, dict(evidence, reason="chord grouping disagrees")
    anchors = clocks[1]
    for _ in range(2):
        matched = _nearby(pitches, _warp(seconds, anchors), guide)
        if len(matched) < 0.8 * max(len(pitches), len(sounding)):
            return None, dict(evidence, reason="chord-to-head alignment")
        anchors = _anchors(matched.items(), seconds, guide.onsets)
    ornaments = _decorated_attacks(pitches, seconds, guide, matched, anchors)
    found = {(guide.onsets[g], guide.pitches[g]) for g in matched.values()}
    heard = (len(matched) + len(ornaments)) / len(pitches)
    printed = len(found) / len(sounding)
    evidence.update(performed_coverage=round(heard, 5), printed_coverage=round(printed, 5))
    if heard < 0.95 or printed < 0.8:
        return None, dict(evidence, reason="insufficient sounding keys")
    # Multiple printed voices may lose inner chord tones in the recording. A missing
    # span of time is different: the first and last attack, each bar and the continuity
    # of the written onset sequence must be supported by the recorded attacks.
    supported = np.unique([q for q, _ in found])
    columns = np.searchsorted(quarters, supported)
    if columns[0] != 0 or columns[-1] != len(quarters) - 1 or np.diff(columns).max() > 2:
        return None, dict(evidence, reason="unplayed span or boundary")
    edges = [bar.start / guide.ticks for bar in guide.bars] + [np.inf]
    total = np.histogram(quarters, bins=edges)[0]
    observed = np.histogram(supported, bins=edges)[0]
    if np.any(observed[total > 0] < 0.8 * total[total > 0]):
        return None, dict(evidence, reason="missing bar attacks")
    # Independent, unique five-key phrases (all keys, bass or treble) must agree
    # throughout the piece, including passages with many repeated accompaniment pitches.
    marks, _ = _landmarks(guide, pitches, seconds, _chord_order(seconds, pitches), anchors)
    gap = np.diff(np.r_[quarters[0], marks, quarters[-1]]).max()
    evidence.update(phrase_landmarks=len(marks), max_phrase_gap_quarters=round(float(gap), 4))
    if len(marks) < 8 or gap > 12:
        return None, dict(evidence, reason="unsupported phrase clock")
    return (matched, anchors, ornaments), dict(evidence, accepted=True)
