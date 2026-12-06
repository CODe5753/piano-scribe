"""Adapt solo-piano guides whose source engraving uses additional staves."""

import re
from collections import Counter
from dataclasses import dataclass, replace
from itertools import groupby, product
from math import lcm
from types import SimpleNamespace

import numpy as np

from .reference import Guide, read_guide

# These two ASAP files have matched real performances with their extra lines.
# They are permitted in the release catalogue in addition to two-staff sources.
VERIFIED_MULTISTAFF = frozenset({
    "f4cc0ba6420266fe89dc437780700e0b8122d360762f0713931a19fe3982c7ba",  # Hungarian Rhapsody 6
    "b5d4c208aa1824dceeea9e223d36a27a7dac347c1eeef338d31c9fe13b3fe143",  # Ondine
})
FOUR_HANDS = re.compile(r"(?:four|4)\s*[- ]?hands?|quatre mains|quattro mani|vierh.ndig|primo|secondo|"
                        r"(?:two|2)\s*pianos|piano duet", re.IGNORECASE)


@dataclass
class StaffReading:
    guide: Guide
    repeat_part: object
    source_staves: int
    ossia_bars: tuple[tuple[int, int], ...]
    original_staff: np.ndarray
    auxiliary_staves: tuple[int, ...]

    @property
    def measure_map(self):
        from music21 import repeat

        try:
            return tuple(repeat.Expander(self.repeat_part).measureMap())
        except (KeyError, ValueError, repeat.ExpanderException):
            return ()

    def auxiliary_supported(self, matched, measure_map=None):
        """Require recorded support for the merged extra line on the chosen route."""
        staff = self.original_staff
        if measure_map is not None:
            boundaries = [b.start / self.guide.ticks for b in self.guide.bars]
            boundaries.append((self.guide.bars[-1].start + self.guide.bars[-1].length) / self.guide.ticks)
            starts = self.guide.onsets.searchsorted(boundaries)
            staff = np.concatenate([staff[starts[i]:starts[i + 1]] for i in measure_map])
        auxiliary = np.isin(staff, self.auxiliary_staves)
        count = np.count_nonzero(auxiliary)
        if not count:
            return True
        confirmed = np.count_nonzero(auxiliary[list(matched.values())])
        return confirmed >= min(4, count) and confirmed / count >= 0.65


def eligible_multistaff_xml(root, *, certified_solo_piano=False):
    """Fast catalogue prefilter. Per-staff evidence is checked again at alignment."""
    parts = root.findall("part")
    labels = root.findall("part-list/score-part")
    if len(parts) != len(labels) or len(parts) != 1 and not (certified_solo_piano and len(parts) == 2):
        return False
    names = [root.findtext("work/work-title"), root.findtext("movement-title")]
    names.extend(c.text for c in root.findall("credit/credit-words"))
    if FOUR_HANDS.search(" ".join(s for s in names if s)):
        return False
    if any("piano" not in (p.findtext("part-name") or "").lower() for p in labels):
        return False
    if any(p.text not in {"1", "2", "3", "4"} for l in labels for p in l.findall("midi-instrument/midi-program")):
        return False
    count = sum(max((int(x.text) for x in p.findall("measure/attributes/staves")), default=1) for p in parts)
    return count in (3, 4)


