"""Compare a privately annotated public score preview with two readings of a generated score."""

import argparse
import hashlib
import json
from collections import Counter
from importlib.metadata import version
from pathlib import Path
from xml.etree import ElementTree as ET

import pikepdf
import verovio
from engraving_crosscheck import matched_heads
from music21 import chord, converter, stream

ROOT = Path("outputs/request-3T2Lyho_91Y/Tony Ann – ICARUS (Official Visualizer)")
GLYPH_PAGE = "https://www.musicnotes.com/images/productimages/large/mtd/mn0283420.gif"
DIGEST = "1a6a24ac9f68ee411e4a8667532bca32a521889f0ff17d68958cb0ad201c1577"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
BARS = 14


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def xml_reader(path):
    score = converter.parse(str(path), forceSource=True)
    notes, starts = [], {}
    for staff, part in enumerate(score.parts, 1):
        for measure in part.getElementsByClass(stream.Measure):
            bar = measure.number
            starts[bar] = float(measure.offset)
            for obj in measure.flatten().notes:
                if obj.duration.isGrace:
                    continue
                members = obj.notes if isinstance(obj, chord.Chord) else (obj,)
                for n in members:
                    if n.tie is None or n.tie.type not in {"stop", "continue"}:
                        notes.append((bar, staff, starts[bar] + float(obj.offset), n.pitch.midi))
    return notes, starts


def pdf_renderer(path):
    # Read score positions from the same renderer version and pedal representation as the vector PDF.
    source = ET.parse(path)
    for pedal in source.iter("pedal"):
        pedal.set("line", "no")
        pedal.set("sign", "yes")
    engine = verovio.toolkit()
    engine.setOptions({"inputFrom": "xml", "expandNever": True})
    assert engine.loadData(ET.tostring(source.getroot(), encoding="unicode"))
    mei = ET.fromstring(engine.getMEI())
    measures = {m.get(XML_ID): int(m.get("n")) for m in mei.findall(".//{*}measure")}
    tied_in = {node.get("endid")[1:] for node in mei.findall(".//{*}tie[@endid]")}
    heads = {}
    for m in mei.findall(".//{*}measure"):
        for staff in m.findall("./{*}staff"):
            grace = {n.get(XML_ID) for g in staff.findall(".//{*}graceGrp") for n in g.findall(".//{*}note")}
            for n in staff.findall(".//{*}note"):
                note_id = n.get(XML_ID)
                if not n.get("grace") and note_id not in grace and note_id not in tied_in:
                    heads[note_id] = (int(m.get("n")), int(staff.get("n")))
    notes, starts = [], {}
    for point in engine.renderToTimemap({"includeMeasures": True}):
        quarter = float(point["qstamp"])
        if point.get("measureOn") in measures:
            starts[measures[point["measureOn"]]] = quarter
        for ident in point.get("on", []):
            if ident in heads:
                notes.append((*heads[ident], quarter, engine.getMIDIValuesForElement(ident)["pitch"]))
    return notes, starts


def compare(reference, prediction):
    groups = {}
    for label, staff in (("both", None), ("upper", 1), ("lower", 2)):
        sides = [[(row[2], row[3]) for row in source if staff is None or row[1] == staff]
                 for source in (reference, prediction)]
        if not any(sides):
            groups[label] = {"reference": 0, "estimated": 0, "matched": 0, "f1": None}
        else:
            groups[label] = matched_heads(*sides)
    return groups


def results(gold, product, starts):
    product = [n for n in product if 1 <= n[0] <= BARS]
    local = [(bar, staff, (bar - 1) * 4 + onset - starts[bar], pitch) for bar, staff, onset, pitch in product]
    def window(notes, first, last):
        return [n for n in notes if first <= n[0] <= last]
    def bar_pitches(notes):
        return Counter((n[0], n[3]) for n in notes)
    by_bar = {}
    for i in range(1, BARS + 1):
        src = window(gold, i, i)
        predicted = window(product, i, i)
        by_bar[i] = {"absolute": compare(src, predicted),
                     "from_own_barline": compare(src, window(local, i, i)),
                     "matched_pitch_only": sum((bar_pitches(src) & bar_pitches(predicted)).values())}
    return {"bar_start_quarters": [starts[i] for i in range(1, BARS + 2)],
            "first_four_absolute": compare(window(gold, 1, 4), window(product, 1, 4)),
            "first_fourteen_absolute": compare(gold, product),
            "first_fourteen_from_own_barlines": compare(gold, local),
            "matched_pitch_only_in_same_bar": sum((bar_pitches(gold) & bar_pitches(product)).values()),
            "by_bar": by_bar}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", required=True, type=Path, help="Musicnotes' public page-one GIF")
    parser.add_argument("--annotations", required=True, type=Path, help="Private [bar, staff, 16th-slot, MIDI] rows")
    parser.add_argument("--xml", type=Path, default=ROOT / "score.musicxml")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    assert sha(args.preview) == DIGEST
    rows = json.loads(args.annotations.read_bytes())
    assert len(rows) == len(set(map(tuple, rows)))
    assert {b for b, _, _, _ in rows} == set(range(1, BARS + 1))
    assert all(1 <= st <= 2 and 0 <= t <= 15 and 0 <= p <= 127 for _, st, t, p in rows)
    gold = [(b, staff, (b - 1) * 4 + t / 4, p) for b, staff, t, p in rows]
    pdf = args.xml.with_suffix(".pdf")
    with pikepdf.open(pdf) as doc:
        assert len(doc.pages) and all(pikepdf.parse_content_stream(page) for page in doc.pages)
        pages = len(doc.pages)
    root = ET.parse(args.xml)
    bars = root.findall("./part/measure")[:BARS]
    attacks = [n for bar in bars for n in bar.findall("note") if n.find("pitch") is not None and
               n.find("grace") is None and n.find("tie[@type='stop']") is None]
    tuplets = Counter((n.findtext("time-modification/actual-notes"), n.findtext("time-modification/normal-notes"))
                      for n in attacks if n.find("time-modification") is not None)
    result = {
        "preview": GLYPH_PAGE, "preview_sha256": DIGEST, "annotations_sha256": sha(args.annotations),
        "grading_units": "fourteen numbered bars; exact MIDI pitch and +/- 1/16 quarter-note; tie-stop/grace omitted",
        "xml_sha256": sha(args.xml), "pdf_sha256": sha(pdf), "verified_pdf_pages": pages,
        "software": {n: version(n) for n in ("music21", "verovio")},
        "tuplet_attack_counts_xml": {f"{a}:{n}": count for (a,n),count in tuplets.items()},
        "music21": results(gold, *xml_reader(args.xml)),
        "verovio": results(gold, *pdf_renderer(args.xml)),
    }
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
