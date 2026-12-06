"""A one-pass practice score from the bars actually played on their first visit."""

from copy import deepcopy
from itertools import groupby
from xml.etree import ElementTree as ET


def _drop_tie(note, kind):
    for parent, tag in ((note, "tie"), (note.find("notations"), "tied")):
        if parent is not None:
            for node in parent.findall(f"{tag}[@type='{kind}']"):
                parent.remove(node)


def _phrase_ties(measures):
    """At a splice a pianist can rearticulate a note tied from an omitted pass."""
    open_ties = {}
    for measure in measures:
        for note in measure.findall("note"):
            if note.find("pitch") is None:
                continue
            key = tuple(note.findtext(tag) for tag in ("staff", "voice", "pitch/step", "pitch/alter", "pitch/octave"))
            if note.find("tie[@type='stop']") is not None and open_ties.pop(key, None) is None:
                _drop_tie(note, "stop")
            if note.find("tie[@type='start']") is not None:
                open_ties[key] = note
    for note in open_ties.values():
        _drop_tie(note, "start")


def _pedal_mark(kind, original):
    direction = deepcopy(original)
    for offset in direction.findall("offset"):
        direction.remove(offset)
    direction.find("direction-type/pedal").set("type", kind)
    return direction


def write_first_visits(source, destination, route, title):
    first = {}
    for i, original in enumerate(route):
        first.setdefault(original, i)
    if len(first) == len(route) or list(first) != sorted(first):
        return None
    tree = ET.parse(source)
    part = tree.find("part")
    measures = part.findall("measure")
    if len(measures) != len(route):
        return None
    first_number = int(measures[0].get("number", "1"))
    attrs, pedal = {}, {}
    previous_attrs, previous_pedal = {}, {}
    keep = set(first.values())
    for i, measure in enumerate(measures):
        local = measure.find("attributes")
        if local is not None:
            for value in local:
                if value.tag in {"divisions", "key", "time", "clef"}:
                    attrs[value.tag, value.get("number")] = value
        if i in keep and i > 0 and i - 1 not in keep:
            # A meter/key or a pedal change may have occurred during a skipped visit.
            for key, value in attrs.items():
                if value is previous_attrs.get(key) or (local is not None and value in list(local)):
                    continue
                if local is None:
                    local = ET.Element("attributes")
                    measure.insert(0, local)
                local.append(deepcopy(value))
            if local is not None:
                order = ("divisions", "key", "time", "staves", "part-symbol", "instruments", "clef", "staff-details")
                local[:] = sorted(local, key=lambda el: order.index(el.tag) if el.tag in order else len(order))
            index = next((n for n, el in enumerate(measure) if el.tag not in {"print", "attributes", "barline"}), 0)
            for number in sorted(previous_pedal.keys() - pedal.keys()):
                measure.insert(index, _pedal_mark("stop", previous_pedal[number]))
                index += 1
            for number in sorted(pedal.keys() - previous_pedal.keys()):
                measure.insert(index, _pedal_mark("start", pedal[number]))
                index += 1
        for direction in measure.findall("direction"):
            mark = direction.find("direction-type/pedal")
            if mark is not None:
                number = mark.get("number", "1")
                if mark.get("type") == "start":
                    pedal[number] = direction
                elif mark.get("type") == "stop":
                    pedal.pop(number, None)
        if i in keep:
            measure.set("number", str(first_number + route[i]))
            previous_attrs, previous_pedal = attrs.copy(), pedal.copy()
        else:
            part.remove(measure)
    last = measures[max(keep)]
    end = next((i for i, el in enumerate(last) if el.tag == "barline" and el.get("location") == "right"), len(last))
    for mark in previous_pedal.values():
        last.insert(end, _pedal_mark("stop", mark))
    for _, group in groupby(enumerate(first.values()), key=lambda item: item[1] - item[0]):
        _phrase_ties([measures[i] for _, i in group])
    for tag in ("work/work-title", "movement-title"):
        node = tree.find(tag)
        if node is not None:
            node.text = title
    tree.write(destination, encoding="utf-8", xml_declaration=True)
    return {"measures": len(first), "omitted_repeat_visits": len(route) - len(first), "selection": "first performed visit"}
