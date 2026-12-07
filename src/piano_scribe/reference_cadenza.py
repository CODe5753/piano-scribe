"""Reconcile measured ornamental runs only when the printed meter has independent support."""

from dataclasses import replace
from itertools import pairwise
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np


def _candidate(guide):
    bars = guide.bars
    if len(bars) < 3 or guide.measure_map:
        return None
    ticks = guide.ticks
    widths = np.array([b.length / ticks for b in bars])
    origins = np.array([b.start / ticks for b in bars])
    boundaries, positions, revised, repairs = [], [], [], []
    i = cursor = 0
    while i < len(bars):
        start, width, nominal = origins[i], widths[i], bars[i].nominal_length / ticks
        stop = start + width
        next_bar = i + 1
        pivot = None
        matching_neighbors = (0 < i < len(bars) - 1 and bars[i - 1].signature == bars[i].signature
                              and np.isclose(widths[i - 1], nominal))
        if matching_neighbors and np.isclose(width, nominal):
            j = i + 1
            while j < len(bars) and bars[j].signature == bars[i].signature and widths[j] <= nominal / 6:
                j += 1
            grouped = (j == i + 1 and widths[j] < nominal - 1 / 32
                       and bars[j].signature == bars[i].signature)
            if grouped:
                j += 1
            if ((grouped or j >= i + 5) and j < len(bars) and bars[j].signature == bars[i].signature
                    and np.isclose(widths[j], nominal)):
                # The run may be one short measure or several tiny numbered
                # measures. Both are the same underlying rhythm evidence.
                opening = (guide.onsets >= start) & (guide.onsets < stop)
                ornaments = (guide.onsets >= stop) & (guide.onsets < origins[j])
                q, e = guide.onsets[ornaments], guide.ends[ornaments]
                labels = np.searchsorted(origins[i + 1:j], q, side="right")
                if grouped:
                    steps = np.diff(np.r_[q, origins[j]])
                    regular = (len(q) >= 6 and np.isclose(q[0], stop) and len(set(guide.pitches[ornaments])) >= 3
                               and np.median(steps) <= nominal / 8 and np.allclose(steps, np.median(steps), atol=1e-5)
                               and np.allclose(e, np.r_[q[1:], origins[j]], atol=1e-5))
                else:
                    regular = np.array_equal(labels, np.arange(1, j - i))
                staves = guide.staves[ornaments]
                if (regular and set(guide.staves[opening]) == {0, 1} and len(np.unique(guide.onsets[opening])) == 1
                        and np.allclose(guide.ends[opening], stop) and len(set(staves)) == 1
                        and not np.any((guide.staves != staves[0]) & (guide.onsets < stop) & (guide.ends > stop + 1e-5))):
                    pivot, new_pivot = stop, cursor + nominal - min(1, nominal / 2)
                    next_bar, width = j, nominal
                    repairs.append((i, int(staves[0]), "short-run-measure" if grouped else "fragmented", j - i))
        elif (matching_neighbors and nominal < width <= 1.35 * nominal
              and bars[next_bar].signature == bars[i].signature and np.isclose(widths[next_bar], nominal)):
            on = (guide.onsets >= start) & (guide.onsets < stop)
            positions_in_bar = np.unique(guide.onsets[on & (guide.onsets > start + 1 / 48)])
            if len(positions_in_bar) >= 6 and positions_in_bar[0] - start >= nominal / 2:
                tail = on & (guide.onsets >= positions_in_bar[0])
                opening = on & ~tail
                if (set(guide.staves[opening]) == {0, 1} and len(set(guide.staves[tail])) == 1
                        and np.all(np.diff(positions_in_bar) <= nominal / 8)):
                    pivot = positions_in_bar[0]
                    new_pivot = cursor + pivot - start
                    width = nominal
                    repairs.append((i, int(guide.staves[tail][0]), "overfull", 1))
        boundaries.append(start)
        positions.append(cursor)
        if pivot is not None:
            boundaries.append(pivot)
            positions.append(new_pivot)
        revised.append(replace(bars[i], start=round(cursor * ticks), length=round(width * ticks)))
        cursor += width
        i = next_bar
    if not repairs:
        return None
    boundaries.append(origins[-1] + widths[-1])
    positions.append(cursor)

    def move(q):
        return np.interp(q, boundaries, positions)

    rhythms = {i: [(float(move(a)), float(move(b)), duration) for a, b, duration in segments]
               for i, segments in guide.rhythms.items()
               if all(np.isclose(move(b) - move(a), b - a) for a, b, _ in segments)}
    marked = tuple(replace(m, onset=float(move(m.onset)), end=float(move(m.end))) for m in guide.decorations)
    return replace(guide, onsets=move(guide.onsets), ends=move(guide.ends), bars=revised,
                   rhythms=rhythms, decorations=marked), repairs


