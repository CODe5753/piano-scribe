"""Borrow written positions from a locally supplied score of the same performance."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from hashlib import file_digest
from itertools import groupby
from pathlib import Path
from statistics import median
from xml.etree import ElementTree
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

import numpy as np
from rapidfuzz.distance import Levenshtein

from .notation import _audit
from .score_grid import _TICKS, _assign_staves, _grand_staff, _Measure, _sustain_spans


@dataclass
class Guide:
    pitches: np.ndarray
    onsets: np.ndarray
    ends: np.ndarray
    staves: np.ndarray
    bars: list[_Measure]
    credits: dict[str, str] = field(default_factory=dict)


def read_guide(score):
    from music21 import chord, key, meter, note, stream

    if len(score.parts) != 2:
        raise ValueError("양손 보표 두 개로 구성된 피아노 악보가 필요합니다.")
    rows = []
    for staff, part in enumerate(score.parts):
        tied = {}
        for obj in part.flatten().notes:
            if (not isinstance(obj, (note.Note, chord.Chord)) or obj.duration.isGrace
                    or obj.quarterLength <= 0):
                continue
            start = float(obj.offset)
            end = start + float(obj.quarterLength)
            for member in obj.notes if isinstance(obj, chord.Chord) else (obj,):
                pitch = member.pitch.midi
                kind = member.tie.type if member.tie else None
                if kind in {"continue", "stop"} and pitch in tied:
                    rows[tied[pitch]][1] = end
                    if kind == "stop":
                        del tied[pitch]
                    continue
                if kind == "start":
                    tied[pitch] = len(rows)
                rows.append([start, end, pitch, staff])
    if not rows:
        raise ValueError("참조 악보에 박 위치가 있는 음표가 없습니다.")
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
        start = round(float(measure.offset) * _TICKS)
        if index + 1 < len(measures):
            end = round(float(measures[index + 1].offset) * _TICKS)
        else:
            end = round(max(float(measure.offset + measure.duration.quarterLength), max(r[1] for r in rows)) * _TICKS)
        if end > start:
            bars.append(_Measure(start, end - start, ratio, fifths))
    if not bars or bars[0].start != 0:
        raise ValueError("참조 악보의 마디 경계를 읽을 수 없습니다.")
    ordered = np.asarray(sorted(rows, key=lambda row: (row[0], row[2])))
    credits = {}
    for name in ("title", "composer", "copyright"):
        value = getattr(score.metadata, name, None)
        if value:
            credits[name] = str(value)
    return Guide(ordered[:, 2].astype(int), ordered[:, 0], ordered[:, 1], ordered[:, 3].astype(int), bars, credits)


def _unfold(guide, measure_map):
    # music21's stream expansion can close trailing staff-specific silence and
    # move one staff ahead of the other. Unfold both against original barlines.
    cursor = 0
    bars, pitches, starts, ends, staves = [], [], [], [], []
    for _, sequence in groupby(enumerate(measure_map), key=lambda pair: pair[1] - pair[0]):
        indices = [bar_index for _, bar_index in sequence]
        first, last = guide.bars[indices[0]], guide.bars[indices[-1]]
        stop = (last.start + last.length) / _TICKS
        origin = first.start / _TICKS
        take = slice(*guide.onsets.searchsorted([origin, stop]))
        shift = cursor / _TICKS - origin
        pitches.extend(guide.pitches[take])
        starts.extend(guide.onsets[take] + shift)
        ends.extend(np.minimum(guide.ends[take], stop) + shift)
        staves.extend(guide.staves[take])
        for i in indices:
            bars.append(replace(guide.bars[i], start=cursor))
            cursor += guide.bars[i].length
    return Guide(np.asarray(pitches), np.asarray(starts), np.asarray(ends), np.asarray(staves), bars, guide.credits)


def _chord_order(seconds, pitches):
    """Flatten performed chords in pitch order despite a few milliseconds of finger spread."""
    order = np.argsort(seconds, kind="stable")
    result = []
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and seconds[order[j]] - seconds[order[i]] <= 0.03:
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
    """One-to-one same-key matches nearest to the local performance tempo map."""
    candidates = []
    for key in np.unique(pitches):
        targets = np.flatnonzero(guide.pitches == key)
        beats = guide.onsets[targets]
        for i in np.flatnonzero(pitches == key):
            low, high = beats.searchsorted([estimated[i] - 0.49, estimated[i] + 0.49])
            candidates.extend((abs(estimated[i] - guide.onsets[g]), int(i), int(g)) for g in targets[low:high])
    matched, used = {}, set()
    for _, i, g in sorted(candidates):
        if i not in matched and g not in used:
            matched[i] = g
            used.add(g)
    # Nearby repeats can compete for the same closest head. Ordering the
    # selected pairs on one key keeps each reattack after its predecessor.
    by_key = defaultdict(list)
    for i in matched:
        by_key[pitches[i]].append(i)
    for hits in by_key.values():
        hits.sort(key=lambda i: (estimated[i], i))
        targets = sorted(matched[i] for i in hits)
        matched.update(zip(hits, targets))
    return matched


def _covered(ids, size):
    mask = np.zeros(size, dtype=bool)
    mask[list(ids)] = True
    # A shared opening cannot qualify an unrelated ending or a cut arrangement.
    return all(np.mean(block) >= 0.78 for block in np.array_split(mask, max(1, size // 48)))


def align(data, guide):
    pitches, seconds = data["ref_pitch"], data["ref_onset"]
    size = len(guide.pitches)
    shared = sum((Counter(guide.pitches) & Counter(pitches)).values())
    if min(size, len(pitches)) < 12 or shared < 0.90 * max(size, len(pitches)):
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
        if len(matched) < 0.90 * max(size, len(pitches)):
            return None
        anchors = _anchors(matched.items(), seconds, guide.onsets)
        if len(anchors[0]) < 4:
            return None
    if not _covered(matched.keys(), len(pitches)) or not _covered(matched.values(), size):
        return None
    return matched, anchors


def _write(data, guide, aligned, xml, title):
    matched, anchors = aligned
    pitches = data["ref_pitch"]
    limit = guide.bars[-1].start + guide.bars[-1].length
    # Preserve extra performed attacks. A local sixteenth grid supplies a written
    # position for extras while matched events inherit their source subdivisions.
    starts = np.rint(_warp(data["ref_onset"], anchors) * 4).astype(int) * (_TICKS // 4)
    ends = np.rint(_warp(data["ref_offset"], anchors) * 4).astype(int) * (_TICKS // 4)
    starts = np.clip(starts, 0, limit - 1)
    staves = _assign_staves(starts, pitches)
    for i, g in matched.items():
        starts[i] = round(guide.onsets[g] * _TICKS)
        ends[i] = round(guide.ends[g] * _TICKS)
        staves[i] = guide.staves[g]
    # Two scored voices can share one piano key at the same instant. Add a
    # second head only where this particular edition actually distinguishes it.
    occupied = set(matched.values())
    simultaneous = defaultdict(set)
    for g in occupied:
        simultaneous[guide.onsets[g], guide.pitches[g]].add((guide.staves[g], guide.ends[g]))
    unisons = []
    for g, (q, pitch) in enumerate(zip(guide.onsets, guide.pitches)):
        voices = simultaneous.get((q, pitch))
        identity = (guide.staves[g], guide.ends[g])
        if g not in occupied and voices and identity not in voices:
            unisons.append(g)
            voices.add(identity)
    if unisons:
        starts = np.append(starts, np.rint(guide.onsets[unisons] * _TICKS).astype(int))
        ends = np.append(ends, np.rint(guide.ends[unisons] * _TICKS).astype(int))
        staves = np.append(staves, guide.staves[unisons])
        pitches = np.append(pitches, guide.pitches[unisons])
    ends = np.clip(np.maximum(starts + 1, ends), 1, limit)
    pedal = _sustain_spans(data, _warp(data["pedal_time"], anchors), limit - 1)
    times, quarters = anchors
    bpm = round(float(60 * (quarters[-1] - quarters[0]) / (times[-1] - times[0])), 1)
    _grand_staff(xml, title, bpm, guide.bars, starts, ends, pitches, staves, pedal)
    if "composer" in guide.credits or "copyright" in guide.credits:
        tree = ElementTree.parse(xml)
        identification = tree.find("identification")
        if "composer" in guide.credits:
            composer = ElementTree.Element("creator", {"type": "composer"})
            composer.text = guide.credits["composer"]
            identification.insert(0, composer)
        if "copyright" in guide.credits:
            rights = ElementTree.Element("rights")
            rights.text = guide.credits["copyright"]
            identification.insert(len(identification.findall("creator")), rights)
        tree.write(xml, encoding="utf-8", xml_declaration=True)
    observed, details = _audit(xml)
    if observed != Counter(pitches):
        raise ValueError("참조 악보 정렬 중 연주 타건 수가 달라졌습니다.")
    return dict(details, engine="performance + reference MusicXML", input_notes=len(data["ref_pitch"]),
                shared_key_heads=len(unisons),
                meter=guide.bars[0].signature, bpm=bpm, sustain_spans=len(pedal),
                midi_input_cleanup=data["midi_input_cleanup"], warnings=[])


def reference_score(midi, path: Path, xml, title):
    """Try a file or a local collection. Return None when no complete performance matches."""
    from duet.midi import read_performance_midi
    from music21 import bar, converter, repeat
    from music21.exceptions21 import Music21Exception

    data = read_performance_midi(midi)
    extensions = {".musicxml", ".mxl", ".xml"}
    if path.is_dir():
        files = sorted(p for p in path.rglob("*") if p.suffix.lower() in extensions and p.is_file())
    elif path.is_file():
        if path.suffix.lower() not in extensions:
            raise ValueError(f"참조 악보는 MusicXML 또는 MXL 파일이어야 합니다. {path.name}")
        files = [path]
    else:
        raise ValueError(f"참조 악보 또는 폴더를 찾을 수 없습니다. {path}")
    choices = []
    examined, unreadable = 0, 0
    for file in files:
        try:
            with file.open("rb") as handle:
                digest = file_digest(handle, "sha256").hexdigest()
            score = converter.parse(str(file), forceSource=True)
            guide = read_guide(score)
        except (OSError, ValueError, BadZipFile, ParseError, Music21Exception) as exc:
            if path.is_file():
                raise ValueError(f"참조 악보를 읽을 수 없습니다. {file.name}: {exc}") from exc
            unreadable += 1
            continue
        examined += 1
        aligned = align(data, guide)
        expanded = False
        if aligned is None and score.recurse().getElementsByClass(bar.Repeat).first() is not None:
            try:
                guide = _unfold(guide, repeat.Expander(score.parts[0]).measureMap())
                aligned = align(data, guide)
                expanded = True
            except (repeat.ExpanderException, ValueError):
                pass
        if aligned:
            rank = 2 * len(aligned[0]) / (len(data["ref_pitch"]) + len(guide.pitches))
            choices.append((rank, file, guide, aligned, expanded, digest))
    audit = {"examined": examined, "unreadable": unreadable, "accepted": False}
    if not choices:
        return None, audit
    choices.sort(key=lambda item: item[0], reverse=True)
    rank, source, guide, aligned, expanded, digest = choices[0]
    for other_rank, other_file, other, alignment, _, _digest in choices[1:]:
        if rank - other_rank > 0.003:
            break
        indices = sorted(aligned[0].keys() & alignment[0].keys())
        q = np.array([guide.onsets[aligned[0][i]] for i in indices])
        r = np.array([other.onsets[alignment[0][i]] for i in indices])
        if guide.bars[0].signature != other.bars[0].signature or np.mean(abs((q - q[0]) - (r - r[0])) > 1 / 16) > 0.02:
            audit["ambiguous_files"] = [source.name, other_file.name]
            return None, audit
    details = _write(data, guide, aligned, xml, title)
    count = len(aligned[0])
    audit.update(accepted=True, file=str(source.resolve()), matched_attacks=count,
                 performance_only=len(data["ref_pitch"]) - count, reference_only=len(guide.pitches) - count,
                 omitted_reference_heads=len(guide.pitches) - count - details["shared_key_heads"],
                 repeats_expanded=expanded, credits=guide.credits, sha256=digest)
    return details, audit