def multistaff_readings(score, *, certified_solo_piano=False):
    """Yield full alternatives for a single instrument. A cue is not a second strike."""
    from music21 import expressions, stream

    parts = list(score.parts)
    if len(parts) not in (3, 4):
        return
    titles = [getattr(score.metadata, name, None) for name in ("title", "movementName", "alternativeTitle")]
    labels = " ".join(str(s) for s in titles + [p.partName for p in parts] if s)
    if FOUR_HANDS.search(labels):
        return
    if any("piano" not in (p.partName or "").lower() for p in parts):
        return
    instruments = [i for part in parts for i in part.getInstruments(returnDefault=False)]
    if any(i.midiProgram not in (None, 0, 1, 2, 3) for i in instruments):
        return
    groups = [re.sub(r"-Staff\d+$", "", str(p.id)) for p in parts]
    if len(set(groups)) > 1 and not certified_solo_piano:
        return

    sources, indices = [], []
    for i, part in enumerate(parts):
        if not part.recurse().notes:
            continue
        # read_guide reads only these attributes. Do not re-parent a source
        # part: Music21 uses its original sites for measure and spanner offsets.
        isolated = SimpleNamespace(parts=(part, stream.Part()), metadata=score.metadata)
        sources.append(read_guide(isolated))
        indices.append(i)
    if len(sources) < 2:
        return
    barlines = [[b.start / g.ticks for b in g.bars] for g in sources]
    visits = [set(np.searchsorted(bars, g.onsets, side="right") - 1) for bars, g in zip(barlines, sources)]
    core = sorted(sorted(range(len(sources)), key=lambda i: (len(visits[i]), len(sources[i].pitches)), reverse=True)[:2])
    upper, lower = core
    master = sources[upper]
    if groups[indices[upper]] != groups[indices[lower]] or indices[lower] != indices[upper] + 1:
        return
    if any(len(b) != len(master.bars) or not np.allclose(b, barlines[upper], atol=1 / 48, rtol=0) for b in barlines):
        return
    aux = sorted(set(range(len(sources))) - set(core))
    if any(len(visits[i]) > len(master.bars) / 3 for i in aux):
        return
    # An explicit Ossia identifies a replacement passage. Never combine both
    # readings of that passage to manufacture simultaneous voices or attacks.
    ossia_starts = set()
    for i in aux:
        for j, measure in enumerate(parts[indices[i]].getElementsByClass(stream.Measure)):
            if any(re.search(r"\bossia\b", str(e.content), re.IGNORECASE)
                   for e in measure.recurse().getElementsByClass(expressions.TextExpression)):
                ossia_starts.add(j)
    sections = []
    if ossia_starts:
        if len(aux) != 2 or visits[aux[0]] != visits[aux[1]]:
            return
        for _, sequence in groupby(enumerate(sorted(visits[aux[0]])), key=lambda row: row[1] - row[0]):
            run = [int(index) for _, index in sequence]
            if run[0] not in ossia_starts:
                return
            sections.append((run[0], run[-1]))
        if len(sections) > 3:
            return
    elif len(aux) > 1:
        return
    elif aux:
        addition = sources[aux[0]]
        other = Counter((q, p) for i in core for q, p in zip(sources[i].onsets, sources[i].pitches))
        duplicate = Counter(zip(addition.onsets, addition.pitches)) & other
        if sum(duplicate.values()) > len(addition.pitches) / 3:
            return

    ticks = lcm(*(g.ticks for g in sources))
    if ticks > 65520:
        return
    bars = [replace(b, start=b.start * ticks // master.ticks, length=b.length * ticks // master.ticks,
                    ticks_per_quarter=ticks) for b in master.bars]
    # Replacing only the written extent of each optional staff retains any
    # main-line upbeat or release outside the alternative in the same bar.
    spans = {}
    for j, (start, last) in enumerate(sections):
        for hand, src in enumerate(aux):
            g = sources[src]
            lo = barlines[upper][start]
            hi = (bars[last].start + bars[last].length) / ticks
            a, b = g.onsets.searchsorted([lo, hi])
            if b > a:
                spans[hand, j] = (g.onsets[a], max(g.ends[a:b]))

    def include(i, hand, q, selected):
        if not sections:
            return True
        for j, use in enumerate(selected):
            span = spans.get((hand, j))
            if span and span[0] <= q < span[1]:
                return use == (i in aux)
        return i in core

    for selected in product((False, True), repeat=len(sections)):
        alternatives = tuple(s for s, use in zip(sections, selected) if use)
        rows, decorations = [], []
        for i, g in enumerate(sources):
            hand = aux.index(i) if sections and i in aux else int(i >= lower)
            rows.extend((q, pitch, g.ends[j], hand, i, j) for j, (q, pitch) in enumerate(zip(g.onsets, g.pitches))
                        if include(i, hand, q, selected))
            decorations.extend(replace(d, staff=hand) for d in g.decorations if include(i, hand, d.onset, selected))
        rows.sort(key=lambda row: (row[0], row[1]))
        qs, ps, ends, staves, source, ids = zip(*rows)
        rhythms = {k: sources[i].rhythms[j] for k, (i, j) in enumerate(zip(source, ids)) if j in sources[i].rhythms}
        guide = Guide(np.array(ps), np.array(qs), np.array(ends), np.array(staves), bars, master.credits,
                      tuple(decorations), rhythms=rhythms)
        yield StaffReading(guide, parts[indices[upper]], len(parts), alternatives,
                           np.array([indices[i] for i in source]), tuple(indices[i] for i in aux))
