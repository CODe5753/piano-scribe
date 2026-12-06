# /// script
# requires-python = ">=3.11,<3.12"
# dependencies = ["mir-eval==0.8.2", "music21==9.9.1", "pretty-midi==0.2.11.post0", "remotezip==0.12.3"]
# ///
"""Audit an already generated score against an independent edition or the piano sensors."""

import argparse
import json
from bisect import bisect_left
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pretty_midi
from music21 import chord, converter, repeat, stream
from smd import (
    Event,
    performance_events,
    pitchwise_matching,
    score_prefix,
    written_events,
)


def extract_first_movement(source, destination):
    """Copy MusicXML up to a final barline where the next measure number restarts at 1."""
    if source.suffix.lower() == ".mxl":
        with ZipFile(source) as archive:
            container = ET.fromstring(archive.read("META-INF/container.xml"))
            name = container.find(".//{*}rootfile").get("full-path")
            root = ET.fromstring(archive.read(name))
    else:
        root = ET.parse(source).getroot()
    stops = []
    for part in root.findall("part"):
        measures = part.findall("measure")
        ends = [
            i
            for i in range(len(measures) - 1)
            if measures[i + 1].get("number") == "1"
            and any(
                b.findtext("bar-style") == "light-heavy"
                for b in measures[i].findall("barline")
            )
        ]
        if not ends:
            raise ValueError("No final barline followed by measure 1")
        stops.append(ends[0] + 1)
        for measure in measures[stops[-1] :]:
            part.remove(measure)
    if not stops or len(set(stops)) != 1:
        raise ValueError("The parts do not agree on the first movement boundary")
    ET.ElementTree(root).write(destination, encoding="utf-8", xml_declaration=True)
    return {"written_measure_elements": stops[0]}


def common_barlines(path):
    score = converter.parse(str(path), forceSource=True)
    heads = []
    for part in score.parts:
        for obj in part.flatten().notes:
            members = obj.notes if isinstance(obj, chord.Chord) else (obj,)
            if not obj.duration.isGrace and any(
                n.tie is None or n.tie.type == "start" for n in members
            ):
                heads.append(float(obj.offset))
    first = min(heads)
    measures = list(score.parts[0].getElementsByClass(stream.Measure))
    barlines = [float(m.offset) - first for m in measures] + [
        float(score.highestTime) - first
    ]
    notes, _ = written_events(path, full_edition=True)
    positions = [n.onset for n in notes]
    cursor, played = 0.0, []
    for index in repeat.Expander(score.parts[0]).measureMap():
        start, end = barlines[index : index + 2]
        for n in notes[bisect_left(positions, start) : bisect_left(positions, end)]:
            played.append(
                n._replace(onset=n.onset - start + cursor, end=n.end - start + cursor)
            )
        cursor += end - start
    origin = min(n.onset for n in played)
    return [n._replace(onset=n.onset - origin, end=n.end - origin) for n in played]


def acoustic_omissions(sensor_path, performance_path, audit):
    sensor = performance_events(sensor_path, until=None)
    detected = performance_events(performance_path, until=None)
    used = {i for i, _ in pitchwise_matching(sensor, detected, 0.05)}
    missing = [n for i, n in enumerate(sensor) if i not in used]

    def events(rows, time):
        return sorted(Event(row[time], row[time] + 0.1, row["pitch"]) for row in rows)

    pending = events(audit["unconfirmed_edition_heads"], "projected_seconds")
    variants = events(audit["performed_variants"], "seconds")
    associations = pitchwise_matching(missing, pending, 0.05)
    velocities = {
        (n.start, n.pitch): n.velocity
        for instrument in pretty_midi.PrettyMIDI(str(sensor_path)).instruments
        if not instrument.is_drum
        for n in instrument.notes
    }
    return {
        "unconfirmed_edition_heads": len(pending),
        "unmatched_sensor_attacks": len(missing),
        "unmatched_sensor_near_edition_head": [
            {
                "sensor_seconds": round(missing[i].onset, 4),
                "pitch": missing[i].pitch,
                "velocity": velocities[missing[i].onset, missing[i].pitch],
            }
            for i, _ in associations
        ],
        "played_variants": len(variants),
        "variants_matched_to_sensor": len(pitchwise_matching(sensor, variants, 0.05)),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for order in ("written", "playback"):
        comparison = commands.add_parser(order)
        comparison.add_argument("independent_edition", type=Path)
        comparison.add_argument("output_musicxml", type=Path)
    attacks = commands.add_parser("attacks")
    attacks.add_argument("sensor", type=Path)
    attacks.add_argument("performance", type=Path)
    attacks.add_argument("report", type=Path)
    movement = commands.add_parser("first-movement")
    movement.add_argument("source", type=Path)
    movement.add_argument("destination", type=Path)
    args = parser.parse_args()
    if args.command == "playback":
        result = score_prefix(
            common_barlines(args.independent_edition),
            common_barlines(args.output_musicxml),
            None,
        )
        result = result["pitch_and_written_onset"]
    elif args.command == "written":
        gold, estimate = (
            written_events(path, full_edition=True)[0]
            for path in (args.independent_edition, args.output_musicxml)
        )
        result = score_prefix(gold, estimate, None)["pitch_and_written_onset"]
    elif args.command == "first-movement":
        result = extract_first_movement(args.source, args.destination)
    else:
        report = json.loads(args.report.read_text())
        audit = report["notation"]["reference"] if "notation" in report else report
        result = acoustic_omissions(args.sensor, args.performance, audit)
    print(json.dumps(result, ensure_ascii=False))
