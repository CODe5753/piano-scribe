"""MusicXML for a locked pulse/meter, and for performances rejected by DuET."""

from __future__ import annotations

import math
from bisect import bisect_right
from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import dataclass, replace
from fractions import Fraction
from itertools import groupby
from pathlib import Path

import numpy as np

# Supports binary notes through 64ths and triplet notes through triplet 32nds.
_TICKS = 48
_SUBDIVISIONS = (1, 2, 3, 4, 6, 8, 12, 16)


def _subdivision(attacks: np.ndarray, offsets: np.ndarray) -> int:
    def cost(div: int) -> float:
        attack_error = np.mean(abs(attacks - np.rint(attacks * div) / div)) if len(attacks) else 0
        release_error = np.mean(abs(offsets - np.rint(offsets * div) / div)) if len(offsets) else 0
        # Favour the coarsest subdivision supported by the attack pattern.
        return attack_error + 0.22 * release_error + 0.007 * math.log2(div) + 0.004 * (div % 3 == 0)

    return min(_SUBDIVISIONS, key=cost)


def _grid_positions(onsets: np.ndarray, ends: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Pick one rhythmic family per quarter; a tiny release jitter shouldn't create a tuplet."""
    phases = defaultdict(list)
    releases = defaultdict(list)
    for start, end in zip(onsets, ends):
        phases[int(start)].append(start % 1)
        releases[int(end)].append(end % 1)
    divisions = {}
    for beat in phases.keys() | releases.keys():
        attacks = np.unique(phases[beat])
        offsets = np.asarray(releases[beat])

        divisions[beat] = _subdivision(attacks, offsets)

    def snap(t: float) -> int:
        beat = int(t)
        div = divisions[beat]
        return beat * _TICKS + round((t - beat) * div) * (_TICKS // div)

    starts = np.asarray([snap(t) for t in onsets], dtype=int)
    stops = np.asarray([snap(t) for t in ends], dtype=int)
    # A staccato attack and release on the same grid point still need one written head.
    minimum = np.asarray([_TICKS // max(4, divisions[int(t)]) for t in onsets])
    stops = np.where(stops <= starts, starts + minimum, stops)
    return starts, stops


def _hand_split(keys: np.ndarray, centers: np.ndarray) -> int:
    def cost(split: int) -> float:
        value = 4.0 if 0 < split < len(keys) else 0.0
        for chord, center in zip((keys[:split], keys[split:]), centers):
            if len(chord):
                value += sum(abs(chord - center)) * 0.45
                value += 4 * max(0, int(chord[-1] - chord[0]) - 12)
                value += 8 * max(0, len(chord) - 5)
        return value

    return min(range(len(keys) + 1), key=cost)


def _assign_staves(starts: np.ndarray, pitches: np.ndarray) -> np.ndarray:
    """Walk simultaneous attacks, scoring each split by hand span, register and recent position."""
    staff = np.zeros(len(starts), dtype=int)
    centers = np.array([49.0, 71.0])  # lower hand, upper hand
    for _, ids in groupby(np.argsort(starts, kind="stable"), key=starts.__getitem__):
        group = sorted(ids, key=pitches.__getitem__)
        keys = pitches[group]

        split = _hand_split(keys, centers)
        for hand, ids_for_hand in enumerate((group[:split], group[split:])):
            if ids_for_hand:
                staff[ids_for_hand] = 1 - hand
                centers[hand] = 0.7 * centers[hand] + 0.3 * np.mean(pitches[ids_for_hand])
    return staff


def _estimate_bpm(data: dict, prediction: dict | None) -> float:
    onsets = data["ref_onset"]
    if prediction is not None:
        quarters = prediction["notes"][:, 1]
        if np.ptp(quarters) >= 1 and np.ptp(onsets) > 0:
            return round(float(60 * np.ptp(quarters) / np.ptp(onsets)), 1)
    from pretty_midi import Instrument, Note, PrettyMIDI

    midi = PrettyMIDI()
    piano = Instrument(0)
    piano.notes = [Note(64, int(p), s, e) for p, s, e in zip(data["ref_pitch"], onsets, data["ref_offset"])]
    midi.instruments.append(piano)
    tempi, _ = midi.estimate_tempi()
    return round(float(tempi[0]), 1) if len(tempi) else 120.0


def _signature(pitches, lengths) -> int:
    from music21 import note, stream

    histogram = np.bincount(pitches % 12, weights=lengths, minlength=12)
    profile = stream.Stream()
    for pc, weight in enumerate(histogram):
        if weight:
            profile.append(note.Note(60 + pc, quarterLength=max(1, round(64 * weight / histogram.max()))))
    return profile.analyze("key").sharps


def _staff_voices(starts, ends, pitches, staves, staff):
    groups = defaultdict(list)
    for start, end, pitch, s in zip(starts, ends, pitches, staves):
        if s == staff:
            groups[int(start), int(end)].append(int(pitch))
    voice_ends = []
    events = []
    for (start, end), notes in sorted(groups.items()):
        # Preserve even unisons assigned the same onset by prediction in independent voices.
        duplicates = Counter(notes)
        for layer in range(max(duplicates.values())):
            chord_pitches = [p for p, count in duplicates.items() if layer < count]
            voice = next((i for i, until in enumerate(voice_ends) if until <= start), len(voice_ends))
            if voice == len(voice_ends):
                voice_ends.append(end)
            else:
                voice_ends[voice] = end
            events.append((start, end, chord_pitches, voice))
    return events


@dataclass(frozen=True)
class _Measure:
    start: int
    length: int
    signature: str
    fifths: int
    ticks_per_quarter: int = _TICKS

    @property
    def nominal_length(self):
        beats, denominator = map(int, self.signature.split("/"))
        return self.ticks_per_quarter * 4 * beats // denominator


def _measures(end, meter, fifths, prediction, keep_model_meter):
    bars = []
    tick = 0
    starts = np.array([], dtype=int)
    if prediction is not None:
        starts = np.rint(prediction["bar_starts"] * _TICKS).astype(int)
    while tick < end:
        source_index = max(0, bisect_right(starts, tick) - 1)
        signature = meter
        if prediction is not None:
            model_key = int(prediction["keys"][source_index])
            if -7 <= model_key <= 7:
                fifths = model_key
            if keep_model_meter:
                signature = str(prediction["meters"][source_index])
        bar = _Measure(tick, 0, signature, fifths)
        length = bar.nominal_length
        if keep_model_meter and tick == starts[source_index]:
            if source_index + 1 < len(starts):
                length = int(starts[source_index + 1] - tick)
            else:
                length = round(float(prediction["bar_lengths"][source_index]) * _TICKS)
        if length <= 0:
            raise ValueError("Model measure length must be positive.")
        bars.append(_Measure(tick, length, signature, fifths))
        tick += length
    return bars


def _sustain_spans(data, quarters, last_tick):
    spans = []
    down = None
    for position, value in zip(quarters, data["pedal_value"]):
        tick = min(last_tick, max(0, round(position * _TICKS)))
        if value and down is None:
            down = tick
        elif not value and down is not None:
            if down < tick:
                spans.append((down, tick))
            down = None
    if down is not None and down < last_tick:
        spans.append((down, last_tick))
    return spans


def _express_rare_durations(score):
    from music21 import duration

    for item in score.recurse().notesAndRests:
        value = item.duration
        if value.isGrace:
            continue
        types = [c.type for c in value.components]
        types += [c.type for t in value.tuplets for c in (t.durationActual, t.durationNormal) if c]
        if not any(t in {"inexpressible", "2048th", "duplex-maxima"} for t in types):
            continue
        # Use an exact tuplet ratio on a head that MusicXML can represent.
        length = Fraction(value.quarterLength)
        base = Fraction(2) ** max(-8, min(3, round(math.log2(length))))
        styled = duration.Duration(base)
        ratio = base / length
        styled.appendTuplet(duration.Tuplet(ratio.numerator, ratio.denominator, styled.type, styled.type))
        item.duration = styled


def _write_measured_score(score, path, preserve_rests, preserve_reattacks=False):
    from music21.musicxml.m21ToXml import GeneralObjectExporter
    from music21.musicxml.xmlObjects import MusicXMLExportException

    if preserve_reattacks:
        from music21 import stream

        # Music21 can consolidate a complete run of equal-pitch tuplets
        # across a tie stop followed by a new attack. Prepare the displayed
        # notation separately, without altering the grouping of tied heads.
        _express_rare_durations(score)
        score.splitAtDurations(recurse=True)
        _express_rare_durations(score)
        for part in score.parts:
            part.makeAccidentals(inPlace=True)
            part.makeBeams(inPlace=True)
            for measure in part.getElementsByClass(stream.Measure):
                for line in measure.voices:
                    stream.makeNotation.makeTupletBrackets(line, inPlace=True)
        exporter = GeneralObjectExporter()
        exporter.makeNotation = False
        path.write_bytes(exporter.parseWellformedObject(score))
        return
    try:
        if preserve_rests:
            # A second rest-filling pass can insert zero-length rests in pickups.
            _express_rare_durations(score)
            score.makeNotation(inPlace=True)
            path.write_bytes(GeneralObjectExporter().parseWellformedObject(score))
        else:
            score.write("musicxml", fp=path)
        return
    except MusicXMLExportException as exc:
        if "Cannot convert" not in str(exc) or "duration" not in str(exc):
            raise
    # Splitting a compound cadenza duration can create a new 1/120-quarter
    # component. Repair it *after* splitting and keep its onset, length and ties.
    _express_rare_durations(score)
    if not preserve_rests:
        score.makeNotation(inPlace=True)
    score.splitAtDurations(recurse=True)
    _express_rare_durations(score)
    exporter = GeneralObjectExporter()
    exporter.makeNotation = False
    path.write_bytes(exporter.parseWellformedObject(score))


def _grand_staff(path, title, bpm, bars, starts, ends, pitches, staves, pedal_spans, *, preserve_rests=False,
                 written_rhythm=None, preserve_reattacks=False) -> None:
    from duet.readable.spelling import Speller
    from music21 import (
        chord,
        clef,
        expressions,
        key,
        layout,
        metadata,
        meter,
        note,
        spanner,
        stream,
        tempo,
        tie,
    )

    ticks_per_quarter = bars[0].ticks_per_quarter
    boundaries = [bar.start for bar in bars]
    score = stream.Score()
    score.metadata = metadata.Metadata(title=title)
    score.metadata.addContributor(metadata.Contributor(role="arranger", name="Piano Scribe"))
    spellers = {k: Speller(k) for k in {bar.fifths for bar in bars}}
    parts = []

    def pitch_name(value, fifths):
        step, alter, octave = spellers[fifths].spell(value)
        accidental = "#" * alter if alter > 0 else "-" * -alter
        return f"{step}{accidental}{octave}"

    def rest(ticks, hidden=False):
        symbol = note.Rest(quarterLength=Fraction(ticks, ticks_per_quarter))
        symbol.style.hideObjectOnPrint = hidden
        return symbol

    pickup = bars[0].length < bars[0].nominal_length
    for staff in range(2):
        part = stream.PartStaff()
        part.partName = "Piano"
        voices = [defaultdict(list) for _ in bars]
        for start, end, chord_pitches, voice in _staff_voices(starts, ends, pitches, staves, staff):
            cursor = start
            index = bisect_right(boundaries, start) - 1
            segments = written_rhythm.get((start, end, staff), {}) if written_rhythm else {}
            names = [pitch_name(value, bars[index].fifths) for value in chord_pitches]
            if start == end:
                grace = (note.Note(names[0]) if len(names) == 1 else chord.Chord(names)).getGrace()
                local = start - bars[index].start
                voices[index][voice].append((local, local, grace))
            while cursor < end:
                bar = bars[index]
                boundary = min(end, bar.start + bar.length)
                segment = segments.get(cursor)
                if segment is not None and cursor < segment[0]:
                    boundary = min(boundary, segment[0])
                length = Fraction(boundary - cursor, ticks_per_quarter)
                if len(names) == 1:
                    symbol = note.Note(names[0], quarterLength=length)
                else:
                    symbol = chord.Chord(names, quarterLength=length)
                if segment is not None and length == segment[1].quarterLength:
                    symbol.duration = deepcopy(segment[1])
                if start < cursor or end > boundary:
                    if start < cursor and end > boundary:
                        kind = "continue"
                    else:
                        kind = "stop" if start < cursor else "start"
                    symbol.tie = tie.Tie(kind)
                voices[index][voice].append((cursor - bar.start, boundary - bar.start, symbol))
                cursor = boundary
                if cursor == bar.start + bar.length:
                    index += 1
        measures = []
        for index, (bar, by_voice) in enumerate(zip(bars, voices)):
            measure = stream.Measure(number=index + (0 if pickup else 1))
            if bar.length != bar.nominal_length:
                measure.showNumber = stream.enums.ShowNumber.NEVER
            if bar.length < bar.nominal_length:
                padding = Fraction(bar.nominal_length - bar.length, ticks_per_quarter)
                if index == 0:
                    measure.paddingLeft = padding
                else:
                    measure.paddingRight = padding
            if index == 0:
                measure.insert(0, clef.TrebleClef() if staff == 0 else clef.BassClef())
                if staff == 0:
                    measure.insert(0, tempo.MetronomeMark(number=bpm, referent="quarter"))
            if index == 0 or bar.signature != bars[index - 1].signature:
                measure.insert(0, meter.TimeSignature(bar.signature))
            if index == 0 or bar.fifths != bars[index - 1].fifths:
                measure.insert(0, key.KeySignature(bar.fifths))
            if not by_voice:
                measure.append(rest(bar.length))
            for voice_id, events in sorted(by_voice.items()):
                line = stream.Voice(id=voice_id + 1)
                hidden = voice_id != min(by_voice)
                cursor = 0
                for start, end, symbol in events:
                    if cursor < start:
                        line.append(rest(start - cursor, hidden))
                    line.append(symbol)
                    cursor = end
                if cursor < bar.length:
                    line.append(rest(bar.length - cursor, hidden))
                measure.insert(0, line)
            part.insert(Fraction(bar.start, ticks_per_quarter), measure)
            measures.append(measure)
        if staff == 1:
            for start, end in pedal_spans:
                anchors = []
                for tick in (start, end):
                    index = bisect_right(boundaries, tick) - 1
                    anchor = spanner.SpannerAnchor()
                    measures[index].insert(Fraction(tick - bars[index].start, ticks_per_quarter), anchor)
                    anchors.append(anchor)
                mark = expressions.PedalMark(*anchors)
                mark.pedalType = expressions.PedalType.Sustain
                mark.pedalForm = expressions.PedalForm.Line
                mark.placement = "below"
                part.insert(0, mark)
        score.insert(0, part)
        parts.append(part)
    score.insert(0, layout.StaffGroup(parts, name="Piano", symbol="brace", barTogether=True))
    _write_measured_score(score, Path(path), preserve_rests, preserve_reattacks)


def write_grid_score(
    data: dict, prediction: dict | None, xml: Path, *, title: str, bpm: float | None, meter: str | None,
    summary: dict, frames_path: Path, readable_path: Path | None = None, beat_scale: float | None = None,
    infer_opening: bool = True,
) -> dict:
    if beat_scale not in (None, 1):
        from tempfile import TemporaryDirectory

        from .notation import validate_hints
        from .score_scale import rescale_score

        validate_hints(bpm, meter, beat_scale)
        with TemporaryDirectory(dir=xml.parent) as temporary:
            original = Path(temporary) / "original.musicxml"
            source = write_grid_score(data, prediction, original, title=title, bpm=None, meter=None,
                                      summary=summary, frames_path=frames_path, readable_path=readable_path,
                                      infer_opening=False)
            scaled = Path(temporary) / "scaled.musicxml"
            result = rescale_score(original, scaled, title=title, beat_scale=beat_scale,
                                   target_meter=meter, diagnostics=source)
            scaled.replace(xml)
            return result
    pitches = data["ref_pitch"]
    if prediction is not None and not np.array_equal(prediction["notes"][:, 0], pitches):
        raise ValueError("DuET's predictions did not align with the performed MIDI.")
    warnings = []
    locked = bpm is not None
    keep_model_meter = meter is None and prediction is not None
    bpm = bpm or summary.get("tempo") or _estimate_bpm(data, prediction)
    meter_source = "user" if meter is not None else "DuET" if prediction is not None else "default"
    if meter is None:
        meter = summary.get("meter")
        if meter is None and prediction is not None:
            meter = str(Counter(prediction["meters"]).most_common(1)[0][0])
        meter = meter or "4/4"
    rhythm_notes = 0
    repeat_notes = 0
    pulse = None
    compound = None
    if locked or prediction is None:
        origin = float(data["ref_onset"].min())
        onsets = (data["ref_onset"] - origin) * bpm / 60
        ends = (data["ref_offset"] - origin) * bpm / 60
        pedal_quarters = (data["pedal_time"] - origin) * bpm / 60
        timing = "fixed-quarter-pulse" if locked else "estimated-fixed-quarter-pulse"
    else:
        onsets = np.maximum(0, prediction["notes"][:, 1])
        ends = onsets + np.maximum(0, prediction["notes"][:, 2])
        origin = None
        timing = "DuET-quarter-positions"
        pedal_quarters = np.interp(
            data["pedal_time"],
            np.r_[data["ref_onset"], data["ref_offset"].max()],
            np.maximum.accumulate(np.r_[onsets, ends.max()]),
        )
        # Use the original model meter to find the local pulse even if the user
        # intends to regroup those quarters into a different time signature.
        model_meters = set(prediction["meters"])
        if len(model_meters) == 1 and frames_path.is_file():
            from pandas import read_csv

            from .score_patterns import align_repeated_figures
            from .score_rhythm import performance_quarters, place_runs

            try:
                original, grid = performance_quarters(
                    data, prediction, read_csv(frames_path), str(next(iter(model_meters)))
                )
            except (ValueError, IndexError, ArithmeticError, NotImplementedError) as exc:
                warnings.append(f"Local beat tracking used DuET's note positions ({exc}).")
            else:
                positions = np.arange(len(grid))
                actual = np.interp(data["ref_onset"], grid, positions)
                releases = np.interp(data["ref_offset"], grid, positions)
                pedal_quarters = np.interp(data["pedal_time"], grid, positions)
                onsets = np.maximum(0, original)
                ends = onsets + np.maximum(0, prediction["notes"][:, 2])
                rhythm_notes = place_runs(onsets, ends, actual, releases, prediction["notes"][:, 3])
                beats, unit = str(next(iter(model_meters))).split("/")
                repeat_notes = align_repeated_figures(
                    onsets, ends, actual, pitches, prediction["notes"][:, 3], 4 * int(beats) / int(unit)
                )
                timing = "DuET-local-beats"
                if keep_model_meter and infer_opening:
                    from .score_blind_compound import recover_compound_pulse

                    compound = recover_compound_pulse(data, prediction, onsets, ends, pedal_quarters, grid)
                    if compound:
                        onsets, ends, pedal_quarters = compound.onsets, compound.ends, compound.pedal_quarters
                        prediction, meter = compound.prediction, compound.meter
                        bpm *= compound.tempo_factor
                        meter_source = "performance"
        if keep_model_meter and infer_opening and not compound:
            from .score_blind_pulse import detect_opening_pulse

            pulse = detect_opening_pulse(data, prediction)
            if pulse:
                onsets, ends = pulse.quarters(onsets), pulse.quarters(ends)
                pedal_quarters = pulse.quarters(pedal_quarters)
                prediction = pulse.bars(prediction)
    if prediction is not None:
        staves = prediction["notes"][:, 3].astype(int)
    else:
        staves = _assign_staves(np.rint(onsets * 16).astype(int), pitches)
    if prediction is not None and not locked:
        # These are already notated positions. Applying a second rhythm fit
        # can destroy triplets wherever both hands sound together.
        starts = np.rint(onsets * _TICKS).astype(int)
        stops = np.maximum(starts + _TICKS // 16, np.rint(ends * _TICKS).astype(int))
    else:
        starts, stops = np.zeros(len(onsets), dtype=int), np.zeros(len(onsets), dtype=int)
        for staff in (0, 1):
            staff_notes = staves == staff
            starts[staff_notes], stops[staff_notes] = _grid_positions(onsets[staff_notes], ends[staff_notes])
    if prediction is None:
        fifths = _signature(pitches, stops - starts)
    else:
        fifths = next((int(k) for k in prediction["keys"] if -7 <= k <= 7), 0)
    last_tick = int(stops.max())
    bars = _measures(last_tick, meter, fifths, prediction, keep_model_meter)
    markings = None
    annotations = {}
    if pulse:
        annotations["opening_pulse"] = {"from_quarter": pulse.origin, "until_quarter": pulse.boundary,
                                        "factor": pulse.factor, "supporting_reprises": pulse.repetitions}
    if compound:
        annotations["compound_pulse"] = compound.evidence
    if keep_model_meter and not (locked or pulse or compound) and readable_path is not None:
        from .score_markings import aligned_markings, copy_directions

        # The upstream engraver may move otherwise identical barlines by
        # half a bar relative to the performance. The recovered raw map
        # hasn't applied that change, even when every bar length still agrees.
        shifted = summary.get("half_bar_shift", {}).get("applied", False)
        if not shifted:
            markings = aligned_markings(readable_path, bars, _TICKS)
        if markings is not None:
            bars = [replace(bar, fifths=m.fifths) if m.fifths is not None else bar for bar, m in zip(bars, markings)]
            marks = [d for m in markings for _, d in m.directions]
            tempos = [float(d.find("sound").get("tempo")) for d in marks if d.find("sound[@tempo]") is not None]
            annotations = {
                "bar_markings_source": "DuET readable score",
                "visible_tempo_marks": sum(d.find("direction-type/metronome") is not None for d in marks),
            }
            if tempos:
                annotations["opening_bpm"] = tempos[0]
        else:
            warnings.append("The readable DuET score had different measure boundaries; kept the recovered bar map.")
    pedals = _sustain_spans(data, pedal_quarters, last_tick)
    _grand_staff(xml, title, bpm, bars, starts, stops, pitches, staves, pedals)
    if markings is not None:
        copy_directions(xml, markings)
    meters = Counter(bar.signature for bar in bars)
    if meter_source == "default":
        warnings.append("The MIDI supplied no inferred meter. Used 4/4; check the barlines or pass --meter.")
    if meter_source == "user" and prediction is not None and len(set(prediction["meters"])) > 1:
        warnings.append(f"Your meter override writes {meter} throughout, including detected meter changes.")
    return {
        "engine": "DuET + music21" if prediction is not None else "music21 fixed grid",
        "bpm": float(bpm), "meter": meters.most_common(1)[0][0], "meters": dict(meters),
        "meter_source": meter_source, "timing": timing, "grid_origin_seconds": origin,
        "key_signatures": dict(Counter(bar.fifths for bar in bars)), "sustain_spans": len(pedals),
        "repositioned_run_notes": rhythm_notes, "repositioned_repeat_notes": repeat_notes,
        "warnings": warnings, **annotations,
    }
