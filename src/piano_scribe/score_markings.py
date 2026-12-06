"""Reuse DuET's expressive markings when the recovered score has the same bars."""

from dataclasses import dataclass
from fractions import Fraction
from xml.etree import ElementTree as ET


@dataclass
class Markings:
    fifths: int | None
    directions: list[tuple[Fraction, ET.Element]]


def aligned_markings(source, bars, ticks_per_quarter):
    if source is None or not source.is_file():
        return None
    part = ET.parse(source).find("part")
    if part is None or len(measures := part.findall("measure")) != len(bars):
        return None
    result = []
    divisions = 1
    signature = fifths = None
    for measure, bar in zip(measures, bars):
        position = end = Fraction(0)
        directions = []
        for event in measure:
            if event.tag == "attributes":
                divisions = int(event.findtext("divisions", str(divisions)))
                if (time := event.find("time")) is not None:
                    signature = f"{time.findtext('beats')}/{time.findtext('beat-type')}"
                if (key := event.findtext("key/fifths")) is not None:
                    if position != 0 or not -7 <= int(key) <= 7:
                        return None
                    fifths = int(key)
            elif event.tag == "direction":
                # Pedal and octave-shift lines belong to specific notes in the
                # original engraving. Only these free-standing marks transfer.
                types = [obj.tag for obj in event.findall("direction-type/*")]
                if types and all(t in {"metronome", "dynamics", "words"} for t in types):
                    offset = Fraction(int(event.findtext("offset", "0")), divisions)
                    directions.append((position + offset, event))
            elif event.tag == "backup":
                position -= Fraction(int(event.findtext("duration")), divisions)
            elif event.tag == "forward" or (
                event.tag == "note" and event.find("chord") is None and event.find("grace") is None
            ):
                position += Fraction(int(event.findtext("duration")), divisions)
                end = max(end, position)
        # Equal counts are insufficient: one misread pickup or internal bar
        # would shift every following key or tempo mark to a different phrase.
        if end * ticks_per_quarter != bar.length or signature != bar.signature:
            return None
        if any(point < 0 or point > end for point, _ in directions):
            return None
        result.append(Markings(fifths, directions))
    return result


def copy_directions(path, markings):
    tree = ET.parse(path)
    divisions = 1
    for index, (measure, marking) in enumerate(zip(tree.findall("part/measure"), markings)):
        divisions = int(measure.findtext("attributes/divisions", str(divisions)))
        if index == 0 and any(
            pos == 0 and (d.find("sound[@tempo]") is not None or d.find("direction-type/metronome") is not None)
            for pos, d in marking.directions
        ):
            for direction in measure.findall("direction"):
                if direction.find("direction-type/metronome") is not None:
                    measure.remove(direction)
        # At the first timed event the cursor is zero. Convert all incoming
        # offsets from quarter-note coordinates to the new score's divisions.
        insertion = next((i for i, e in enumerate(measure) if e.tag in {"note", "backup", "forward"}), len(measure))
        for pos, d in sorted(marking.directions, key=lambda item: item[0]):
            old = d.find("offset")
            if old is not None:
                d.remove(old)
            if pos:
                offset = ET.Element("offset", sound="yes")
                offset.text = str(round(pos * divisions))
                types = d.findall("direction-type")
                d.insert(list(d).index(types[-1]) + 1, offset)
            measure.insert(insertion, d)
            insertion += 1
    tree.write(path, encoding="utf-8", xml_declaration=True)