def _meter_witness(file, guide, repairs):
    if file.suffix.lower() == ".krn":
        return False
    if any(what != "overfull" for _, _, what, _ in repairs):
        return False
    if file.suffix.lower() == ".mxl":
        with ZipFile(file) as archive:
            container = ET.fromstring(archive.read("META-INF/container.xml"))
            entry = container.find(".//{*}rootfile").get("full-path")
            xml = ET.fromstring(archive.read(entry))
    else:
        xml = ET.parse(file).getroot()
    # A silent, hidden overshoot in the accompanimental staff cannot extend
    # the beat when a regular note/rest already lands on the printed barline.
    targets = {i: staff for i, staff, _, _ in repairs}
    confirmed = set()
    parts = xml.findall("part")
    for staff_part, part in enumerate(parts):
        divisions = 1
        for i, measure in enumerate(part.findall("measure")):
            divisions = int(measure.findtext("attributes/divisions", str(divisions)))
            if i not in targets or measure.get("implicit") == "yes":
                continue
            expected = guide.bars[i].nominal_length / guide.ticks
            right = outside = False
            cursor = last = 0
            for element in measure:
                length = int(element.findtext("duration", "0"))
                if element.tag == "backup":
                    cursor -= length
                elif element.tag == "forward":
                    cursor += length
                elif element.tag == "note":
                    if element.find("chord") is None:
                        last = cursor
                        cursor += length
                    staff = int(element.findtext("staff", str(staff_part + 1))) - 1
                    if staff == targets[i]:
                        continue
                    end = (last + length) / divisions
                    delayed_chord = (abs(last / divisions) <= 1 / 48 and np.isclose(length / divisions, expected))
                    right |= np.isclose(end, expected) or delayed_chord
                    if end > expected + 1e-6 and not delayed_chord:
                        if element.find("rest") is None or element.get("print-object") != "no":
                            return False
                        outside = True
            if right and outside:
                confirmed.add(i)
    return confirmed == set(targets)


def _agree(a, b, ornaments=()):
    _, _, left, la, _, _ = a
    _, _, right, ra, _, _ = b
    ls = [(b.signature, round(b.start / left.ticks, 5), round(b.length / left.ticks, 5)) for b in left.bars]
    rs = [(b.signature, round(b.start / right.ticks, 5), round(b.length / right.ticks, 5)) for b in right.bars]
    if ls != rs:
        return False
    shared = sorted(la[0].keys() & ra[0].keys())
    if len(shared) < 24:
        return False
    pos = np.array([left.onsets[la[0][i]] for i in shared])
    q = pos - np.array([right.onsets[ra[0][i]] for i in shared])
    matches = abs(q) <= 1 / 16
    regular = np.ones(len(pos), dtype=bool)
    for lo, hi in ornaments:
        regular &= (pos < lo) | (pos >= hi)
    # The two editions may assign different rhythmic values to the actual
    # ornament. All intervening metered passages must independently agree.
    return (regular.sum() >= 24 and matches.mean() >= 0.95
            and regular.mean() >= 0.9 and matches[regular].mean() >= 0.98)


def reconcile_cadenzas(data, choices, *, explicit_file=False):
    """Return revised choices and JSON evidence, preserving a previously agreeing interpretation."""
    from .reference import _rank, align

    if not choices:
        return choices, []
    best = max(c[0] for c in choices)
    indices = [i for i, choice in enumerate(choices) if best - choice[0] <= 0.003]
    single = explicit_file and len(choices) == 1
    if not single and (len({choices[i][-1] for i in indices}) < 2
                       or all(_agree(choices[a], choices[b]) for a, b in pairwise(indices))):
        return choices, []
    proposed = list(choices)
    reports, forms, ornament_bars = [], set(), set()
    for i in indices:
        rank, file, original, aligned, reading, digest = choices[i]
        result = _candidate(original)
        if result is None:
            forms.add("original")
            continue
        guide, repairs = result
        if reading or (single and not _meter_witness(file, original, repairs)):
            return choices, []
        confirmed = align(data, guide)
        if not confirmed or len(confirmed[0]) < len(aligned[0]) * 0.98:
            return choices, []
        new_rank = _rank(data, guide, confirmed)
        if new_rank < rank - 0.003:
            return choices, []
        proposed[i] = new_rank, file, guide, confirmed, reading, digest
        forms.add(frozenset("overfull" if kind == "overfull" else "separate-run" for _, _, kind, _ in repairs))
        collapsed = 0
        for index, _, _, count in repairs:
            bar = guide.bars[index - collapsed]
            ornament_bars.add((bar.start / guide.ticks, (bar.start + bar.length) / guide.ticks))
            collapsed += count - 1
        reports.append({"sha256": digest, "source": "opposite staff" if single else "agreeing editions",
                        "measures": [{"first": bar + 1, "count": count, "encoding": kind}
                                     for bar, _, kind, count in repairs]})
    if not single and (len(forms) < 2 or not all(_agree(proposed[a], proposed[b], ornament_bars)
                                                 for a in indices for b in indices if a < b)):
        return choices, []
    if not reports:
        return choices, []
    if not single:
        chosen = min(indices, key=lambda i: (-proposed[i][0], proposed[i][-1]))
        proposed = [c for i, c in enumerate(proposed) if i == chosen or i not in indices]
    return proposed, reports
