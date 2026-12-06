"""Recover an independently moving voice from repeated figures in the same performance."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass

import numpy as np
from scipy.ndimage import median_filter

_DIVISIONS = np.array([2, 3, 4, 6, 8, 12, 16])
_FIGURE_LENGTH = 6


@dataclass
class _Hand:
    groups: list[list[int]]
    time: np.ndarray
    written: np.ndarray
    pitch: np.ndarray
    duration: np.ndarray
    divisions: np.ndarray


def _local_divisions(time, written):
    """Estimate the prevailing attacks per quarter independently on each staff."""
    result = np.zeros(len(time), dtype=int)
    if len(time) < _FIGURE_LENGTH:
        return result
    for i in range(len(time)):
        window = slice(max(0, i - 6), i + 7)
        intervals = np.diff(time[window])[:, None] * _DIVISIONS
        written_steps = np.diff(written[window])[:, None] * _DIVISIONS
        single = np.mean((intervals > 0.45) & (intervals < 1.75), axis=0)
        relative_tempo = abs(np.log2(np.maximum(0.001, np.median(intervals, axis=0))))
        score_support = np.mean(np.isclose(written_steps, 1, atol=0.12), axis=0)
        cost = relative_tempo + 0.5 * (1 - single) + 0.12 * (1 - score_support)
        k = int(np.argmin(cost))
        if single[k] >= 0.61 and cost[k] <= 0.65:
            result[i] = _DIVISIONS[k]
    return median_filter(result, size=5, mode="nearest")


def _hands(time, starts, ends, pitches, staves):
    grouped = [[], []]
    for idx in np.argsort(time, kind="stable"):
        staff = grouped[int(staves[idx])]
        if not staff or time[idx] - time[staff[-1][0]] > 0.06:
            staff.append([idx])
        else:
            staff[-1].append(idx)
    hands = []
    for groups in grouped:
        t = np.array([np.median(time[g]) for g in groups])
        q = np.array([np.median(starts[g]) for g in groups])
        high = np.array([pitches[g].max() for g in groups])
        lengths = np.array([(ends[g] - starts[g]).min() for g in groups])
        hands.append(_Hand(groups, t, q, high, lengths, _local_divisions(t, q)))
    return hands


def _regular_passages(hand, starts):
    divisions = hand.divisions.copy()
    active = np.flatnonzero(divisions)
    if not len(active):
        return
    first = active[0]
    for j in range(first - 1, -1, -1):
        if not 0.35 < (hand.time[j + 1] - hand.time[j]) * divisions[first] < 1.85:
            break
        divisions[j] = divisions[first]
    begin = 0
    for i, group in enumerate(hand.groups):
        # Nearly simultaneous keys with different written onsets can be a rolled
        # chord, ornament or a second voice. Never advance a single-voice clock
        # through this ambiguity or force these members onto the same onset.
        ambiguous = np.ptp(starts[group]) * divisions[i] > 0.5
        if i and (divisions[i] != divisions[i - 1] or hand.time[i] - hand.time[i - 1] > 2 or ambiguous):
            if divisions[i - 1] and i - begin >= _FIGURE_LENGTH:
                yield begin, i, int(divisions[i - 1])
            begin = i
        if ambiguous:
            begin = i + 1
    if len(divisions) - begin >= _FIGURE_LENGTH and divisions[-1]:
        yield begin, len(divisions), int(divisions[-1])


def _repeat_votes(hand, bar_quarters, *, local=False):
    length = _FIGURE_LENGTH
    contours = defaultdict(list)
    for i in range(len(hand.pitch) - length + 1):
        contour = tuple(np.diff(hand.pitch[i:i + length]))
        if len(set(contour)) > 2:
            contours[contour].append(i)
    donors = [{i} for i in range(len(hand.time))]
    for occurrences in contours.values():
        # A frequently recurring fragment is weak evidence for metrical phase.
        if len(occurrences) < 2 or (not local and len(occurrences) > 20):
            continue
        occurrence_times = hand.time[occurrences]
        for j, first in enumerate(occurrences):
            stop = len(occurrences)
            if local:
                stop = int(np.searchsorted(occurrence_times, hand.time[first] + 8.5 * bar_quarters))
                if stop - j - 1 > 20:
                    continue
            for k in range(j + 1, stop):
                other = occurrences[k]
                if other - first < length:
                    continue
                elapsed = hand.time[other:other + length] - hand.time[first:first + length]
                bars = round(float(np.median(elapsed)) / bar_quarters)
                error = abs(elapsed - bars * bar_quarters)
                if bars <= 0 or np.median(error) > 0.38 or error.max() > 0.75:
                    continue
                if local and bars > 8:
                    continue
                for note in range(length):
                    donors[first + note].add(other + note)
                    donors[other + note].add(first + note)
    position = hand.written.copy()
    strength = np.zeros(len(position))
    for i, sources in enumerate(donors):
        if len(sources) < 2:
            continue
        votes = Counter()
        for j in sources:
            bars = round((hand.time[i] - hand.time[j]) / bar_quarters)
            votes[round(48 * (hand.written[j] + bars * bar_quarters))] += 1
        tick, support = votes.most_common(1)[0]
        if 2 * support > len(sources):
            position[i] = tick / 48
            strength[i] = min(2 * support - len(sources), 2)
    return position, strength


def _decode(time, written, durations, division, anchors, strength):
    """Viterbi over nearby subdivision slots, with interval and self-repeat evidence."""
    played = time * division
    original = written * division
    slots = np.rint(played).astype(int)[:, None] + np.arange(-4, 5)
    unary = 0.16 * np.minimum((slots - played[:, None]) ** 2, 4)
    unary += 0.13 * np.minimum(abs(slots - original[:, None]), 3)
    unary += 7 * strength[:, None] * np.minimum(abs(slots - anchors[:, None] * division), 2)
    unary[slots < 0] += 1e7
    cost = unary[0]
    back = []
    for i in range(1, len(played)):
        gap = played[i] - played[i - 1]
        step = slots[i][None, :] - slots[i - 1][:, None]
        interval_error = abs(np.log2(max(gap, 0.03) / np.maximum(step, 1)))
        transition = 2.5 * np.minimum(interval_error, 3) ** 1.35 + 2 * np.maximum(step - 1, 0)
        raw_step = original[i] - original[i - 1]
        if 0.83 <= raw_step <= 4 and abs(raw_step - round(raw_step)) < 0.13 and abs(gap - raw_step) < 0.85:
            transition += 1.5 * np.minimum(abs(step - raw_step), 3)
        if 0.85 <= durations[i - 1] * division <= 1.15 and gap < 1.7:
            transition += 1.6 * (step != 1)
        transition[step <= 0] += 1e7
        pair_cost = cost[:, None] + transition
        previous = pair_cost.argmin(axis=0)
        back.append(previous)
        cost = unary[i] + pair_cost[previous, np.arange(len(previous))]
    path = [int(cost.argmin())]
    for previous in reversed(back):
        path.append(previous[path[-1]])
    return slots[np.arange(len(slots)), path[::-1]] / division


def align_repeated_figures(starts, ends, played, pitches, staves, bar_quarters):
    """Correct supported polyrhythmic passages in place while retaining every attack."""
    hands = _hands(played, starts, ends, pitches, staves)
    changes = 0
    for number, hand in enumerate(hands):
        other = hands[1 - number]
        passages = []
        for first, stop, division in _regular_passages(hand, starts):
            window = (other.time >= hand.time[first] - 1) & (other.time <= hand.time[stop - 1] + 1)
            peer = other.divisions[window]
            opposite = (peer > 0) & ((peer % 3 == 0) != (division % 3 == 0))
            if len(peer) >= 4 and np.mean(opposite) >= 0.3:
                passages.append((first, stop, division))
        if not passages:
            continue
        local_votes = _repeat_votes(hand, bar_quarters, local=True)
        global_votes = _repeat_votes(hand, bar_quarters)
        for first, stop, division in passages:
            section = slice(first, stop)
            original = hand.written[section]
            new = original
            # First resolve nearby phrase repetitions. A distant reprise can
            # provide additional evidence but should not undo a locally
            # supported timing correction across an independently moving line.
            for distant, (positions, weights) in ((False, local_votes), (True, global_votes)):
                anchored = abs(new - original) > 0.065
                if distant:
                    anchored |= (local_votes[1][section] > 0) & (abs(new - local_votes[0][section]) < 0.06)
                anchors = np.where(anchored, new, positions[section])
                strength = np.where(anchored, 4, weights[section])
                disputed = (strength > 0) & (abs(anchors - original) > 0.07)
                if np.count_nonzero(disputed) >= 3:
                    new = _decode(hand.time[section], original, hand.duration[section], division, anchors, strength)
            if new is original:
                continue
            for group, pos in zip(hand.groups[section], new):
                offset = pos - starts[group]
                changes += int(np.count_nonzero(abs(offset) > 0.001))
                starts[group] = pos
                ends[group] += offset
    return changes
