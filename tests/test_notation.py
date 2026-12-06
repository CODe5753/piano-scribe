"""The XML is the deliverable. Check its actual note heads, rhythms and staff structure."""

from collections import Counter
from xml.etree import ElementTree as ET

import mido
import pytest
import verovio

from piano_scribe import notation


def test_short_cadenza_chord_keeps_exact_measured_duration(tmp_path):
    from fractions import Fraction

    from music21 import chord, meter, note, stream

    from piano_scribe.score_grid import _write_measured_score

    score = stream.Score()
    part = stream.Part()
    measure = stream.Measure(number=1)
    measure.insert(0, meter.TimeSignature("4/4"))
    measure.append(chord.Chord(["C4", "E4"], quarterLength=Fraction(1, 120)))
    measure.append(note.Note("G4", quarterLength=Fraction(479, 120)))
    part.append(measure)
    score.insert(0, part)
    path = tmp_path / "cadenza.musicxml"
    _write_measured_score(score, path, preserve_rests=False)
    result = ET.parse(path)
    unit = int(result.findtext(".//divisions"))
    heads = result.findall("part/measure/note")
    assert [n.findtext("pitch/step") for n in heads[:3]] == ["C", "E", "G"]
    assert heads[1].find("chord") is not None
    assert all(Fraction(int(n.findtext("duration")), unit) == Fraction(1, 120) for n in heads[:2])


def write_midi(path, events):
    midi = mido.MidiFile(ticks_per_beat=480)
    track = mido.MidiTrack()
    midi.tracks.append(track)
    previous = 0
    messages = []
    for onset, duration, pitch in events:
        messages.extend([(onset, 1, pitch), (onset + duration, 0, pitch)])
    for tick, attack, pitch in sorted(messages):
        track.append(mido.Message(
            "note_on" if attack else "note_off", note=pitch,
            velocity=80 if attack else 0, time=tick - previous,
        ))
        previous = tick
    midi.save(path)


def test_fixed_grid_engraves_fast_polyphony_and_ties(tmp_path):
    # A tied bass across two measures, a held upper voice, a chord, eight
    # 32nds in one quarter and three triplet eighths in the following quarter.
    events = [(0, 2220, 43), (0, 210, 48), (0, 840, 83)]
    events += [(60 * n, 60, 72 + n % 5) for n in range(8)]
    events += [(480 + 160 * n, 160, 74 + n) for n in range(3)]
    midi = tmp_path / "polyphony.mid"
    xml = tmp_path / "polyphony.musicxml"
    write_midi(midi, events)

    d = notation.write_score(midi, xml, title="속주 & 화음", bpm=120, meter="4/4")
    root = ET.parse(xml)
    assert d["input_notes"] == d["score_notes"] == len(events)
    assert all(count > 0 for count in d["staff_notes"].values())
    assert root.findtext("work/work-title") == "속주 & 화음"
    assert root.findtext("part/measure/attributes/staves") == "2"
    assert len(root.findall("part/measure")) == 2
    assert root.find(".//note/tie[@type='start']") is not None
    assert root.find(".//note/tie[@type='stop']") is not None
    assert root.find(".//note/time-modification/actual-notes").text == "3"
    assert root.find(".//note/notations/tuplet[@type='start']") is not None
    assert sum(e.findtext("type") == "32nd" for e in root.findall(".//note[pitch]")) >= 8
    assert any(e.find("beam") is not None for e in root.findall(".//note[pitch]"))
    assert len({e.findtext("voice") for e in root.findall(".//note[pitch]") if e.findtext("staff") == "1"}) >= 2
    assert notation._audit(xml)[0] == Counter(p for _, _, p in events)
    toolkit = verovio.toolkit()
    assert toolkit.loadFile(str(xml))
    assert toolkit.getPageCount() >= 1
    assert 'class="note"' in toolkit.renderToSVG(1)


