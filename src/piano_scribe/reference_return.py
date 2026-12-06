"""Follow a single printed Da Capo or Dal Segno return ending at Fine."""

from itertools import pairwise

import numpy as np

from .reference_route import (
    _choose_passes,
    _EditRows,
    _Pass,
    _phrase_sequences,
    _written_passes,
)


def _return_marks(part, guide):
    from music21 import repeat, stream

    measures = list(part.getElementsByClass(stream.Measure))
    if len(measures) != len(guide.bars):
        return None
    commands, fines, segnos = [], [], []
    for i, measure in enumerate(measures):
        for mark in measure.recurse().getElementsByClass(repeat.RepeatExpression):
            offset = float(mark.getOffsetInHierarchy(measure))
            if isinstance(mark, repeat.Segno):
                if abs(offset) > 1 / 48:
                    return None
                segnos.append(i)
                continue
            if type(mark) in (repeat.DaCapoAlFine, repeat.DaCapo, repeat.DalSegnoAlFine, repeat.DalSegno):
                commands.append((i, isinstance(mark, (repeat.DalSegnoAlFine, repeat.DalSegno))))
            elif isinstance(mark, repeat.Fine):
                fines.append(i)
            else:
                return None
            bar = guide.bars[i]
            start, end = bar.start / guide.ticks, (bar.start + bar.length) / guide.ticks
            # Fine printed mid-measure could truncate a voice. Only a boundary
            # or a final sounding beat with no subsequent attack is supported.
            if offset < (end - start) / 2 or np.any((guide.onsets > start + offset + 1 / 48) & (guide.onsets < end)):
                return None
    if len(commands) != 1 or len(fines) != 1:
        return None
    turn, dal_segno = commands[0]
    if turn != len(measures) - 1 or len(segnos) != int(dal_segno):
        return None
    origin = segnos[0] if dal_segno else 0
    return (turn, origin, fines[0]) if origin <= fines[0] < turn else None


def _through_fine(blocks, origin, fine):
    returning = []
    for block in blocks:
        if block.optional and not (origin <= min(block.measures) and max(block.measures) <= fine):
            continue
        selected = tuple(m for m in block.measures if origin <= m <= fine)
        if selected:
            returning.append(_Pass(selected, block.optional))
    return returning


def infer_printed_return(data, guide, part):
    """Return an explicitly cued route only when playing the return beats all first-visit-only routes."""
    from music21 import bar

    marks = _return_marks(part, guide)
    if not marks:
        return None
    turn, origin, fine = marks
    first = _written_passes(part, len(guide.bars), return_checked=True)
    if not first:
        if part.recurse().getElementsByClass(bar.Repeat).first() is not None:
            return None
        first = [_Pass(tuple(range(len(guide.bars))), False)]
    returning = _through_fine(first, origin, fine)
    blocks = first + returning
    played, phrases = _phrase_sequences(data, guide, blocks)
    route, cost = _choose_passes(played, phrases, blocks)
    if not route or route[-1] != fine or sum((a, b) == (turn, origin) for a, b in pairwise(route)) != 1:
        return None
    return_notes = sum(len(p) for p, block in zip(phrases[len(first):], returning) if not block.optional)
    if return_notes < 16:
        return None
    no_return = _EditRows(played)
    for phrase, block in zip(phrases, first):
        if block.optional:
            before = no_return.costs()
        no_return.take(phrase)
        if block.optional:
            no_return.merge(before)
    if int(no_return.costs()[-1]) - cost < max(8, min(32, return_notes * 0.05)):
        return None
    return route
