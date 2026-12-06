"""Recognize a simple pulse obscured by continuous ternary piano figuration."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import pairwise

import numpy as np
from scipy.integrate import cumulative_trapezoid
from scipy.ndimage import gaussian_filter1d, median_filter


@dataclass(frozen=True)
class CompoundPulse:
    onsets: np.ndarray
    ends: np.ndarray
    pedal_quarters: np.ndarray
    prediction: dict
    meter: str
    tempo_factor: float
    evidence: dict


def _runs(mask):
    edges = np.flatnonzero(np.diff(np.r_[False, mask, False].astype(int)))
    return zip(edges[::2], edges[1::2])


def _bass_groups(times, staves):
    groups = []
    for index in np.flatnonzero(staves == 1):
        if not groups or times[index] - times[groups[-1][0]] > 0.065:
            groups.append([])
        groups[-1].append(index)
    return groups


def _recurrences(groups, pitches, times):
    """Index transposed four-chord gestures with similar performed timing."""
    found = defaultdict(list)
    chords = [np.sort(pitches[group]) for group in groups]
    references = [set() for _ in groups]
    for start in range(len(chords) - 3):
        lowest = chords[start][0]
        shape = tuple(tuple(chord - lowest) for chord in chords[start:start + 4])
        found[shape].append(start)
    for occurrences in found.values():
        # Long runs of identical intervals provide little meter information.
        if len(occurrences) > 100:
            continue
        for index, current in enumerate(occurrences):
            for before in occurrences[max(0, index - 32):index]:
                if current - before < 4:
                    continue
                ratios = np.diff(times[current:current + 4]) / np.diff(times[before:before + 4])
                if np.quantile(abs(np.log2(ratios)), 0.75) <= 0.48:
                    for step in range(4):
                        references[current + step].add(before + step)
    return references


def _phase(votes, beats, expected):
    if not votes:
        return None
    if beats % 2 == 0 and votes.most_common(1)[0][1] < 0.64 * votes.total():
        beats //= 2
        shorter = Counter()
        for step, count in votes.items():
            shorter[step % (3 * beats)] += count
        votes = shorter
    step, support = votes.most_common(1)[0]
    if support < max(3, 0.53 * votes.total()):
        return None
    step /= 3
    return beats * round((expected - step) / beats) + step


def _lead_in(prediction, pulse, beats):
    """A short group of upper neighbors returning to the principal bass entrance is ornamental."""
    first = prediction["bar_lengths"][0]
    if np.isclose(first, pulse * beats):
        return 0.0
    if not 0 < first <= pulse / 3 + 1e-6:
        return None
    notes = prediction["notes"]
    before, chord = notes[notes[:, 1] < first], notes[np.isclose(notes[:, 1], first)]
    if not 1 <= len(before) <= 4 or np.any(before[:, 3] != 0) or set(chord[:, 3]) != {0, 1}:
        return None
    principal = chord[chord[:, 3] == 0, 0]
    if np.ptp(before[:, 0]) > 4 or not np.any(np.isin(before[:, 0], principal)):
        return None
    return float(first)


def _pulse_clock(grid, offset, compound, bass_time):
    beat_times = np.interp(np.arange(offset, len(grid) - 1, compound), np.arange(len(grid)), grid)
    if len(beat_times) < 32 or np.any(np.diff(beat_times) <= 0):
        return None
    model_period = median_filter(np.diff(beat_times), size=27, mode="nearest")
    durations = np.diff(bass_time)
    observed = median_filter(durations, size=15, mode="nearest")
    prior = np.interp(bass_time[:-1], beat_times[:-1], model_period)
    ratio = observed / prior
    walking = median_filter(((ratio > 0.62) & (ratio < 1.6)).astype(int), 13, mode="nearest").astype(bool)
    # Look for actual contrasting textures: a walking bass passage with sustained
    # ternary runs on either side. A consistently subdivided compound meter stays intact.
    if not any(
        b - a >= 16 and (ratio[:a] < 0.45).sum() >= 16 and (ratio[b:] < 0.45).sum() >= 16
        for a, b in _runs(walking)
    ):
        return None
    local = gaussian_filter1d(median_filter(np.where(walking, observed, prior), 15, mode="nearest"), 2)
    clock = cumulative_trapezoid(1 / local, bass_time[:-1], initial=0)
    return walking, local, np.interp(np.arange(int(clock[-1]) + 1), clock, bass_time[:-1])


def _repair_gaps(times, raw, bass_time, bass_q, walking, period, clock, references, beats):
    delta = np.diff(bass_time) / period
    reliable = (abs(np.diff(bass_q) - 1) < 0.09) & (delta > 0.57) & (delta < 1.65) & walking
    runs = [(a, b) for a, b in _runs(reliable) if b - a >= 4]
    bass_phase = np.interp(bass_time, clock, np.arange(len(clock)))
    note_phase = np.interp(times, clock, np.arange(len(clock)))
    output = raw.copy()
    carried = np.zeros(len(bass_q))
    gaps = []
    for (_, left), (right, last) in pairwise(runs):
        start, stop = bass_time[left], bass_time[right]
        if stop - start > 25:
            continue
        lengths = np.diff(bass_time[left:right + 1])
        spread = lengths / np.median(lengths)
        walking_gap = len(spread) >= 4 and spread.min() > 0.55 and spread.max() < 2.1
        elapsed = right - left if walking_gap else bass_phase[right] - bass_phase[left]
        original = bass_q[right] - bass_q[left]
        if abs(elapsed - original) < 3:
            continue
        votes = Counter(
            round((bass_q[k] + carried[k] - bass_q[j]) * 3) % (beats * 3)
            for j in range(right, last + 1) for k in references[j] if k <= left and walking[k]
        )
        target = _phase(votes, beats, carried[left] + elapsed - original)
        if target is None:
            continue
        shift = target - carried[left]
        if abs(shift) < 1:
            continue
        inside = (times > start) & (times < stop)
        motion = (np.interp(times[inside], bass_time[left:right + 1], np.arange(right - left + 1))
                  if walking_gap else note_phase[inside] - bass_phase[left])
        residual = motion + bass_q[left] - raw[inside]
        residual -= (times[inside] - start) / (stop - start) * (elapsed - original - shift)
        if len(residual):
            output[inside] += np.rint(median_filter(residual, 5, mode="nearest") * 3) / 3
        output[times >= stop] += shift
        carried[right:] += shift
        gaps.append({"start_seconds": round(float(start), 3), "end_seconds": round(float(stop), 3),
                     "quarters_added": float(shift), "motif_votes": votes.total()})
    return output, gaps


def recover_compound_pulse(data, prediction, onsets, ends, pedal_quarters, grid):
    """Replace a compound grid only when counted piano motion and repeated motives support clock repairs."""
    meters = set(prediction["meters"])
    if len(meters) != 1 or grid is None:
        return None
    numerator, denominator = map(int, next(iter(meters)).split("/"))
    if denominator != 8 or numerator not in (6, 9, 12):
        return None
    beats = numerator // 3
    compound = 3 * 4 / denominator
    offset = _lead_in(prediction, compound, beats)
    times, pitches = data["ref_onset"], data["ref_pitch"]
    staves = prediction["notes"][:, 3]
    groups = _bass_groups(times, staves)
    if offset is None or len(groups) < 64:
        return None
    raw = (onsets - offset) / compound
    bass_time = np.array([np.median(times[group]) for group in groups])
    bass_q = np.array([np.median(raw[group]) for group in groups])
    clock = _pulse_clock(grid, offset, compound, bass_time)
    if clock is None:
        return None
    walking, period, beat_times = clock
    references = _recurrences(groups, pitches, bass_time)
    new, gaps = _repair_gaps(times, raw, bass_time, bass_q, walking, period, beat_times, references, beats)
    if not gaps:
        return None

    # Recenter walking-bass attacks on quarter boundaries and interpolate the
    # hand-to-hand phase. Keep fine melody subdivisions only when the local
    # performed position supports them more strongly than the original position.
    local = median_filter(np.r_[walking, walking[-1]].astype(int), 17) > 0
    ratio = np.diff(bass_time) / period
    regular = (ratio > 0.55) & (ratio < 2)
    anchors = local & np.r_[True, regular] & np.r_[regular, True]
    if np.count_nonzero(anchors) < 4:
        return None
    observed = np.array([np.median(new[group]) for group in groups])[anchors]
    intended = np.rint(observed)
    active = np.interp(times, bass_time, anchors.astype(float)) >= 0.5
    phase = np.interp(times, bass_time[anchors], intended - observed)
    new[active] += np.rint(phase[active] * 3) / 3
    position = np.interp(times, bass_time[anchors], intended)
    new[active & (staves == 1)] = np.rint(position[active & (staves == 1)])
    fine = np.rint(position * 4) / 4
    improve = active & (staves == 0) & (abs(fine - position) + 0.08 < abs(new - position))
    new[improve] = fine[improve]
    new = np.maximum(0, new)
    durations = np.maximum(0, ends - onsets) / compound
    # Measure boundaries, pedal events, and key changes follow the recovered
    # performed clock. Duplicated attacks in a chord need one time-map anchor.
    unique, indices = np.unique(times, return_index=True)
    movement = median_filter(new - raw, 5, mode="nearest")[indices]
    pedal = (pedal_quarters - offset) / compound + np.interp(data["pedal_time"], unique, movement)
    pedal = np.maximum.accumulate(np.maximum(0, pedal))
    ends = new + durations
    boundaries = np.arange(0, max(beats, np.max(ends)), beats, dtype=float)
    source = np.interp(boundaries, np.maximum.accumulate(new), onsets)
    idx = np.maximum(0, np.searchsorted(prediction["bar_starts"], source, side="right") - 1)
    meter = f"{beats}/4"
    bars = dict(prediction, bar_starts=boundaries, bar_lengths=np.full(len(boundaries), beats),
                keys=prediction["keys"][idx], meters=np.full(len(boundaries), meter))
    return CompoundPulse(new, ends, pedal, bars, meter, 1 / compound,
                         {"source_meter": str(next(iter(meters))), "ornamental_lead_in_quarters": offset,
                          "recovered_gaps": gaps, "bass_anchors": int(anchors.sum())})