def test_inconsistent_model_bars_use_reported_note_preserving_grid(tmp_path, monkeypatch):
    class FailedModel:
        def transcribe(self, *_args, **_kwargs):
            raise ValueError("No predicted bar length contains all its notes")

    monkeypatch.setattr(notation, "_load_model", lambda: FailedModel())
    midi = tmp_path / "short.mid"
    xml = tmp_path / "short.musicxml"
    write_midi(midi, [(0, 240, 72), (0, 240, 48)])
    d = notation.write_score(midi, xml, title="Chord")
    assert d["engine"] == "music21 fixed grid"
    assert d["input_notes"] == d["score_notes"] == 2
    assert d["warnings"] and "bar length" in d["warnings"][0]


def test_invalid_hint_preserves_existing_score(tmp_path):
    xml = tmp_path / "score.musicxml"
    xml.write_text("existing score")
    with pytest.raises(ValueError):
        notation.write_score(tmp_path / "unused.mid", xml, title="Title", bpm=float("inf"))
    assert xml.read_text() == "existing score"


def test_polyrhythm_keeps_simultaneous_subdivisions_on_separate_staves(tmp_path):
    # Four sixteenths in the right hand against three triplet eighths in
    # the left hand, beat after beat. One global grid conflates the two rhythms.
    events = [(120 * i, 120, 76 + i % 4) for i in range(16)]
    events += [(160 * i, 160, 43 + i % 3) for i in range(12)]
    midi, xml = tmp_path / "four-three.mid", tmp_path / "four-three.musicxml"
    write_midi(midi, events)
    notation.write_score(midi, xml, title="Four against three", meter="4/4", bpm=120)
    notes = ET.parse(xml).findall(".//note[pitch]")
    upper = [n for n in notes if n.findtext("staff") == "1"]
    lower = [n for n in notes if n.findtext("staff") == "2"]
    assert len(upper) == 16 and all(n.findtext("type") == "16th" for n in upper)
    assert all(n.find("time-modification") is None for n in upper)
    assert len(lower) == 12 and all(n.findtext("time-modification/actual-notes") == "3" for n in lower)


def test_regular_run_repairs_competing_subdivision_and_keeps_supported_notation():
    import numpy as np

    from piano_scribe.score_rhythm import place_runs

    upper = np.arange(1, 16) / 4
    lower = np.arange(12) / 3
    actual = np.r_[upper, lower]
    staves = np.repeat([0, 1], [len(upper), len(lower)])
    order = np.argsort(actual, kind="stable")
    actual, staves = actual[order], staves[order]
    starts = actual.copy()
    wrong = (staves == 0) & (actual < 2.5)
    starts[wrong] = np.rint(starts[wrong] * 3) / 3
    durations = np.where(staves == 0, 0.25, 1 / 3)
    ends = starts + durations
    adjusted = place_runs(starts, ends, actual, actual + durations, staves)
    assert adjusted > 0
    np.testing.assert_allclose(starts, actual)
    np.testing.assert_allclose(ends, actual + durations)


def test_recovery_keeps_pickup_time_and_key_changes_and_positive_pedal_spans(tmp_path):
    from fractions import Fraction

    import numpy as np

    from piano_scribe.score_grid import write_grid_score

    pitches = np.array([43, 76, 71, 54])
    onsets = np.array([0.0, 1.0, 2.5, 4.75])
    lengths = np.array([1.5, 0.5, 1.5, 2.0])
    data = {
        "ref_pitch": pitches, "ref_onset": onsets / 2, "ref_offset": (onsets + lengths) / 2,
        "pedal_time": np.array([0.01, 0.011, 0.25, 2.0]), "pedal_value": np.array([1, 0, 1, 0]),
    }
    prediction = {
        "notes": np.column_stack((pitches, onsets, lengths, [1, 0, 0, 1])),
        "bar_starts": np.array([0, 1, 4]), "bar_lengths": np.array([1, 3, 3]),
        "meters": np.array(["4/4", "3/4", "6/8"]), "keys": np.array([3, 3, -1]),
    }
    xml = tmp_path / "changing.mxl.xml"
    d = write_grid_score(
        data, prediction, xml, title="Meter changes", bpm=None, meter=None, summary={"tempo": 120},
        frames_path=tmp_path / "unused.csv",
    )
    root = ET.parse(xml)
    bars = root.findall("part/measure")
    assert [m.findtext("attributes/time/beats") for m in bars] == ["4", "3", "6"]
    assert bars[0].get("number") == "0" and bars[0].get("implicit") == "yes"
    assert bars[2].findtext("attributes/key/fifths") == "-1"
    assert d["sustain_spans"] == 1
    time, pedals, divisions = Fraction(0), [], 1
    for m in bars:
        divisions = int(m.findtext("attributes/divisions", str(divisions)))
        cursor = peak = Fraction(0)
        for event in m:
            duration = Fraction(int(event.findtext("duration", "0")), divisions)
            if event.tag == "backup":
                cursor -= duration
            elif event.tag in ("forward", "note") and event.find("chord") is None:
                cursor += duration
                peak = max(peak, cursor)
            elif (pedal := event.find("direction-type/pedal")) is not None:
                pedals.append((pedal.get("type"), time + cursor))
        time += peak
    assert pedals == [("start", Fraction(1, 2)), ("stop", 4)]
    assert notation._audit(xml)[0] == Counter(pitches)


