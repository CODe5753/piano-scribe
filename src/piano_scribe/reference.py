"""Borrow written positions from a locally supplied score of the same performance."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from fractions import Fraction
from hashlib import file_digest
from itertools import groupby
from math import lcm
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

import numpy as np
from rapidfuzz.distance import Levenshtein

from .notation import _audit
from .reference_passages import (
    LocalPassage,
    infer_subdivision,
    recover_passages,
    weak_windows,
)
from .score_grid import _TICKS, _assign_staves, _grand_staff, _Measure, _sustain_spans


@dataclass(frozen=True)
class Decoration:
    onset: float
    end: float
    pitch: int
    staff: int
    kind: str


@dataclass
class Guide:
    pitches: np.ndarray
    onsets: np.ndarray
    ends: np.ndarray
    staves: np.ndarray
    bars: list[_Measure]
    credits: dict[str, str] = field(default_factory=dict)
    decorations: tuple[Decoration, ...] = ()
    measure_map: tuple[int, ...] = ()
    rhythms: dict = field(default_factory=dict)
    local_passages: tuple[LocalPassage, ...] = ()
    performance_clock: dict = field(default_factory=dict)
    chord_clock: dict = field(default_factory=dict)

    @property
    def ticks(self):
        return self.bars[0].ticks_per_quarter


def read_guide(score):
    from music21 import chord, expressions, harmony, key, meter, note, stream

    if len(score.parts) != 2:
        raise ValueError("양손 보표 두 개로 구성된 피아노 악보가 필요합니다.")
    rows, decorations, segments = [], [], []
    for staff, part in enumerate(score.parts):
        tied = {}
        for obj in part.recurse().notes:
            if not isinstance(obj, (note.Note, chord.Chord)) or isinstance(obj, harmony.Harmony):
                continue
            start = float(obj.getOffsetInHierarchy(part))
            end = start + float(obj.quarterLength)
            if obj.duration.isGrace:
                decorations.extend(Decoration(start, start, p.midi, staff, "grace") for p in obj.pitches)
                continue
            if end <= start:
                continue
            for mark in obj.expressions:
                if isinstance(mark, (expressions.Trill, expressions.GeneralMordent, expressions.Turn)):
                    # The upper head carries the ornament sign on a chord.
                    decorations.append(Decoration(start, end, max(p.midi for p in obj.pitches), staff, "ornament"))
            voice = obj.activeSite.id if isinstance(obj.activeSite, stream.Voice) else None
            for member in obj.notes if isinstance(obj, chord.Chord) else (obj,):
                pitch = member.pitch.midi
                identity = (pitch, voice)
                kind = member.tie.type if member.tie else None
                if kind in {"continue", "stop"}:
                    if identity in tied:
                        rows[tied[identity]][1] = end
                        segments[tied[identity]].append((start, end, obj.duration))
                        if kind == "stop":
                            del tied[identity]
                    continue
                if kind == "start":
                    tied[identity] = len(rows)
                rows.append([start, end, pitch, staff])
                segments.append([(start, end, obj.duration)])
    if not rows:
        raise ValueError("참조 악보에 박 위치가 있는 음표가 없습니다.")
    # A binary/triplet grid rounds real septuplets to unreadable 48:31 ratios.
    # Bounded rational recovery also tolerates imprecisely exported source files.
    ticks = _TICKS
    denominators = Counter()
    for q in {x for row in rows for x in row[:2]}:
        value = Fraction(q).limit_denominator(96)
        if abs(float(value) - q) <= 1e-7:
            denominators[value.denominator] += 1
    for denominator, _ in denominators.most_common():
        candidate = lcm(ticks, denominator)
        if candidate <= 65520:
            ticks = candidate
    measures = list(score.parts[0].getElementsByClass(stream.Measure))
    bars = []
    ratio, fifths = "4/4", 0
    for index, measure in enumerate(measures):
        signature = measure.recurse().getElementsByClass(meter.TimeSignature).first()
        tonality = measure.recurse().getElementsByClass(key.KeySignature).first()
        if signature:
            ratio = signature.ratioString
        if tonality:
            fifths = tonality.sharps or 0
        start = round(float(measure.offset) * ticks)
        if index + 1 < len(measures):
            end = round(float(measures[index + 1].offset) * ticks)
        else:
            end = round(max(float(measure.offset + measure.duration.quarterLength), max(r[1] for r in rows)) * ticks)
        if end > start:
            bars.append(_Measure(start, end - start, ratio, fifths, ticks))
    if not bars or bars[0].start != 0:
        raise ValueError("참조 악보의 마디 경계를 읽을 수 없습니다.")
    order = sorted(range(len(rows)), key=lambda i: (rows[i][0], rows[i][2]))
    ordered = np.asarray([rows[i] for i in order])
    rhythms = {g: segments[i] for g, i in enumerate(order) if len(segments[i]) > 1 or
               any(t.numberNotesActual not in (2, 3) for t in segments[i][0][2].tuplets)}
    credits = {}
    for name in ("title", "composer", "copyright"):
        value = getattr(score.metadata, name, None)
        if value:
            credits[name] = str(value)
    return Guide(ordered[:, 2].astype(int), ordered[:, 0], ordered[:, 1], ordered[:, 3].astype(int),
                 bars, credits, tuple(decorations), rhythms=rhythms)


def _unfold(guide, measure_map):
    # music21's stream expansion can close trailing staff-specific silence and
    # move one staff ahead of the other. Unfold both against original barlines.
    measure_map = tuple(measure_map)
    cursor = 0
    bars, pitches, starts, ends, staves, decorations = [], [], [], [], [], []
    rhythms = {}
    for _, sequence in groupby(enumerate(measure_map), key=lambda pair: pair[1] - pair[0]):
        indices = [bar_index for _, bar_index in sequence]
        first, last = guide.bars[indices[0]], guide.bars[indices[-1]]
        stop = (last.start + last.length) / guide.ticks
        origin = first.start / guide.ticks
        take = slice(*guide.onsets.searchsorted([origin, stop]))
        shift = cursor / guide.ticks - origin
        for i, parts in guide.rhythms.items():
            if take.start <= i < take.stop and parts[-1][1] <= stop:
                rhythms[len(starts) + i - take.start] = [(a + shift, b + shift, dur) for a, b, dur in parts]
        pitches.extend(guide.pitches[take])
        starts.extend(guide.onsets[take] + shift)
        ends.extend(np.minimum(guide.ends[take], stop) + shift)
        staves.extend(guide.staves[take])
        decorations.extend(replace(d, onset=d.onset + shift, end=min(d.end, stop) + shift)
                           for d in guide.decorations if origin <= d.onset < stop)
        for i in indices:
            bars.append(replace(guide.bars[i], start=cursor))
            cursor += guide.bars[i].length
    return Guide(np.asarray(pitches), np.asarray(starts), np.asarray(ends), np.asarray(staves),
                 bars, guide.credits, tuple(decorations), tuple(measure_map), rhythms)


def _chord_order(seconds, pitches, span=0.03):
    """Flatten performed chords in pitch order despite a few milliseconds of finger spread."""
    order = np.argsort(seconds, kind="stable")
    result = []
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and seconds[order[j]] - seconds[order[i]] <= span:
            j += 1
        result.extend(sorted(order[i:j], key=pitches.__getitem__))
        i = j
    return np.asarray(result)


def _anchors(pairs, seconds, onsets):
    ordered = sorted((onsets[g], seconds[p]) for p, g in pairs)
    times, quarters = [], []
    for q, members in groupby(ordered, key=lambda row: row[0]):
        sec = median(pair[1] for pair in members)
        if not times or sec > times[-1]:
            times.append(sec)
            quarters.append(q)
    return np.asarray(times), np.asarray(quarters)


def _warp(values, anchors):
    times, quarters = anchors
    out = np.interp(values, times, quarters)
    # Four written quarters give end notes and pedal releases a local tempo
    # even when notes within the final chord are played a few milliseconds apart.
    for i, j, mask in (
        (0, min(len(times) - 1, np.searchsorted(quarters, quarters[0] + 4)), values < times[0]),
        (-1, max(0, np.searchsorted(quarters, quarters[-1] - 4) - 1), values > times[-1]),
    ):
        if i != j and times[j] != times[i]:
            out[mask] = quarters[i] + (values[mask] - times[i]) * (quarters[j] - quarters[i]) / (times[j] - times[i])
    return out


def _nearby(pitches, estimated, guide):
    """Find an ordered matching per key, scoring each edge by attack-time agreement."""
    matched = {}
    for pitch in np.unique(pitches):
        targets = np.flatnonzero(guide.pitches == pitch)
        if not len(targets):
            continue
        hits = np.flatnonzero(pitches == pitch)
        hits = hits[np.argsort(estimated[hits], kind="stable")]
        beats = guide.onsets[targets]
        # A Fenwick tree stores the best path ending before each score head.
        # The number of edges follows the local time window, even in long trills.
        tree = [(0., -1)] * (len(targets) + 1)
        edges = []

        def best_before(index, tree):
            best = (0., -1)
            while index:
                if tree[index][0] > best[0]:
                    best = tree[index]
                index -= index & -index
            return best

        for hit in hits:
            position = estimated[hit]
            low, high = beats.searchsorted([position - 0.49, position + 0.49])
            candidates = []
            for col in range(low, high):
                score, predecessor = best_before(col, tree)
                score += 4 - ((beats[col] - position) / 0.49) ** 2
                candidates.append((col + 1, (score, len(edges))))
                edges.append((int(hit), int(targets[col]), predecessor))
            # Defer updates until every candidate for this finger strike is scored.
            for index, candidate in candidates:
                while index < len(tree):
                    if candidate[0] > tree[index][0]:
                        tree[index] = candidate
                    index += index & -index
        _, edge = best_before(len(targets), tree)
        while edge != -1:
            hit, target, edge = edges[edge]
            matched[hit] = target
    return matched


def _decorated_attacks(pitches, seconds, guide, matched, anchors):
    """Match only measured attacks to a written grace pitch or a realized ornament."""
    if not guide.decorations:
        return {}
    extras = np.array(sorted(set(range(len(pitches))) - matched.keys()), dtype=int)
    if not len(extras):
        return {}
    positions = _warp(seconds, anchors)
    times, quarters = anchors
    # Written grace runs can occupy part of the preceding beat in an expressive
    # performance. The attachment must also lie close in physical time.
    nearby = []
    for mark_index, mark in enumerate(guide.decorations):
        if mark.kind != "grace":
            continue
        delta = np.abs(positions[extras] - mark.onset)
        time = np.interp(mark.onset, quarters, times)
        for index in np.flatnonzero((pitches[extras] == mark.pitch) & (delta <= 1.)
                                    & (np.abs(seconds[extras] - time) <= 0.65)):
            nearby.append((delta[index], int(extras[index]), mark_index, mark))
    classified, used = {}, set()
    for _, hit, index, mark in sorted(nearby, key=lambda row: row[:2]):
        if hit not in classified and index not in used:
            classified[hit] = mark
            used.add(index)

    for mark in guide.decorations:
        if mark.kind != "ornament":
            continue
        main = [i for i, g in matched.items() if guide.onsets[g] == mark.onset and pitches[i] == mark.pitch]
        if not main:
            continue
        # Require a real, rapid alternation involving the written principal.
        # Repeated notes of accompaniment on other keys cannot license an ornament.
        hits = [int(i) for i in extras if i not in classified and abs(pitches[i] - mark.pitch) <= 2
                and mark.onset - 0.40 <= positions[i] <= mark.end + 0.12]
        for neighbor in sorted({int(pitches[i]) for i in hits} - {mark.pitch}):
            sequence = sorted([i for i in hits if pitches[i] in (mark.pitch, neighbor)] + main,
                              key=seconds.__getitem__)
            runs = [[]]
            for i in sequence:
                if runs[-1]:
                    prev = runs[-1][-1]
                    if pitches[i] == pitches[prev] or seconds[i] - seconds[prev] > 0.21:
                        runs.append([])
                runs[-1].append(i)
            for run in runs:
                if len(run) >= 3 and any(i in main for i in run):
                    classified.update((i, mark) for i in run if i not in matched)
    return classified


def _covered(ids, size):
    return weak_windows(ids, size) == []


def align(data, guide, *, partial_routes=None):
    pitches, seconds = data["ref_pitch"], data["ref_onset"]
    size = len(guide.pitches)
    sounding = set(zip(guide.onsets, guide.pitches))
    shared = sum((Counter(p for _, p in sounding) & Counter(pitches)).values())
    if min(len(sounding), len(pitches)) < 12 or shared < 0.86 * max(len(sounding), len(pitches)):
        return None
    order = _chord_order(seconds, pitches)
    # A global minimum-edit alignment keeps similar repetitions in sequence,
    # even when individual runs acquire extra or missing notes in performance.
    blocks = Levenshtein.opcodes(guide.pitches.tolist(), pitches[order].tolist()).as_matching_blocks()
    seeds = [(order[b.b + i], b.a + i) for b in blocks if b.size >= 2 for i in range(b.size)]
    if len(seeds) < max(10, min(size, len(pitches)) // 6):
        return None
    anchors = _anchors(seeds, seconds, guide.onsets)
    if len(anchors[0]) < 4:
        return None
    for _ in range(2):
        matched = _nearby(pitches, _warp(seconds, anchors), guide)
        if len(matched) < 0.84 * max(len(sounding), len(pitches)):
            return None
        anchors = _anchors(matched.items(), seconds, guide.onsets)
        if len(anchors[0]) < 4:
            return None
    decorations = _decorated_attacks(pitches, seconds, guide, matched, anchors)
    measured = {(guide.onsets[g], guide.pitches[g]) for g in matched.values()}
    accounted = matched.keys() | decorations.keys()
    if min(len(accounted) / len(pitches), len(measured) / len(sounding)) < 0.90:
        return None
    if not _covered(accounted, len(pitches)) or not _covered(
            (i for i, key in enumerate(zip(guide.onsets, guide.pitches)) if key in measured), size):
        if partial_routes is not None:
            recovery = recover_passages(guide, data, matched, anchors, decorations, measured, order)
            if recovery is not None:
                passages, retained, ornaments = recovery
                clock = _anchors(retained.items(), seconds, guide.onsets)
                partial_routes.append((replace(guide, local_passages=passages), (retained, clock, ornaments)))
        return None
    return matched, anchors, decorations


def _rank(data, guide, aligned):
    matched, (times, quarters), decorated = aligned
    # Give rare keys more influence than accompaniment notes repeated throughout
    # a movement. Leave each beat out when measuring attack-time agreement.
    sounding = sorted(set(zip(guide.onsets, guide.pitches)))
    frequencies = Counter(p for _, p in sounding)
    weights = {p: 1 / np.sqrt(n) for p, n in frequencies.items()}
    pids = np.array(list(matched), dtype=int)
    gids = np.array(list(matched.values()), dtype=int)
    mass = np.array([weights[p] for p in guide.pitches[gids]])
    expected = times.copy()
    expected[1:-1] = times[:-2] + (times[2:] - times[:-2]) * (quarters[1:-1] - quarters[:-2]) / (quarters[2:] - quarters[:-2])
    residual = abs(np.interp(guide.onsets[gids], quarters, expected) - data["ref_onset"][pids])
    timing = np.average(1 / (1 + (residual / 0.08) ** 2), weights=mass)
    precision = (len(matched) + len(decorated)) / len(data["ref_pitch"])
    covered = {(guide.onsets[g], guide.pitches[g]) for g in gids}
    recall = sum(weights[p] for _, p in covered) / sum(weights[p] for _, p in sounding)
    return float(2 * precision * recall / (precision + recall) * (0.95 + 0.05 * timing))


def _write_graces(tree, data, guide, aligned):
    """Place each observed grace in played order, keeping its principal chord intact."""
    from duet.readable.spelling import Speller

    matched, _, decorated = aligned
    by_staff = defaultdict(list)
    measures = tree.findall("part/measure")
    divisions = 1
    steps = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
    for bar_index, measure in enumerate(measures):
        cursor = last_start = 0
        for child in measure:
            if child.tag == "attributes":
                divisions = int(child.findtext("divisions", str(divisions)))
            elif child.tag == "backup":
                cursor -= int(child.findtext("duration"))
            elif child.tag == "forward":
                cursor += int(child.findtext("duration"))
            elif child.tag == "note":
                if child.find("chord") is None:
                    last_start = cursor
                    first = child
                    cursor += int(child.findtext("duration", "0"))
                pitch = child.find("pitch")
                if pitch is None or child.find("tie[@type='stop']") is not None:
                    continue
                key = 12 * (int(pitch.findtext("octave")) + 1) + steps[pitch.findtext("step")] + int(pitch.findtext("alter", "0"))
                tick = guide.bars[bar_index].start + round(last_start * guide.ticks / divisions)
                staff = int(child.findtext("staff", "1")) - 1
                by_staff[staff].append((tick, key, bar_index, first, child.findtext("voice", "1")))

    principal_times = {(guide.onsets[g], guide.pitches[g], guide.staves[g]): data["ref_onset"][i]
                       for i, g in matched.items()}
    groups = defaultdict(list)
    for i, mark in decorated.items():
        tick = round(mark.onset * guide.ticks)
        heads = by_staff[mark.staff]
        if not heads:
            raise ValueError("꾸밈음을 연결할 연주 음표를 찾을 수 없습니다.")
        _, _, bar_index, first, voice = min(heads, key=lambda row: (
            abs(row[0] - tick), row[1] != mark.pitch if mark.kind == "ornament" else row[0] < tick,
            abs(row[1] - mark.pitch)))
        principal = principal_times.get((mark.onset, mark.pitch, mark.staff))
        after = mark.kind == "ornament" and principal is not None and data["ref_onset"][i] > principal
        groups[bar_index, first, voice, mark.staff, after].append(i)
    for (bar_index, head, voice, staff, after), hits in groups.items():
        measure = measures[bar_index]
        members = list(measure)
        index = members.index(head)
        if after:
            index += 1
            while index < len(members) and members[index].find("chord") is not None:
                index += 1
        speller = Speller(guide.bars[bar_index].fifths)
        for i in sorted(hits, key=data["ref_onset"].__getitem__):
            step, alter, octave = speller.spell(int(data["ref_pitch"][i]))
            grace = ElementTree.Element("note")
            ElementTree.SubElement(grace, "grace", {"slash": "yes"})
            pitch = ElementTree.SubElement(grace, "pitch")
            ElementTree.SubElement(pitch, "step").text = step
            if alter:
                ElementTree.SubElement(pitch, "alter").text = str(alter)
            ElementTree.SubElement(pitch, "octave").text = str(octave)
            ElementTree.SubElement(grace, "voice").text = voice
            ElementTree.SubElement(grace, "type").text = "eighth"
            ElementTree.SubElement(grace, "staff").text = str(staff + 1)
            measure.insert(index, grace)
            index += 1


def _write(data, guide, aligned, xml, title):
    from .score_scale import _events

    matched, anchors, decorated = aligned
    pitches = data["ref_pitch"]
    limit = guide.bars[-1].start + guide.bars[-1].length
    # Preserve extra performed attacks. A local sixteenth grid supplies a written
    # position for extras while matched events inherit their source subdivisions.
    position = _warp(data["ref_onset"], anchors)
    ticks = guide.ticks
    starts = np.rint(position * 4).astype(int) * (ticks // 4)
    projected_ends = _warp(data["ref_offset"], anchors)
    ends = np.rint(projected_ends * 4).astype(int) * (ticks // 4)
    inferred = np.zeros(len(pitches), dtype=bool)
    for passage in guide.local_passages:
        inside = (position >= passage.start) & (position <= passage.stop)
        if np.any(inside):
            division = infer_subdivision(position[inside])
            starts[inside] = np.rint(position[inside] * division).astype(int) * (ticks // division)
            ends[inside] = np.rint(projected_ends[inside] * division).astype(int) * (ticks // division)
            inferred |= inside
    chord_beats = np.unique(guide.onsets)
    for i in set(range(len(pitches))) - matched.keys() - decorated.keys():
        # In locally inferred runs, only corroborated notes inherit a written onset.
        if inferred[i]:
            continue
        # A played variant can coincide with an existing triplet or chord.
        index = chord_beats.searchsorted(position[i])
        near = chord_beats[max(0, index - 1):index + 1]
        nearest = min(near, key=lambda q: abs(q - position[i]))
        if abs(nearest - position[i]) <= 0.10:
            starts[i] = round(nearest * ticks)
    starts = np.clip(starts, 0, limit - 1)
    staves = _assign_staves(starts, pitches)
    for i, g in matched.items():
        starts[i] = round(guide.onsets[g] * ticks)
        ends[i] = round(guide.ends[g] * ticks)
        staves[i] = guide.staves[g]
    # Two scored voices can share one piano key at the same instant. Add a
    # second head only where this particular edition actually distinguishes it.
    occupied = set(matched.values())
    simultaneous = {(guide.onsets[g], guide.pitches[g]) for g in occupied}
    unisons = [g for g, head in enumerate(zip(guide.onsets, guide.pitches))
               if g not in occupied and head in simultaneous]
    if unisons:
        starts = np.append(starts, np.rint(guide.onsets[unisons] * ticks).astype(int))
        ends = np.append(ends, np.rint(guide.ends[unisons] * ticks).astype(int))
        staves = np.append(staves, guide.staves[unisons])
        pitches = np.append(pitches, guide.pitches[unisons])
    ends = np.clip(np.maximum(starts + ticks // _TICKS, ends), 1, limit)
    pedal = _sustain_spans(data, _warp(data["pedal_time"], anchors) * (ticks / _TICKS), limit - 1)
    times, quarters = anchors
    bpm = round(float(60 * (quarters[-1] - quarters[0]) / (times[-1] - times[0])), 1)
    measured = np.ones(len(pitches), dtype=bool)
    measured[list(decorated)] = False
    written_rhythm = {}
    for g in occupied.union(unisons):
        if g in guide.rhythms:
            group = (round(guide.onsets[g] * ticks), round(guide.ends[g] * ticks), guide.staves[g])
            written_rhythm[group] = {round(a * ticks): (round(b * ticks), dur) for a, b, dur in guide.rhythms[g]}
    engraving = (xml, title, bpm, guide.bars, starts[measured], ends[measured], pitches[measured],
                 staves[measured], pedal)
    def bar_discrepancies():
        _, printed, _, _ = _events(xml, guide.bars[0].signature)
        if len(printed) != len(guide.bars):
            return max(len(printed), len(guide.bars))
        return sum(abs(float(length) - bar.length / ticks) > 1 / 1000
                   for (_, length, _, _), bar in zip(printed, guide.bars))

    _grand_staff(*engraving, written_rhythm=written_rhythm)
    discrepancies = bar_discrepancies()
    if discrepancies or _audit(xml)[0] != Counter(pitches[measured]):
        _grand_staff(*engraving, written_rhythm=written_rhythm, preserve_reattacks=True)
        discrepancies = bar_discrepancies()
    if decorated or guide.performance_clock or "composer" in guide.credits or "copyright" in guide.credits:
        tree = ElementTree.parse(xml)
        if decorated:
            _write_graces(tree, data, guide, aligned)
        identification = tree.find("identification")
        if "composer" in guide.credits:
            composer = ElementTree.Element("creator", {"type": "composer"})
            composer.text = guide.credits["composer"]
            identification.insert(0, composer)
        if "copyright" in guide.credits:
            rights = ElementTree.Element("rights")
            rights.text = guide.credits["copyright"]
            identification.insert(len(identification.findall("creator")), rights)
        if guide.performance_clock:
            rights = ElementTree.Element("rights")
            pianists = ", ".join(guide.performance_clock["bridges"])
            rights.text = (f"Timing adapted from ASAP v1.2 ({pianists}), F. Foscarin et al., "
                           "CC BY-NC-SA 4.0. https://github.com/fosfrancesco/asap-dataset")
            identification.insert(len(identification.findall("creator")) + len(identification.findall("rights")), rights)
        tree.write(xml, encoding="utf-8", xml_declaration=True)
    observed, details = _audit(xml)
    if observed != Counter(pitches):
        raise ValueError("참조 악보 정렬 중 연주 타건 수가 달라졌습니다.")
    if guide.measure_map:
        from .reference_repeats import fold_equivalent_repeats

        repeat_layout = fold_equivalent_repeats(xml, guide.measure_map)
        if repeat_layout["folded"]:
            _, details = _audit(xml)
        details["repeat_layout"] = repeat_layout
        details["playback_score_heads"] = observed.total()
    return dict(details, engine="performance + reference MusicXML", input_notes=len(data["ref_pitch"]),
                shared_key_heads=len(unisons), grace_attacks=len(decorated),
                meter=guide.bars[0].signature, bpm=bpm, sustain_spans=len(pedal),
                midi_input_cleanup=data["midi_input_cleanup"], warnings=(
                    [f"조판한 {discrepancies}개 마디의 길이가 정렬한 판본과 달라 박 위치 확인이 필요합니다."]
                    if discrepancies else []))


def _match_route(data, original, part):
    from music21 import bar, repeat

    partial_routes = []

    def fallback():
        if partial_routes:
            first, aligned = partial_routes[0]
            identity = tuple(range(len(original.bars)))
            if all((g.measure_map or identity) == (first.measure_map or identity) for g, _ in partial_routes):
                return first, aligned
        return original, None

    aligned = align(data, original, partial_routes=partial_routes)
    if aligned:
        return original, aligned
    bar_repeats = part.recurse().getElementsByClass(bar.Repeat).first()
    commands = part.recurse().getElementsByClass(repeat.RepeatExpression).first()
    if not (bar_repeats or commands):
        return fallback()
    route = None
    if bar_repeats:
        try:
            route = repeat.Expander(part).measureMap()
            guide = _unfold(original, route)
            aligned = align(data, guide, partial_routes=partial_routes)
            if aligned:
                return guide, aligned
        except (repeat.ExpanderException, ValueError, KeyError):
            pass
    if commands:
        from .reference_return import infer_printed_return

        performed = infer_printed_return(data, original, part)
    else:
        from .reference_route import infer_repeat_route

        performed = infer_repeat_route(data, original, part, route)
    if performed is not None:
        guide = _unfold(original, performed)
        aligned = align(data, guide, partial_routes=partial_routes)
        if aligned:
            return guide, aligned
    return fallback()


def read_edition(path):
    from music21 import converter

    if path.suffix.lower() == ".krn":
        import verovio
        from music21.exceptions21 import Music21Exception

        # Verovio keeps Humdrum repeat barlines and separate spines in its MEI.
        engraver = verovio.toolkit()
        if not engraver.loadData(path.read_text(encoding="utf-8")):
            raise ValueError("Humdrum 악보를 읽을 수 없습니다.")
        try:
            return converter.parseData(engraver.getMEI(), format="mei")
        except (AttributeError, Music21Exception):
            # Some valid MEI tuplets begin or end on a rest, which music21
            # attempts to beam. Its independent native Kern parser can read them.
            try:
                return converter.parse(str(path), format="humdrum", forceSource=True)
            except AttributeError as exc:
                raise ValueError("Humdrum의 성부 또는 잇단음표를 읽을 수 없습니다.") from exc
    return converter.parse(str(path), forceSource=True)


def reference_score(midi, path: Path, xml, title):
    """Try a file or a local collection. Return None when no complete performance matches."""
    from duet.midi import read_performance_midi
    from music21.exceptions21 import Music21Exception

    data = read_performance_midi(midi)
    extensions = {".musicxml", ".mxl", ".xml", ".krn"}
    if path.is_dir():
        files = sorted(p for p in path.rglob("*") if p.suffix.lower() in extensions and p.is_file())
    elif path.is_file():
        if path.suffix.lower() not in extensions:
            raise ValueError(f"참조 악보는 MusicXML, MXL 또는 Humdrum KERN 파일이어야 합니다. {path.name}")
        files = [path]
    else:
        raise ValueError(f"참조 악보 또는 폴더를 찾을 수 없습니다. {path}")
    choices, deferred_clocks, deferred_chords = [], [], []
    examined, unreadable = 0, 0
    for file in files:
        try:
            with file.open("rb") as handle:
                digest = file_digest(handle, "sha256").hexdigest()
            score = read_edition(file)
            if len(score.parts) == 2:
                readings = [(read_guide(score), score.parts[0], None)]
            else:
                from .reference_multistaff import (
                    VERIFIED_MULTISTAFF,
                    multistaff_readings,
                )

                readings = [(r.guide, r.repeat_part, r) for r in multistaff_readings(
                    score, certified_solo_piano=digest in VERIFIED_MULTISTAFF,
                )]
                if not readings:
                    raise ValueError("독주 피아노의 두 보표로 옮길 수 있는 판본이 필요합니다.")
        except (OSError, ValueError, BadZipFile, ParseError, Music21Exception) as exc:
            if path.is_file():
                raise ValueError(f"참조 악보를 읽을 수 없습니다. {file.name}: {exc}") from exc
            unreadable += 1
            continue
        examined += 1
        for original, part, reading in readings:
            guide, aligned = _match_route(data, original, part)
            if not aligned:
                if len(readings) == 1:
                    deferred_chords.append((file, original, reading, digest))
                    from .performance_templates import load_performance_templates

                    templates = load_performance_templates(digest)
                    if templates:
                        deferred_clocks.append((file, original, reading, digest, templates))
                continue
            if reading and not reading.auxiliary_supported(aligned[0], guide.measure_map or None):
                continue
            rank = _rank(data, guide, aligned)
            choices.append((rank, file, guide, aligned, reading, digest))
    audit = {"examined": examined, "unreadable": unreadable, "accepted": False}
    if not choices and deferred_clocks:
        from .performance_clock import align_via_performances

        for file, original, reading, digest, templates in deferred_clocks:
            aligned, evidence = align_via_performances(data, original, templates)
            if aligned and reading and not reading.auxiliary_supported(aligned[0]):
                aligned = None
                evidence = dict(evidence, accepted=False, reason="unconfirmed auxiliary staff")
            audit.setdefault("performance_clock_attempts", []).append(dict(evidence, edition_sha256=digest))
            if aligned:
                guide = replace(original, performance_clock=evidence)
                choices.append((_rank(data, guide, aligned), file, guide, aligned, reading, digest))
    if not choices and deferred_chords:
        from .reference_chords import align_chords

        for file, original, reading, digest in deferred_chords:
            aligned, evidence = align_chords(data, original)
            if aligned and reading and not reading.auxiliary_supported(aligned[0]):
                aligned = None
                evidence = dict(evidence, accepted=False, reason="unconfirmed auxiliary staff")
            audit.setdefault("chord_clock_attempts", []).append(dict(evidence, edition_sha256=digest))
            if aligned:
                guide = replace(original, chord_clock=evidence)
                choices.append((_rank(data, guide, aligned), file, guide, aligned, reading, digest))
    if not choices:
        return None, audit
    # An independently matching complete edition takes precedence over a partial one.
    complete = [choice for choice in choices if not choice[2].local_passages]
    if complete:
        choices = complete
    from .reference_cadenza import reconcile_cadenzas

    # The human beat annotations refer to this particular edition's unmodified bar map.
    if not choices[0][2].performance_clock:
        choices, cadenzas = reconcile_cadenzas(data, choices, explicit_file=path.is_file())
        if cadenzas:
            audit["cadenza_barlines"] = cadenzas
    # A digest tiebreak is independent of directory traversal and filenames.
    choices.sort(key=lambda item: (-item[0], item[-1]))
    rank, source, guide, aligned, reading, digest = choices[0]
    equivalent_count = 1
    for other_rank, other_file, other, alignment, _, _digest in choices[1:]:
        if rank - other_rank > 0.003:
            break
        indices = sorted(aligned[0].keys() & alignment[0].keys())
        if not indices:
            audit["ambiguous_files"] = [source.name, other_file.name]
            return None, audit
        q = np.array([guide.onsets[aligned[0][i]] for i in indices])
        r = np.array([other.onsets[alignment[0][i]] for i in indices])
        bars = [round(b.start / guide.ticks - q[0], 6) for b in guide.bars]
        other_bars = [round(b.start / other.ticks - r[0], 6) for b in other.bars]
        if bars != other_bars or np.mean(abs((q - q[0]) - (r - r[0])) > 1 / 16) > 0.02:
            audit["ambiguous_files"] = [source.name, other_file.name]
            return None, audit
        if any(a.signature != b.signature for a, b in zip(guide.bars, other.bars)):
            audit.setdefault("equivalent_meter_editions", []).append({
                "file": other_file.name, "first_meter": other.bars[0].signature,
                "matching_score": round(other_rank, 5),
            })
        equivalent_count += 1
    # A malformed tuplet or an unrepresentable source layout can still fail
    # after alignment. Publish only an audited engraving and try a verified
    # equivalent edition before falling back to the recording.
    with TemporaryDirectory(dir=Path(xml).parent) as temporary:
        draft = Path(temporary) / "score.musicxml"
        for rank, source, guide, aligned, reading, digest in choices[:equivalent_count]:
            try:
                details = _write(data, guide, aligned, draft, title)
            except (ValueError, Music21Exception) as exc:
                audit.setdefault("engraving_errors", []).append({"sha256": digest, "reason": str(exc)})
                continue
            draft.replace(xml)
            break
        else:
            return None, audit
    count = len(aligned[0])
    matched, (times, quarters), decorated = aligned
    sounding = {(guide.onsets[g], guide.pitches[g]) for g in matched.values()}
    omitted = [{"quarter": round(float(q), 4), "pitch": int(p), "staff": int(s) + 1,
                    "projected_seconds": round(float(np.interp(q, quarters, times)), 4)}
               for q, p, s in zip(guide.onsets, guide.pitches, guide.staves) if (q, p) not in sounding]
    variants = [{"seconds": round(float(data["ref_onset"][i]), 4), "pitch": int(p), "velocity": int(data["ref_vel"][i]),
                     "notation": decorated[i].kind if i in decorated else "measured"}
                for i, p in enumerate(data["ref_pitch"]) if i not in matched]
    audit.update(accepted=True, file=str(source.resolve()), matched_attacks=count,
                 performance_only=len(data["ref_pitch"]) - count, reference_only=len(guide.pitches) - count,
                 omitted_reference_heads=len(guide.pitches) - count - details["shared_key_heads"],
                 performed_variants=variants, unconfirmed_edition_heads=omitted, matching_score=round(rank, 5),
                 repeats_expanded=bool(guide.measure_map), credits=guide.credits, sha256=digest)
    if guide.performance_clock:
        audit["performance_clock"] = guide.performance_clock
        details["warnings"].append(f"같은 곡의 다른 연주 {len(guide.performance_clock['bridges'])}개에서 "
                                   "서로 일치한 박 위치를 이 녹음의 타건에 적용했습니다.")
    if guide.chord_clock:
        audit["chord_clock"] = guide.chord_clock
    if guide.local_passages:
        from dataclasses import asdict

        audit["locally_inferred_passages"] = [asdict(p) for p in guide.local_passages]
        locations = ", ".join(f"{p.first_measure}–{p.last_measure}" for p in guide.local_passages)
        details["warnings"].append(f"판본과 부분적으로 다른 {locations}마디에서 일부 박과 음가를 연주로 추정했습니다.")
    if reading:
        audit["source_staves"] = reading.source_staves
        audit["ossia_measure_ranges"] = [(a + 1, b + 1) for a, b in reading.ossia_bars]
    return details, audit
