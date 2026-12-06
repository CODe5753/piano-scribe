from xml.etree import ElementTree as ET

from piano_scribe.practice import write_first_visits


def test_first_visits_keep_played_variations_in_full_score_and_restart_ties_and_meter_at_splice(tmp_path):
    source, practice = tmp_path / "score.musicxml", tmp_path / "practice.musicxml"
    root = ET.fromstring("<score-partwise><movement-title>Concert</movement-title><part/></score-partwise>")
    part = root.find("part")
    for i, step in enumerate(("C", "G", "E", "B", "F")):
        measure = ET.SubElement(part, "measure", number=str(i + 1))
        if i in (0, 3):
            time = ET.SubElement(ET.SubElement(measure, "attributes"), "time")
            ET.SubElement(time, "beats").text = "3" if i == 0 else "4"
        if i == 3:
            direction = ET.SubElement(measure, "direction")
            ET.SubElement(ET.SubElement(direction, "direction-type"), "pedal", type="start")
        note = ET.SubElement(measure, "note")
        ET.SubElement(ET.SubElement(note, "pitch"), "step").text = step
        if i in (1, 4):
            kind = "start" if i == 1 else "stop"
            ET.SubElement(note, "tie", type=kind)
            ET.SubElement(ET.SubElement(note, "notations"), "tied", type=kind)
    ET.ElementTree(root).write(source)
    original = source.read_bytes()
    details = write_first_visits(source, practice, [0, 1, 0, 1, 2], "One pass")
    assert (details["measures"], details["omitted_repeat_visits"]) == (3, 2)
    music = ET.parse(practice)
    assert music.findtext("movement-title") == "One pass"
    assert [n.text for n in music.findall(".//pitch/step")] == ["C", "G", "F"]
    assert music.findall(".//tied") == music.findall(".//tie") == []
    assert music.findtext('.//measure[@number="3"]/attributes/time/beats') == "4"
    assert music.find('.//measure[@number="3"]//pedal[@type="start"]') is not None
    assert source.read_bytes() == original
    assert write_first_visits(source, tmp_path / "unused.xml", [0, 1, 2, 3, 4], "One pass") is None