@pytest.mark.parametrize("aligned", [True, False])
def test_note_recovery_keeps_only_bar_aligned_readable_markings(tmp_path, monkeypatch, aligned):
    import numpy as np

    class Engraver:
        def transcribe(self, _midi, destination, **_kwargs):
            destination.mkdir()
            np.savez(
                destination / "score.npz", notes=[[61, 0, 1, 0], [61, 2, 1, 0]],
                bar_starts=[0, 2], bar_lengths=[2, 2], meters=["2/4", "2/4"], keys=[4, 4],
            )
            # The engraver inferred a later key/tempo change but dropped the
            # second attack. A changed pickup length makes both maps incompatible.
            source = f"""<score-partwise><part><measure number="1">
            <attributes><divisions>24</divisions><key><fifths>4</fifths></key>
            <time><beats>2</beats><beat-type>4</beat-type></time><staves>2</staves></attributes>
            <direction><direction-type><metronome><beat-unit>quarter</beat-unit><per-minute>120</per-minute>
            </metronome></direction-type><sound tempo="120"/></direction><note><pitch>
            <step>C</step><alter>1</alter><octave>4</octave></pitch><duration>{48 if aligned else 24}</duration>
            <staff>1</staff></note></measure><measure number="2"><attributes><key><fifths>-5</fifths></key>
            </attributes><direction><direction-type><metronome><beat-unit>quarter</beat-unit><per-minute>90</per-minute>
            </metronome></direction-type><offset>24</offset><sound tempo="90"/></direction>
            <direction><direction-type><dynamics><p/></dynamics></direction-type></direction>
            <note><rest/><duration>48</duration></note></measure></part></score-partwise>"""
            (destination / "score.musicxml").write_text(source)
            return {"engraving": {"summary": {"tempo": 108, "meter": "2/4", "warnings": []}}}

    monkeypatch.setattr(notation, "_load_model", Engraver)
    midi = tmp_path / "piece.mid"
    xml = tmp_path / "piece.musicxml"
    write_midi(midi, [(0, 480, 61), (960, 480, 61)])
    report = notation.write_score(midi, xml, title="Change of key")
    assert report["score_notes"] == 2
    root = ET.parse(xml)
    second = root.findall("part/measure")[1]
    if aligned:
        assert second.findtext("attributes/key/fifths") == "-5"
        assert second.findtext("note/pitch/step") == "D"
        assert second.findtext("note/pitch/alter") == "-1"
        assert report["opening_bpm"] == 120 and report["visible_tempo_marks"] == 2
        direction = next(d for d in second.findall("direction") if d.find("sound[@tempo='90']") is not None)
        assert direction.findtext("offset") == root.findtext("part/measure/attributes/divisions")
        assert second.find(".//dynamics/p") is not None
    else:
        assert second.find("attributes/key") is None
        assert second.findtext("note/pitch/step") == "C"
        assert "bar_markings_source" not in report
        assert any("measure boundaries" in warning for warning in report["warnings"])
