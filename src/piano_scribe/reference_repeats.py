"""Engrave a performed repeat once when every printed event on both visits agrees."""

import itertools
from collections import Counter, defaultdict
from xml.etree import ElementTree as ET


def _simple_repeats(route):
    visits = Counter((right, left) for left, right in itertools.pairwise(route) if right <= left)
    sections = sorted((start, end, additional + 1) for (start, end), additional in visits.items())
    if not sections or any(a[1] >= b[0] for a, b in itertools.pairwise(sections)):
        return []
    expanded = []
    cursor = 0
    for start, end, times in sections:
        expanded.extend(range(cursor, start))
        expanded.extend(list(range(start, end + 1)) * times)
        cursor = end + 1
    expanded.extend(range(cursor, max(route) + 1))
    return sections if tuple(expanded) == route else []


def _events(measure, divisions):
    cursor = last_start = 0
    notes, pedal = [], []
    for event in measure:
        if event.tag == "attributes":
            divisions = int(event.findtext("divisions", str(divisions)))
        elif event.tag == "backup":
            cursor -= int(event.findtext("duration"))
        elif event.tag == "forward":
            cursor += int(event.findtext("duration"))
        elif event.tag == "note":
            if event.find("chord") is None:
                last_start = cursor
                cursor += int(event.findtext("duration", "0"))
            # Include rest lengths, grace order, accidentals, ties, beams and voice
            # assignments. Divisions can change across MusicXML measures.
            notes.append((last_start / divisions, ET.canonicalize(ET.tostring(event), strip_text=True)))
        elif event.tag == "direction" and event.find("direction-type/pedal") is not None:
            position = (cursor + float(event.findtext("offset", "0"))) / divisions
            pedal.append((position, ET.canonicalize(ET.tostring(event), strip_text=True)))
    return divisions, (notes, pedal)


def fold_equivalent_repeats(path, route):
    """Keep the performed order if any visit has a different note, rest or pedal sign."""
    tree = ET.parse(path)
    part = tree.find("part")
    measures = part.findall("measure")
    sections = _simple_repeats(route)
    report = {"folded": False, "measure_visits": list(route), "different_written_bars": []}
    if not sections or len(measures) != len(route):
        return report
    signatures = {}
    kept = {}
    differences = defaultdict(set)
    divisions = 1
    for original, measure in zip(route, measures):
        divisions, signature = _events(measure, divisions)
        if original in signatures:
            if signature[0] != signatures[original][0]:
                differences[original].add("notation")
            if signature[1] != signatures[original][1]:
                differences[original].add("pedal")
        else:
            signatures[original] = signature
            kept[original] = measure
    if differences:
        report["different_written_bars"] = [
            {"source_measure_index": i, "differences": sorted(reasons)} for i, reasons in sorted(differences.items())
        ]
        return report
    for original, measure in zip(route, measures):
        if measure is not kept[original]:
            part.remove(measure)
    first_number = int(measures[0].get("number", "1"))
    for i, measure in kept.items():
        measure.set("number", str(first_number + i))
    for first, last, times in sections:
        for index, side in ((first, "left"), (last, "right")):
            measure = kept[index]
            line = measure.find(f"barline[@location='{side}']")
            if line is None:
                line = ET.Element("barline", {"location": side})
                measure.insert(0 if side == "left" else len(measure), line)
            style = line.find("bar-style")
            if style is None:
                style = ET.SubElement(line, "bar-style")
            style.text = "heavy-light" if side == "left" else "light-heavy"
            attributes = {"direction": "forward" if side == "left" else "backward"}
            if side == "right" and times != 2:
                attributes["times"] = str(times)
            ET.SubElement(line, "repeat", attributes)
    tree.write(path, encoding="utf-8", xml_declaration=True)
    report["folded"] = True
    return report
