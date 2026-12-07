import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree

import numpy as np
import pretty_midi

from piano_scribe import cli
from piano_scribe.notation import _audit
from piano_scribe.reference import (
    Decoration,
    Guide,
    _decorated_attacks,
    _nearby,
    _unfold,
    reference_score,
)
from piano_scribe.score_grid import _grand_staff, _Measure


def make_piece(folder):
    bars = [_Measure(192 * i, 192, "4/4", 0) for i in range(4)]
    attacks = [(i * 12, 12, 64 + (i * 7 + i // 4) % 17, 0) for i in range(64)]
    attacks += [(48 * i, 24, 43 + i % 7, 1) for i in range(16)]
    midi = pretty_midi.PrettyMIDI()
    piano = pretty_midi.Instrument(0)
    performed = attacks.copy()
    performed[20] = (*performed[20][:2], 87, 0)
    for tick, length, pitch, staff in performed:
        start = tick / 85 + 0.02 * np.sin(tick / 50) + 0.008 * staff
        piano.notes.append(pretty_midi.Note(72, pitch, start, start + length / 90))
    midi.instruments.append(piano)
    path = folder / "recording.mid"
    midi.write(str(path))
    # One key is shared by two voices, which give it different written lengths.
    tick, length, pitch, staff = attacks[12]
    attacks.append((tick, length * 2, pitch, staff))
    starts, lengths, pitches, staves = np.asarray(attacks).T
    library = folder / "References"
    library.mkdir()
    score = library / "unrelated-file-name.musicxml"
    _grand_staff(score, "A", 120, bars, starts, starts + lengths, pitches, staves, [])
    tree = ElementTree.parse(score)
    identification = tree.find("identification")
    ElementTree.SubElement(identification, "creator", {"type": "composer"}).text = "Test Composer"
    ElementTree.SubElement(identification, "rights").text = "Test edition"
    tree.write(score, encoding="utf-8", xml_declaration=True)
    return path, score, Counter(n.pitch for n in piano.notes), pitch


def test_registered_library_tracks_the_played_notes_and_shared_voices(tmp_path, monkeypatch, capsys):
    midi, source, played, shared = make_piece(tmp_path)
    monkeypatch.setattr(cli, "DEFAULT_REFERENCES", source.parent)
    assert cli.main([str(midi), "-o", str(tmp_path / "results")]) == 0
    pdf = Path(capsys.readouterr().out.strip().splitlines()[-1])
    report = json.loads((pdf.parent / "report.json").read_bytes())["notation"]
    assert report["mode"] == "reference-assisted"
    assert report["reference"]["file"] == str(source)
    assert report["reference"]["sha256"] == sha256(source.read_bytes()).hexdigest()
    assert report["shared_key_heads"] == 1
    assert report["reference"]["performance_only"] == 1
    assert report["reference"]["omitted_reference_heads"] == 1
    assert report["reference"]["credits"]["composer"] == "Test Composer"
    printed = ElementTree.parse(pdf.parent / "score.musicxml")
    assert printed.findtext("identification/creator[@type='composer']") == "Test Composer"
    assert printed.findtext("identification/rights") == "Test edition"
    assert (pdf.parent / "performance.mid").read_bytes() == midi.read_bytes()
    assert _audit(pdf.parent / "score.musicxml")[0] == played + Counter([shared])
    assert pdf.stat().st_size > 1000


def test_wrong_reference_or_an_unrelated_ending_is_rejected(tmp_path):
    midi, source, _, _ = make_piece(tmp_path)
    wrong = pretty_midi.PrettyMIDI(str(midi))
    # Preserve all pitch counts but reverse the pitches in the last half.
    notes = sorted(wrong.instruments[0].notes, key=lambda n: n.start)
    tail = notes[len(notes) // 2:]
    pitches = [n.pitch for n in reversed(tail)]
    for n, pitch in zip(tail, pitches):
        n.pitch = pitch
    bad = tmp_path / "other.mid"
    wrong.write(str(bad))
    output = tmp_path / "wrong.musicxml"
    result, audit = reference_score(bad, source, output, "Unknown")
    assert result is None and not audit["accepted"] and not output.exists()


def test_unengraveable_reference_leaves_the_output_available_for_audio_fallback(tmp_path, monkeypatch):
    from piano_scribe import reference

    midi, source, _, _ = make_piece(tmp_path)
    result_path = tmp_path / "result.musicxml"
    result_path.write_text("previous score")

    def fail_partway(data, guide, aligned, path, title):
        path.write_text("incomplete")
        raise ValueError("unrepresentable bar")

    monkeypatch.setattr(reference, "_write", fail_partway)
    result, audit = reference_score(midi, source, result_path, "Untitled")
    assert result is None and not audit["accepted"]
    assert audit["engraving_errors"][0]["reason"] == "unrepresentable bar"
    assert result_path.read_text() == "previous score"


def test_equivalent_cut_and_common_time_editions_keep_barlines_and_report_spelling(tmp_path):
    midi, source, _, _ = make_piece(tmp_path)
    tree = ElementTree.parse(source)
    for sig in tree.findall(".//time"):
        sig.find("beats").text = "2"
        sig.find("beat-type").text = "2"
    other = source.with_name("other-meter.musicxml")
    tree.write(other, encoding="utf-8")
    result, audit = reference_score(midi, source.parent, tmp_path / "out.musicxml", "Untitled")
    assert result and audit["accepted"]
    assert {result["meter"], audit["equivalent_meter_editions"][0]["first_meter"]} == {"4/4", "2/2"}


def test_an_alternative_with_different_barlines_is_ambiguous(tmp_path):
    midi, source, _, _ = make_piece(tmp_path)
    import music21

    score = music21.converter.parse(str(source))
    from piano_scribe.reference import read_guide
    guide = read_guide(score)
    bars = [_Measure(96 * i, 96, "2/4", 0) for i in range(8)]
    other = source.with_name("two-quarter-bars.musicxml")
    _grand_staff(other, "B", 120, bars, (guide.onsets * 48).astype(int), (guide.ends * 48).astype(int),
                 guide.pitches, guide.staves, [])
    result, audit = reference_score(midi, source.parent, tmp_path / "out.musicxml", "Untitled")
    assert result is None
    assert set(audit["ambiguous_files"]) == {source.name, other.name}


def test_repeats_keep_the_common_barlines_and_do_not_extend_ties_across_a_jump():
    piece = Guide(np.array([60, 63, 66]), np.array([0., 3., 4.]), np.array([1., 5., 5.]),
                  np.array([0, 1, 0]), [_Measure(0, 192, "4/4", 1), _Measure(192, 192, "4/4", 1)])
    expanded = _unfold(piece, [0, 0, 1])
    assert list(expanded.onsets) == [0, 3, 4, 7, 8]
    assert list(expanded.ends) == [1, 4, 5, 9, 9]
    assert [bar.start for bar in expanded.bars] == [0, 192, 384]


def test_rapid_reattacks_of_one_key_keep_their_written_order():
    pitches = np.array([60, 60])
    guide = Guide(pitches, np.array([0.0, 0.19]), np.array([0.15, 0.4]), np.zeros(2, dtype=int), [])
    assert _nearby(pitches, np.array([0.18, 0.21]), guide) == {0: 0, 1: 1}


def test_only_played_grace_pitches_and_rapid_alternations_become_ornaments():
    marks = (Decoration(1., 1.5, 65, 0, "ornament"), Decoration(3., 3., 69, 0, "grace"))
    guide = Guide(np.array([65, 72]), np.array([1., 3.]), np.array([1.5, 4.]), np.array([0, 0]), [],
                  decorations=marks)
    time = np.array([0.9, 0.96, 1., 1.18, 2.1, 2.88, 3.])
    pitch = np.array([65, 67, 65, 58, 69, 69, 72])
    matched = {2: 0, 6: 1}
    actual = _decorated_attacks(pitch, time, guide, matched, (np.array([0., 4.]), np.array([0., 4.])))
    assert actual == {0: marks[0], 1: marks[0], 5: marks[1]}


def test_repeat_signs_require_the_same_engraved_visits_including_pedal(tmp_path):
    from music21 import converter, repeat

    from piano_scribe.reference_repeats import fold_equivalent_repeats

    route = (0, 1, 0, 1, 2)
    bars = [_Measure(i * 192, 192, "4/4", 0) for i in range(5)]
    attacks = [(i * 192 + 48 * beat, 48, [60, 62, 64, 65][beat] + 12 * src, 0)
               for i, src in enumerate(route) for beat in range(4)]
    attacks += [(i * 192, 192, [43, 48, 55][src], 1) for i, src in enumerate(route)]
    starts, durations, pitches, staves = np.array(attacks).T
    path = tmp_path / "test.musicxml"
    _grand_staff(path, "Repeat", 120, bars, starts, starts + durations, pitches, staves, [])
    result = fold_equivalent_repeats(path, route)
    assert result["folded"]
    score = converter.parse(str(path), forceSource=True)
    assert repeat.Expander(score.parts[0]).measureMap() == list(route)
    assert _audit(path)[1]["measures"] == 3
    assert ElementTree.parse(path).find(".//repeat[@direction='backward']") is not None

    _grand_staff(path, "Repeat", 120, bars, starts, starts + durations, pitches, staves, [(384, 432)])
    result = fold_equivalent_repeats(path, route)
    assert not result["folded"]
    assert {"source_measure_index": 0, "differences": ["pedal"]} in result["different_written_bars"]
    assert _audit(path)[1]["measures"] == 5


def test_reference_preserves_tie_into_a_written_septuplet(tmp_path):
    from music21 import duration, meter, note, stream, tie

    from piano_scribe.reference import _write, read_guide

    piece = stream.Score()
    top = stream.PartStaff()
    bar = stream.Measure(number=1)
    bar.insert(0, meter.TimeSignature("4/4"))
    principal = note.Note("C5", quarterLength=1)
    principal.tie = tie.Tie("start")
    bar.append(principal)
    for i in range(7):
        value = note.Note(72 + i, type="eighth")
        value.duration.appendTuplet(duration.Tuplet(7, 4, "eighth", "eighth"))
        if i == 0:
            value.tie = tie.Tie("stop")
        bar.append(value)
    bar.append(note.Rest(quarterLength=1))
    top.append(bar)
    bass = stream.PartStaff()
    bass_bar = stream.Measure(number=1)
    bass_bar.append(note.Note("C3", quarterLength=4))
    bass.append(bass_bar)
    piece.insert(0, top)
    piece.insert(0, bass)
    guide = read_guide(piece)
    assert guide.ticks % 7 == 0
    matched = {i: i for i in range(len(guide.pitches))}
    data = {"ref_pitch": guide.pitches, "ref_onset": guide.onsets, "ref_offset": guide.ends,
                "pedal_value": np.array([]), "pedal_time": np.array([]), "midi_input_cleanup": {}}
    path = tmp_path / "septuplet.musicxml"
    _write(data, guide, (matched, (np.array([0., 4.]), np.array([0., 4.])), {}), path, "Test")
    printed = ElementTree.parse(path)
    septuplet = [n for n in printed.findall(".//note") if n.findtext("time-modification/actual-notes") == "7"]
    assert len(septuplet) == 7
    assert all(n.findtext("time-modification/normal-notes") == "4" for n in septuplet)
    assert septuplet[0].find("tie[@type='stop']") is not None
    assert _audit(path)[0] == Counter(guide.pitches)
