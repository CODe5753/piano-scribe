"""Recover an interior passage whose surrounding score-to-performance matches are reliable."""

from collections import defaultdict
from dataclasses import dataclass
from statistics import median

import numpy as np
from rapidfuzz.distance import Levenshtein


@dataclass(frozen=True)
class LocalPassage:
    start: float
    stop: float
    first_measure: int
    last_measure: int
    first_second: float
    last_second: float
    corroborated: int
    inferred: int


def weak_windows(ids, size):
    """Return interior mismatches in attack order, or None for an unsupported boundary."""
    mask = np.zeros(size, dtype=bool)
    mask[list(ids)] = True
    edge = min(24, len(mask))
    if min(mask[:edge].mean(), mask[-edge:].mean()) < 0.72:
        return None
    blocks = np.array_split(np.arange(len(mask)), max(1, len(mask) // 96))
    return [(b[0], b[-1]) for b in blocks if mask[b].mean() < 0.73]


def _unique_phrases(pitches, indices):
    sequence = bytes(map(int, pitches[indices]))
    hits = {}
    for i in range(len(sequence) - 4):
        phrase = sequence[i:i + 5]
        if len(set(phrase)) >= 3:
            hits[phrase] = None if phrase in hits else indices[i + 2]
    return hits


def _landmarks(guide, pitches, seconds, order, anchors):
    """Locate unique five-key phrases without using the fitted note pairs."""
    split = np.median(guide.pitches)
    found = defaultdict(list)
    for low, high in ((0, 128), (0, split), (split, 128)):
        score = _unique_phrases(guide.pitches, np.flatnonzero((guide.pitches >= low) & (guide.pitches < high)))
        played = _unique_phrases(pitches, order[(pitches[order] >= low) & (pitches[order] < high)])
        for key in score.keys() & played.keys():
            i, j = score[key], played[key]
            if i is not None and j is not None:
                found[guide.onsets[i]].append(seconds[j])
    qs = np.array(sorted(found))
    observed = np.array([median(found[q]) for q in qs])
    # Coincidental pitch phrases must also agree with the independent coarse clock.
    near = abs(np.interp(observed, *anchors) - qs) <= 0.35
    return qs[near], observed[near]


def _exact_pairs(left, right):
    blocks = Levenshtein.opcodes(left.tolist(), right.tolist()).as_matching_blocks()
    return {(block.a + i, block.b + i) for block in blocks if block.size >= 2 for i in range(block.size)}


def _register_pairs(guide, pitches, order, seconds, bounds):
    """Realign two pitch registers independently, in both temporal directions."""
    q0, q1, t0, t1 = bounds
    score = np.flatnonzero((guide.onsets >= q0) & (guide.onsets <= q1))
    played = order[(seconds[order] >= t0 - 0.03) & (seconds[order] <= t1 + 0.03)]
    if not len(score) or not len(played):
        return set()
    split = np.median(guide.pitches[score])
    confirmed = set()
    for low, high in ((0, split), (split, 128)):
        si = score[(guide.pitches[score] >= low) & (guide.pitches[score] < high)]
        pi = played[(pitches[played] >= low) & (pitches[played] < high)]
        s, p = guide.pitches[si], pitches[pi]
        forward = _exact_pairs(s, p)
        backward = {(len(s) - 1 - i, len(p) - 1 - j) for i, j in _exact_pairs(s[::-1], p[::-1])}
        confirmed.update((int(pi[j]), guide.onsets[si[i]]) for i, j in forward & backward)
    return confirmed


def _unwritten_repeat(guide, pitches, seconds, order, anchors, start, stop):
    """Look for a performed phrase played twice where the score contains a single copy."""
    outside, first, last, end = np.interp([start - 4, start, stop, stop + 4], anchors[1], anchors[0])
    region = order[(seconds[order] >= outside) & (seconds[order] <= end)]
    split = np.median(guide.pitches)
    width = 12
    for low, high in ((0, 128), (0, split), (split, 128)):
        selected = region[(pitches[region] >= low) & (pitches[region] < high)]
        performed = bytes(map(int, pitches[selected]))
        score = bytes(map(int, guide.pitches[(guide.pitches >= low) & (guide.pitches < high)]))
        first_copy = {}
        for j in range(len(selected) - width + 1):
            phrase = performed[j:j + width]
            i = first_copy.setdefault(phrase, j)
            if j - i < width or seconds[selected[j + width - 1]] < first or seconds[selected[i]] > last:
                continue
            if len(set(phrase)) >= 4:
                location = score.find(phrase)
                if location >= 0 and score.find(phrase, location + 1) == -1:
                    return True
    return False


def _witnesses(guide, pitches, seconds, order, anchors, matched, marks, start, stop):
    qs, ts = marks
    # Require a phrase on each side and a second onset corroborating each flank.
    left = np.flatnonzero((qs >= start - 12) & (qs < start))
    right = np.flatnonzero((qs > stop) & (qs <= stop + 12))
    if (len(left) < 2 or len(right) < 2 or qs[left[-1]] - qs[left[0]] < 0.5
            or qs[right[-1]] - qs[right[0]] < 0.5):
        return None
    a, b = left[-1], right[0]
    if ts[a] >= ts[b] or _unwritten_repeat(guide, pitches, seconds, order, anchors, start, stop):
        return None
    independent = _register_pairs(guide, pitches, order, seconds, (qs[a], qs[b], ts[a], ts[b]))
    trusted = {p: g for p, g in matched.items() if start <= guide.onsets[g] <= stop
               and (p, guide.onsets[g]) in independent}
    if len(set(guide.pitches[list(trusted.values())])) < 3:
        return None

    # Insist on a continuing pulse *inside* the uncertain material. A gap closed
    # by deleting several beats or filling it with a foreign passage has no such support.
    inside = defaultdict(list)
    for p, g in trusted.items():
        inside[guide.onsets[g]].append(seconds[p])
    beats = np.array(sorted(inside))
    if max(np.diff(np.r_[start, beats, stop])) > 1.5:
        return None
    times, quarters = anchors
    context_q = np.array([start - 4, start, stop, stop + 4])
    context_t = np.interp(context_q, quarters, times)
    pace = (context_t[1] - context_t[0] + context_t[3] - context_t[2]) / 8
    measured_t = np.array([median(inside[q]) for q in beats])
    # Check a beat at a time, so asynchrony between two fingers cannot masquerade as a cut.
    next_beat = np.searchsorted(beats, beats + 1)
    available = next_beat < len(beats)
    if not np.any(available) or pace <= 0:
        return None
    speed = (measured_t[next_beat[available]] - measured_t[available]) / (beats[next_beat[available]] - beats[available])
    if np.any((speed < pace / 2.5) | (speed > pace * 2.5)):
        return None
    return trusted


def recover_passages(guide, data, matched, anchors, decorated, measured, order):
    """Return trusted matches, a rebuilt clock, and auditable evidence for partial engraving."""
    pitches, seconds = data["ref_pitch"], data["ref_onset"]
    performance_q = np.interp(seconds, *anchors)
    played = weak_windows(matched.keys() | decorated.keys(), len(seconds))
    written = weak_windows((i for i, k in enumerate(zip(guide.onsets, guide.pitches)) if k in measured), len(guide.onsets))
    if played is None or written is None:
        return None
    ranges = []
    intervals = [(performance_q[a], performance_q[b]) for a, b in played]
    intervals.extend((guide.onsets[a], guide.onsets[b]) for a, b in written)
    for start, stop in sorted(intervals):
        if ranges and start <= ranges[-1][1]:
            ranges[-1] = (ranges[-1][0], max(ranges[-1][1], stop))
        else:
            ranges.append((start, stop))
    # Partial guidance is for isolated passages, bracketed by known material.
    estimated_count = sum(np.count_nonzero((guide.onsets >= a) & (guide.onsets <= b)) for a, b in ranges)
    if not ranges or estimated_count > len(guide.onsets) / 8:
        return None
    landmarks = _landmarks(guide, pitches, seconds, order, anchors)
    bars = np.array([m.start / guide.ticks for m in guide.bars])
    retained = dict(matched)
    ornaments = dict(decorated)
    passages = []
    for start, stop in ranges:
        trusted = _witnesses(guide, pitches, seconds, order, anchors, matched, landmarks, start, stop)
        if trusted is None:
            return None
        for p, g in matched.items():
            if start <= guide.onsets[g] <= stop or start <= performance_q[p] <= stop:
                retained.pop(p, None)
        retained.update(trusted)
        ornaments = {p: mark for p, mark in ornaments.items() if not start <= mark.onset <= stop
                     and not start <= performance_q[p] <= stop}
        first, last = np.searchsorted(bars, [start, stop], side="right")
        t0, t1 = np.interp([start, stop], anchors[1], anchors[0])
        inferred = np.count_nonzero((seconds >= t0) & (seconds <= t1) & ~np.isin(np.arange(len(seconds)), list(trusted)))
        passages.append(LocalPassage(float(start), float(stop), int(first), int(last), float(t0), float(t1),
                                     len(trusted), int(inferred)))
    return tuple(passages), retained, ornaments


def infer_subdivision(positions):
    """Choose the coarsest beat subdivision explaining most of the actual local attacks."""
    for division in (4, 6, 8, 12):
        residual = abs(positions - np.rint(positions * division) / division)
        if np.quantile(residual, 0.85) <= 1 / 32:
            return division
    return 16
