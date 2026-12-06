from collections import Counter
from xml.etree import ElementTree as ET

from music21 import expressions, instrument, metadata, meter, note, stream

from piano_scribe.reference_multistaff import (
    eligible_multistaff_xml,
    multistaff_readings,
)


def staff(part_id, pitches, *, ossia=False):
    result = stream.PartStaff(id=part_id)
    result.partName = "Piano"
    result.insert(0, instrument.Piano())
    for i, value in enumerate(pitches):
        measure = stream.Measure(number=i + 1)
        if i == 0:
            measure.insert(0, meter.TimeSignature("4/4"))
        if value is not None:
            if ossia:
                measure.insert(0, expressions.TextExpression("Ossia"))
            measure.append(note.Note(value, quarterLength=4))
        else:
            measure.append(note.Rest(quarterLength=4))
        result.append(measure)
    return result


def test_sparse_third_staff_retains_every_pitch_and_onset_without_reparenting(monkeypatch):
    from music21 import repeat

    def invalid_ending(expander):
        raise KeyError("unlinked ending")

    monkeypatch.setattr(repeat.Expander, "measureMap", invalid_ending)
    score = stream.Score()
    parts = [staff("P1-Staff1", [None, 87, None, None]), staff("P1-Staff2", [70, 71, 72, 73]),
             staff("P1-Staff3", [50, 51, 52, 53])]
    for part in parts:
        score.insert(0, part)
    [reading] = multistaff_readings(score)
    assert reading.measure_map == ()
    assert list(score.parts) == parts
    assert all(part.getOffsetInHierarchy(score) == 0 for part in parts)
    heads = Counter(zip(reading.guide.onsets, reading.guide.pitches, reading.guide.staves))
    assert heads == Counter([(4, 87, 0)] + [(4 * i, 70 + i, 0) for i in range(4)] +
                            [(4 * i, 50 + i, 1) for i in range(4)])
    assert reading.auxiliary_supported({i: i for i in range(9)})
    assert not reading.auxiliary_supported({i: i for i, st in enumerate(reading.original_staff) if st != 0})


def test_ossia_replaces_only_its_two_staff_passage_and_never_duplicates_it():
    score = stream.Score()
    for part in [staff("P1-Staff1", [None, 78, None, None], ossia=True),
                 staff("P1-Staff2", [None, 55, None, None]), staff("P1-Staff3", [73] * 4),
                 staff("P1-Staff4", [48] * 4)]:
        score.insert(0, part)
    readings = list(multistaff_readings(score))
    assert [r.ossia_bars for r in readings] == [(), ((1, 1),)]
    assert [set(r.guide.pitches[r.guide.onsets == 4]) for r in readings] == [{48, 73}, {55, 78}]
    assert all(len(r.guide.pitches) == 8 for r in readings)
    score.metadata = metadata.Metadata(title="Sonata for piano four hands")
    assert not list(multistaff_readings(score, certified_solo_piano=True))


def test_a_separate_score_part_needs_single_instrument_provenance():
    root = ET.fromstring('<score-partwise><part-list><score-part id="P1"><part-name>Piano</part-name></score-part>'
                         '<score-part id="P2"><part-name>Piano</part-name></score-part></part-list>'
                         '<part id="P1"><measure><attributes><staves>2</staves></attributes></measure></part>'
                         '<part id="P2"><measure/></part></score-partwise>')
    assert not eligible_multistaff_xml(root)
    assert eligible_multistaff_xml(root, certified_solo_piano=True)
    ET.SubElement(root, "movement-title").text = "Piano duet in A"
    assert not eligible_multistaff_xml(root, certified_solo_piano=True)
