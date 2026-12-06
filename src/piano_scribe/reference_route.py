"""Select a performed route through printed repeats by global pitch-sequence alignment."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class _Pass:
    measures: tuple[int, ...]
    optional: bool


def _written_passes(part, expected, known_expansion=False, *, return_checked=False):
    from music21 import bar, repeat, spanner, stream

    measures = list(part.getElementsByClass(stream.Measure))
    if len(measures) != expected or (not return_checked and part.recurse().getElementsByClass(repeat.RepeatExpression).first()):
        return []
    forward, backward = set(), set()
    for i, measure in enumerate(measures):
        for boundary, line in ((i, measure.leftBarline), (i + 1, measure.rightBarline)):
            if isinstance(line, bar.Repeat):
                if line.direction == "start":
                    forward.add(boundary)
                elif line.direction == "end":
                    if line.times not in (None, 2):
                        return []
                    backward.add(boundary - 1)
    by_id = {id(m): i for i, m in enumerate(measures)}
    endings = {}
    for bracket in part.recurse().getElementsByClass(spanner.RepeatBracket):
        numbers = bracket.numberRange
        members = bracket.getSpannedElements()
        if len(numbers) != 1 or not members or any(id(m) not in by_id for m in members):
            return []
        first, last = by_id[id(members[0])], by_id[id(members[-1])]
        if numbers[0] not in (1, 2) or first in endings or last < first:
            return []
        endings[first] = (last, numbers[0])

    passes, used_endings = [], set()
    cursor = 0
    for end in sorted(backward):
        starts = [i for i in forward if cursor <= i <= end]
        if end < cursor or end >= expected or len(starts) > 1 or (cursor and not starts and not known_expansion):
            return []
        start = starts[0] if starts else cursor
        if cursor < start:
            passes.append(_Pass(tuple(range(cursor, start)), False))
        first = tuple(range(start, end + 1))
        passes.append(_Pass(first, True))
        # On skipping a repeat with voltas, take the final ending. Playing the
        # earlier pass includes its first ending and returns to the printed start.
        first_ending = next((i for i in endings if start <= i <= end and endings[i] == (end, 1)), None)
        cursor = end + 1
        if first_ending is None:
            second = first
        else:
            if cursor not in endings or endings[cursor][1] != 2:
                return []
            used_endings.update((first_ending, cursor))
            after = endings[cursor][0] + 1
            second = tuple(range(start, first_ending)) + tuple(range(cursor, after))
            cursor = after
        passes.append(_Pass(second, False))
    if not backward or set(endings) != used_endings or any(i >= cursor for i in forward):
        return []
    if cursor < expected:
        passes.append(_Pass(tuple(range(cursor, expected)), False))
    return passes


class _EditRows:
    """Myers bit-vector edit distance, including arbitrary adjacent-difference rows at optional edges."""

    def __init__(self, sequence):
        self.length = len(sequence)
        self.byte_count = (len(sequence) + 7) // 8
        self.mask = (1 << len(sequence)) - 1
        self.matches = {int(k): self._pack(sequence == k) for k in np.unique(sequence)}
        self.state = (self.mask, 0, 0)

    @staticmethod
    def _pack(bits):
        return int.from_bytes(np.packbits(bits, bitorder="little").tobytes(), "little")

    def _unpack(self, value):
        packed = np.frombuffer(value.to_bytes(self.byte_count, "little"), dtype="uint8")
        return np.unpackbits(packed, bitorder="little", count=self.length).astype("int8")

    def costs(self):
        plus, minus, initial = self.state
        result = np.empty(self.length + 1, dtype="int32")
        result[0] = initial
        np.cumsum(self._unpack(plus) - self._unpack(minus), dtype="int32", out=result[1:])
        result[1:] += initial
        return result

    def merge(self, other):
        # Each predecessor row consists of prefix edit distances and therefore
        # changes by at most one at consecutive performance positions.
        costs = np.minimum(self.costs(), other)
        delta = np.diff(costs)
        self.state = (self._pack(delta > 0), self._pack(delta < 0), int(costs[0]))

    def take(self, phrase):
        plus, minus, initial = self.state
        mask = self.mask
        for pitch in phrase:
            equal = self.matches.get(int(pitch), 0)
            vertical = equal | minus
            change = (((equal & plus) + plus) ^ plus) | equal
            up = ((minus | ~(change | plus)) << 1) | 1
            down = (plus & change) << 1
            plus = (down | ~(vertical | up)) & mask
            minus = up & vertical & mask
        self.state = plus, minus, initial + len(phrase)


def _decision_costs(phrases, optional, performance):
    # For each branch, compare the two best *complete* alignments that take or
    # skip it; all other choices remain free. Two traversals cover all routes.
    forward = _EditRows(performance)
    costs = {}
    for i, phrase in enumerate(phrases):
        if optional[i]:
            before = forward.costs()
        forward.take(phrase)
        if optional[i]:
            costs[i] = before, forward.costs()
            forward.merge(before)
    reverse = _EditRows(performance[::-1])
    decisions = {}
    for i in reversed(range(len(phrases))):
        if optional[i]:
            suffix = reverse.costs()
            skip, take = costs.pop(i)
            decisions[i] = (int(np.min(skip + suffix[::-1])), int(np.min(take + suffix[::-1])))
        reverse.take(phrases[i][::-1])
        if optional[i]:
            reverse.merge(suffix)
    return decisions


def _phrase_sequences(data, guide, passes):
    from .reference import _chord_order

    pitches = data["ref_pitch"]
    order = _chord_order(data["ref_onset"], pitches)
    played = np.asarray(pitches)[order]
    # Simultaneous written unisons make one physical attack. They still remain
    # separate heads in the original guide and are restored by its score writer.
    distinct = np.r_[True, (np.diff(guide.pitches) != 0) | (np.diff(guide.onsets) != 0)]
    written = guide.pitches[distinct]
    starts = np.array([b.start for b in guide.bars] + [guide.bars[-1].start + guide.bars[-1].length])
    splits = np.searchsorted(guide.onsets[distinct], starts / guide.ticks)
    return played, [np.concatenate([written[splits[m]:splits[m + 1]] for m in block.measures]) for block in passes]


def _choose_passes(played, phrases, passes):
    optional = [p.optional for p in passes]
    count = sum(map(len, phrases))
    required = sum(len(p) for p, choice in zip(phrases, optional) if not choice)
    if len(played) < max(12, required * 0.8) or len(played) > count * 1.25:
        return None, None
    # Keep memory bounded on a long, heavily repeat-marked anthology. Each
    # branch stores two int32 rows indexed by performed attacks.
    if 8 * (len(played) + 1) * sum(optional) > 128 * 1024 * 1024:
        return None, None
    if not any(optional):
        from rapidfuzz.distance import Levenshtein

        cost = Levenshtein.distance(np.concatenate(phrases).tolist(), played.tolist())
        route = tuple(m for block in passes for m in block.measures)
        return (route, cost) if cost <= 0.5 * len(played) else (None, None)
    costs = _decision_costs(phrases, optional, played)
    # A length-compatible unrelated recording can still give every branch a
    # preference. Its best whole-piece edit distance rejects the proposal.
    if min(next(iter(costs.values()))) > 0.5 * len(played):
        return None, None
    keep = set()
    for i, (skip, take) in costs.items():
        if abs(take - skip) < max(4, min(12, 0.04 * len(phrases[i]))):
            return None, None
        if take < skip:
            keep.add(i)
    route = tuple(m for i, block in enumerate(passes) if not block.optional or i in keep for m in block.measures)
    return route, min(next(iter(costs.values())))


def infer_repeat_route(data, guide, part, expanded_route=None):
    """Propose one supported mixed route; the caller must verify it with full performance alignment."""
    passes = _written_passes(part, len(guide.bars), expanded_route is not None)
    if not passes:
        return None
    full = tuple(m for block in passes for m in block.measures)
    if expanded_route is not None and tuple(expanded_route) != full:
        return None
    played, phrases = _phrase_sequences(data, guide, passes)
    route, _ = _choose_passes(played, phrases, passes)
    if route == tuple(range(len(guide.bars))) or (expanded_route is not None and route == full):
        return None
    return route
