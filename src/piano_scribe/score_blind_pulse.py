"""Detect a half/double pulse error in a sparse opening using its transposed reprises."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class OpeningPulse:
    origin: float
    boundary: float
    factor: float
    repetitions: int

    def quarters(self, positions):
        """Scale only the mistaken prefix; all later intervals retain their duration."""
        value = np.asarray(positions, dtype=float)
        prefix = np.clip(value - self.origin, 0, self.boundary - self.origin)
        return value + (self.factor - 1) * prefix

    def bars(self, prediction):
        """Translate the model's bar coordinates and split the opening at full measures."""
        starts = prediction['bar_starts']
        ends = starts + prediction['bar_lengths']
        moved_starts = self.quarters(starts)
        moved_ends = self.quarters(ends)
        signatures, keys, boundaries, lengths = [], [], [], []
        for i, (start, end, signature, key) in enumerate(zip(moved_starts, moved_ends,
                                                              prediction['meters'], prediction['keys'])):
            width = end - start
            numerator, denominator = map(int, signature.split('/'))
            nominal = 4 * numerator / denominator
            if starts[i] < self.boundary and i + 1 < len(starts):
                # A one-off opening signature can itself be a consequence of
                # the pulse ambiguity. Use the subsequent meter only when the
                # rewritten span divides into complete measures in that meter.
                following = str(prediction['meters'][i + 1])
                num, den = map(int, following.split('/'))
                next_width = 4 * num / den
                if abs(width / next_width - round(width / next_width)) < 1e-6:
                    signature, nominal = following, next_width
            count = max(1, round(width / nominal)) if abs(width / nominal - round(width / nominal)) < 1e-6 else 1
            for n in range(count):
                boundaries.append(start + n * width / count)
                lengths.append(width / count)
                signatures.append(signature)
                keys.append(key)
        return dict(prediction, bar_starts=np.array(boundaries), bar_lengths=np.array(lengths),
                    meters=np.array(signatures), keys=np.array(keys))


def _possible_switches(quarters, seconds):
    relative = np.maximum.accumulate(quarters - quarters.min())
    window = relative <= 64
    values = np.unique(relative[window])
    if len(values) < 6 or values[-1] < 18:
        return []
    times = np.array([np.median(seconds[window][relative[window] == q]) for q in values])
    grid = np.interp(np.arange(int(values[-1]) + 1), values, times)
    periods = np.diff(grid)
    if np.any(periods <= 0):
        return []
    proposals = []
    for end in range(2, min(17, len(periods) - 12)):
        before, after = periods[:end], periods[end:end + 24]
        normal = np.median(after)
        spread = np.quantile(abs(np.log2(after / normal)), 0.8)
        if spread >= 0.26:
            continue
        for factor in (0.5, 2.0):
            corrected = abs(np.log2(before / (factor * normal)))
            jump = abs(np.log2(np.median(before[-2:]) / np.median(after[:3]) / factor))
            if jump >= 0.4 or np.mean(corrected < 0.30) < 0.75:
                continue
            distance = abs(np.log2(np.median(before) / normal / factor))
            if distance > 0.24:
                continue
            improvement = np.minimum(abs(np.log2(before / normal)), 1.2) - np.minimum(corrected, 1.2)
            score = improvement.sum() - 0.2 * end - jump - spread
            if score > 0:
                proposals.append((score, end + quarters.min(), factor))
    return sorted(proposals, reverse=True)


def _confirm_melody(quarters, pitches, seconds, boundary, factor):
    opening = np.flatnonzero(quarters <= boundary + 1e-6)
    if not 4 <= len(opening) <= 12 or len(np.unique(pitches[opening])) < 3:
        return 0
    # A genuine unaccompanied line can be followed into a polyphonic texture.
    # Concurrent notes at the start cannot provide this particular evidence.
    if np.any(np.diff(seconds[opening]) < 0.05) or np.any(np.diff(quarters[opening]) <= 0):
        return 0
    opening = opening[-8:]
    theme = pitches[opening] - pitches[opening[0]]
    played = seconds[opening] - seconds[opening[0]]
    written = quarters[opening] - quarters[opening[0]]
    by_key = {p: np.flatnonzero(pitches == p) for p in np.unique(pitches)}
    hits = 0
    last_end = seconds[opening[-1]]
    for first in np.flatnonzero(seconds > last_end + 0.1)[:5000]:
        start = seconds[first]
        if start < last_end:
            continue
        target = pitches[first] + theme
        if any(p not in by_key for p in target):
            continue
        choices = by_key[target[1]]
        lo, hi = np.searchsorted(seconds[choices], start + played[1] * np.array([0.65, 1.55]))
        for second in choices[lo:hi]:
            speed = (seconds[second] - start) / played[1]
            picked = [first, second]
            for k in range(2, len(theme)):
                candidates = by_key[target[k]]
                desired = start + played[k] * speed
                center = np.searchsorted(seconds[candidates], desired)
                near = candidates[max(0, center - 1):center + 1]
                best = near[np.argmin(abs(seconds[near] - desired))]
                if best <= picked[-1] or abs(seconds[best] - desired) > 0.25 + 0.06 * played[k]:
                    break
                picked.append(best)
            if len(picked) == len(theme):
                interval = quarters[picked] - quarters[first]
                accurate = np.quantile(abs(interval - written * factor), 0.75) < 0.3
                if accurate and np.mean(abs(interval - written)) > 0.75:
                    hits += 1
                    last_end = seconds[picked[-1]]
                    break
        if hits >= 3:
            break
    return hits


def detect_opening_pulse(data, prediction):
    """Return a correction only when performed tempo and transposed repetitions agree."""
    if prediction is None or len(prediction['notes']) < 24:
        return None
    notes = prediction['notes']
    quarters, pitches, seconds = notes[:, 1], notes[:, 0], data['ref_onset']
    for _, boundary, factor in _possible_switches(quarters, seconds):
        support = _confirm_melody(quarters, pitches, seconds, boundary, factor)
        if support >= 2:
            return OpeningPulse(float(quarters.min()), float(boundary), factor, support)
    return None
