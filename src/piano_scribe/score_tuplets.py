"""Complete unambiguous MusicXML tuplet boundaries for the score engraver."""

from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
from itertools import groupby, pairwise
from math import gcd
from pathlib import Path
from tempfile import TemporaryDirectory

from lxml import etree

_TYPES = ("maxima", "long", "breve", "whole", "half", "quarter", "eighth", "16th", "32nd", "64th", "128th",
          "256th", "512th", "1024th")
_WRITTEN = {name: Fraction(32, 2**index) for index, name in enumerate(_TYPES)}


@dataclass
class _Head:
    note: object
    measure: int
    onset: Fraction
    duration: Fraction
    written: Fraction
    ratio: tuple[int, int] | None
    protected: bool


def _boundaries(group):
    if len(group) < 2 or group[0].measure != group[-1].measure or any(h.protected for h in group):
        return False
    actual, normal = group[0].ratio
    if min(actual, normal) < 2 or gcd(actual, normal) != 1:
        return False
    if any(left.onset + left.duration != right.onset for left, right in pairwise(group)):
        return False
    if any(h.written <= 0 or h.duration * actual != h.written * normal for h in group):
        return False
    # Note types and dots are dyadic. Their common unit can be smaller than
    # the shortest dotted member. Accept exactly *one* complete tuplet.
    denominator = max(h.written.denominator for h in group)
    units = [int(h.written * denominator) for h in group]
    return sum(units) == actual * gcd(*units)


def _mark(note, kind):
    namespace = etree.QName(note).namespace
    prefix = f"{{{namespace}}}" if namespace else ""
    notations = note.find("{*}notations")
    if notations is None:
        notations = etree.Element(prefix + "notations")
        # MusicXML requires notations before lyrics and playback data.
        trailing = next((child for child in note if child.tag in
                         {prefix + "lyric", prefix + "play", prefix + "listen"}), None)
        if trailing is None:
            note.append(notations)
        else:
            trailing.addprevious(notations)
    etree.SubElement(notations, prefix + "tuplet", type=kind, number="1")


def _part_groups(part):
    lanes = defaultdict(list)
    opened = defaultdict(set)
    unsafe = set()
    divisions = 1
    for number, measure in enumerate(part.findall("{*}measure")):
        cursor = Fraction()
        for element in measure:
            if not isinstance(element.tag, str):
                continue
            name = etree.QName(element).localname
            if name == "attributes":
                divisions = int(element.findtext("{*}divisions", str(divisions)))
                continue
            if name not in {"note", "backup", "forward"}:
                continue
            length = Fraction(int(element.findtext("{*}duration", "0")), divisions)
            if name != "note":
                cursor += length if name == "forward" else -length
                continue
            lane = (element.findtext("{*}staff", "1"), element.findtext("{*}voice", "1"))
            marks = element.findall("{*}notations/{*}tuplet")
            protected = bool(opened[lane] or marks) or element.find("{*}notations/{*}ornaments/{*}tremolo") is not None
            for mark in marks:
                ident = mark.get("number", "1")
                if mark.get("type") == "start":
                    if ident in opened[lane]:
                        unsafe.add(lane)
                    opened[lane].add(ident)
                elif mark.get("type") == "stop":
                    if ident not in opened[lane]:
                        # An unmatched or cross-staff bracket can span other notes.
                        # Preserve both lanes when the boundary is ambiguous.
                        unsafe.add(lane)
                        unsafe.update(key for key, ids in opened.items() if ident in ids)
                    opened[lane].discard(ident)
            if element.find("{*}chord") is not None:
                if lanes[lane]:
                    lanes[lane][-1].protected = True
                continue
            mod = element.find("{*}time-modification")
            ratio = None if mod is None else (int(mod.findtext("{*}actual-notes")), int(mod.findtext("{*}normal-notes")))
            dots = len(element.findall("{*}dot"))
            written = _WRITTEN.get(element.findtext("{*}type"), Fraction()) * Fraction(2 ** (dots + 1) - 1, 2**dots)
            protected |= element.find("{*}grace") is not None or element.find("{*}cue") is not None
            lanes[lane].append(_Head(element, number, cursor, length, written, ratio, protected))
            cursor += length
    for lane, heads in lanes.items():
        if lane in unsafe or opened[lane]:
            continue
        for ratio, run in groupby(heads, key=lambda h: h.ratio):
            if ratio is not None:
                group = list(run)
                if _boundaries(group):
                    yield group[0].note, group[-1].note


def complete_tuplet_boundaries(xml_path: Path) -> int:
    """Add display boundaries to exact, complete, markerless tuplets in a generated MusicXML score."""
    xml_path = Path(xml_path)
    tree = etree.parse(str(xml_path), etree.XMLParser(resolve_entities=False, no_network=True))
    try:
        groups = [bounds for part in tree.findall("{*}part") for bounds in _part_groups(part)]
    except (TypeError, ValueError, ZeroDivisionError):
        # Leave an unsupported rhythm or malformed divisions to the existing importer.
        return 0
    if groups:
        for first, last in groups:
            _mark(first, "start")
            _mark(last, "stop")
        with TemporaryDirectory(dir=xml_path.parent) as scratch:
            output = Path(scratch) / xml_path.name
            tree.write(str(output), encoding=tree.docinfo.encoding or "UTF-8", xml_declaration=True)
            output.chmod(xml_path.stat().st_mode & 0o777)
            output.replace(xml_path)
    return len(groups)
