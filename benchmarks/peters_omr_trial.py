"""Reproduce the two Haydn 4/4 bar-length experiments from the verified Peters OMR."""

import argparse
import json
from collections import defaultdict
from copy import deepcopy
from fractions import Fraction
from hashlib import file_digest
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

PETERS_SHA256 = "5563c012ceb3a889021afaf8834b1ef89078a7bb8677adbf95e8874420d735de"
QUARTERS_PER_BAR = 4
TICKS_PER_QUARTER = 960
METHODS = ("whole", "voices")


def read_peters(path):
    with path.open("rb") as handle:
        digest = file_digest(handle, "sha256").hexdigest()
        if digest != PETERS_SHA256:
            raise ValueError(
                f"Expected Peters Audiveris MXL SHA-256 {PETERS_SHA256}, got {digest} ({path})."
            )
        handle.seek(0)
        with ZipFile(handle) as archive:
            manifest = ET.fromstring(archive.read("META-INF/container.xml"))
            filename = manifest.find(".//{*}rootfile").attrib["full-path"]
            return ET.fromstring(archive.read(filename))


def pitched_heads(score):
    """Preserve written pitch, tie identity, staff, voice, and chord membership in source order."""
    identities = []
    for event in score.findall("./part/measure/note"):
        if event.find("pitch") is not None:
            fields = ("pitch/step", "pitch/alter", "pitch/octave", "voice", "staff")
            pitch_and_voice = tuple(event.findtext(key, "") for key in fields)
            ties = tuple(tie.get("type") for tie in event.findall("tie"))
            identities.append((*pitch_and_voice, ties, event.find("chord") is not None))
    return identities


def source_events(measure, divisions):
    """Decode MusicXML forward/backup movements to absolute positions inside one bar."""
    cursor = previous_note = width = Fraction(0)
    voice_ends = defaultdict(Fraction)
    events = []
    for item in measure:
        duration = Fraction(int(item.findtext("duration", "0")), divisions)
        if item.tag == "backup":
            cursor -= duration
            continue
        if item.tag == "forward":
            cursor += duration
            width = max(width, cursor)
            continue
        start = cursor
        if item.tag == "attributes" and item.find("divisions") is not None:
            divisions = int(item.findtext("divisions"))
        if item.tag == "note":
            if item.find("chord") is None:
                previous_note = cursor
                cursor += duration
            else:
                start = previous_note
            voice = item.findtext("voice", "1")
            voice_ends[voice] = max(voice_ends[voice], start + duration)
            width = max(width, start + duration)
        events.append((item, start, duration))
    return events, width, voice_ends, divisions


def add_divisions(measure, index, divisions):
    attributes = ET.Element("attributes")
    ET.SubElement(attributes, "divisions").text = str(divisions)
    measure.insert(index, attributes)


def move_cursor(measure, current_tick, needed_tick):
    if current_tick != needed_tick:
        change = ET.SubElement(
            measure, "forward" if current_tick < needed_tick else "backup"
        )
        ET.SubElement(change, "duration").text = str(abs(needed_tick - current_tick))
    return needed_tick


def normalize_measure(measure, method, input_divisions):
    events, width, voice_ends, next_divisions = source_events(measure, input_divisions)
    if width == QUARTERS_PER_BAR:
        # An unchanged bar may follow a rewritten bar with different divisions.
        add_divisions(measure, int(measure[0].tag == "print"), input_divisions)
        return next_divisions, None

    def tick(position, item):
        extent = width
        if method == "voices" and item.tag == "note":
            extent = voice_ends[item.findtext("voice", "1")]
        if method == "whole" or extent > QUARTERS_PER_BAR:
            position = position * QUARTERS_PER_BAR / extent
        return round(position * TICKS_PER_QUARTER)

    del measure[:]
    add_divisions(measure, 0, TICKS_PER_QUARTER)
    cursor = latest = 0
    barlines = []
    for item, start, duration in events:
        if item.tag == "barline":
            barlines.append(item)
            continue
        if item.tag == "print":
            measure.insert(0, item)
            continue
        if item.tag == "attributes" and item.find("divisions") is not None:
            item.remove(item.find("divisions"))
        onset = tick(start, item)
        is_chord_member = item.tag == "note" and item.find("chord") is not None
        if not is_chord_member:
            cursor = move_cursor(measure, cursor, onset)
        encoded_duration = item.find("duration")
        if item.tag == "note" and encoded_duration is not None:
            end = tick(start + duration, item)
            if end <= onset:
                raise ValueError(
                    f"Normalization collapsed an event in measure {measure.get('number')}."
                )
            encoded_duration.text = str(end - onset)
            latest = max(latest, end)
            if not is_chord_member:
                cursor = end
        measure.append(item)
    target = QUARTERS_PER_BAR * TICKS_PER_QUARTER
    if latest < target:
        # A distinct silent voice extends the bar without displacing any attacks.
        move_cursor(measure, cursor, latest)
        rest = ET.SubElement(
            measure, "note", {"print-object": "no", "print-spacing": "no"}
        )
        ET.SubElement(rest, "rest")
        ET.SubElement(rest, "duration").text = str(target - latest)
        ET.SubElement(rest, "voice").text = "90"
        ET.SubElement(rest, "staff").text = "1"
    measure.extend(barlines)
    detail = {
        "source_quarters": str(width),
        "target_quarters": QUARTERS_PER_BAR,
        "last_sounding_or_rest_ticks": latest,
    }
    return next_divisions, detail


def run(source, output):
    original = read_peters(source)
    inventory = pitched_heads(original)
    report = {
        "peters_omr_sha256": PETERS_SHA256,
        "numeric_divisions_per_quarter": TICKS_PER_QUARTER,
        "xml_pitched_heads_including_ties": len(inventory),
        "methods": {},
    }
    files = {
        method: output / f"peters-normalized-{method}.musicxml" for method in METHODS
    }
    audit = output / "peters-normalization-freeze.json"
    if source.resolve() in {path.resolve() for path in [*files.values(), audit]}:
        raise ValueError(
            "The output directory would overwrite the source MXL. Choose another directory."
        )
    output.mkdir(parents=True, exist_ok=True)
    for method, target in files.items():
        candidate = deepcopy(original)
        changes = {}
        divisions = int(candidate.findtext("./part/measure/attributes/divisions"))
        for measure in candidate.findall("./part/measure"):
            divisions, detail = normalize_measure(measure, method, divisions)
            if detail:
                changes[measure.get("number")] = detail
        if pitched_heads(candidate) != inventory:
            raise ValueError(f"The {method} method changed a pitched head.")
        ET.ElementTree(candidate).write(target, encoding="utf-8", xml_declaration=True)
        with target.open("rb") as handle:
            digest = file_digest(handle, "sha256").hexdigest()
        report["methods"][method] = {
            "sha256": digest,
            "source_irregular_measures": changes,
        }
        print(f"{target}  {digest}  ({len(changes)} bars)")
    audit.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "source_mxl", type=Path, help="Audiveris 5.11.0 export of the 1880 Peters scan"
    )
    parser.add_argument(
        "output_directory",
        type=Path,
        help="Directory for two MusicXML files and their SHA-256 audit",
    )
    args = parser.parse_args()
    try:
        run(args.source_mxl, args.output_directory)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    main()
