"""Prepare score guides from Kyle Rother's CC BY 4.0 UCT open-score WTC edition.

The LilyPond compiler resolves relative pitches, chords, tuplets, voices and ties.
Each separately named voice in the resulting score MIDI retains its own voice in a
two-staff MusicXML wrapper. This adapter has no access to performance or other editions.
"""

import argparse
import re
import subprocess
from bisect import bisect_right
from collections import defaultdict, deque
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import mido


def child(parent, tag, value=None, **attrs):
    node = ET.SubElement(parent, tag, attrs)
    if value is not None:
        node.text = str(value)
    return node


def compile_voices(archive, bwv, executable, directory):
    with ZipFile(archive) as zipped:
        sources = [
            p
            for p in zipped.namelist()
            if p.startswith("book")
            and re.search(rf"_{bwv}(?:/|_)", p)
            and Path(p).name.startswith("fugue")
            and p.endswith(".ly")
        ]
        if len(sources) != 1:
            raise ValueError(f"Expected a single LilyPond source for BWV {bwv} in {archive}.")
        source = zipped.read(sources[0]).decode("utf-8-sig")
    blocks = re.findall(r"\\(book|score|paper|layout|midi)\s*\{", source)
    if blocks[-2:] != ["score", "layout"] or blocks.count("score") != 1:
        raise ValueError("The source does not have the expected single closing score block.")
    # Preserve the original engraving, staff transpositions and instrument contexts.
    # Ask that same score to emit MIDI in addition to its existing layout.
    final = source.rindex("}")
    source_path = directory / "voices.ly"
    source_path.write_text(source[:final] + "\\midi { }\n" + source[final:])
    subprocess.run(
        [str(executable), "-dno-print-pages", "-o", str(directory / "score"), str(source_path)], check=True
    )
    partials = set(re.findall(r"\\partial\s+(\d+)(\.*)", source))
    if len(partials) > 1:
        raise ValueError("The source contains more than one pickup length.")
    pickup = Fraction(0)
    if partials:
        den, dots = partials.pop()
        pickup = Fraction(4, int(den)) * (2 - Fraction(1, 2 ** len(dots)))
    return mido.MidiFile(directory / "score.midi"), pickup


def track_attacks(track):
    time = 0
    held = defaultdict(deque)
    notes = []
    for msg in track:
        time += msg.time
        if msg.type == "note_on" and msg.velocity:
            held[msg.note].append(time)
        elif msg.type == "note_off" or (msg.type == "note_on" and not msg.velocity):
            start = held[msg.note].popleft()
            notes.append((start, time, msg.note))
    if any(held.values()):
        raise ValueError("Unclosed event in the engraved score MIDI.")
    return sorted(notes)


def pitch_element(parent, midi):
    step, alter = [
        ("C", 0),
        ("C", 1),
        ("D", 0),
        ("E", -1),
        ("E", 0),
        ("F", 0),
        ("F", 1),
        ("G", 0),
        ("A", -1),
        ("A", 0),
        ("B", -1),
        ("B", 0),
    ][midi % 12]
    pitch = child(parent, "pitch")
    child(pitch, "step", step)
    if alter:
        child(pitch, "alter", alter)
    child(pitch, "octave", midi // 12 - 1)


def wrap_midi(midi, bwv, output, pickup=0):
    from music21.key import Key

    voices = [n for track in midi.tracks if (n := track_attacks(track))]
    metadata = [
        (msg.type, msg)
        for track in midi.tracks
        for msg in track
        if msg.type in {"time_signature", "key_signature"}
    ]
    times = {(m.numerator, m.denominator) for k, m in metadata if k == "time_signature"}
    keys = {m.key for k, m in metadata if k == "key_signature"}
    if len(times) != 1 or len(keys) != 1:
        raise ValueError("This edition wrapper expects one meter and one key throughout the fugue.")
    num, den = times.pop()
    name = keys.pop()
    fifths = Key(name[:-1].lower() if name.endswith("m") else name).sharps
    divisions = midi.ticks_per_beat
    width = divisions * 4 * num // den
    last = max(end for notes in voices for _, end, _ in notes)
    first_width = int(pickup * divisions) or width
    boundaries = [0, *range(first_width, last + width, width)]
    bars = defaultdict(list)
    for voice, notes in enumerate(voices, 1):
        staff = 1 if voice <= (len(voices) + 1) // 2 else 2
        for start, end, pitch in notes:
            for i in range(bisect_right(boundaries, start) - 1, bisect_right(boundaries, end - 1)):
                l, r = boundaries[i], boundaries[i + 1]
                bars[i].append((max(start, l) - l, min(end, r) - l, pitch, voice, staff, start < l, end > r))
    root = ET.Element("score-partwise", version="4.0")
    child(child(root, "work"), "work-title", f"Fugue BWV {bwv}")
    ident = child(root, "identification")
    child(ident, "creator", "Kyle Rother (University of Cape Town)", type="editor")
    child(
        ident,
        "rights",
        "Kyle Rother, UCT. Open score, CC BY 4.0; LilyPond source dedicated to the public domain. Two-staff adaptation.",
    )
    child(ident, "source", "https://open.uct.ac.za/items/d2a6887b-7196-4fbe-8b56-a469bf557f93")
    child(child(child(root, "part-list"), "score-part", id="P1"), "part-name", "Piano")
    part = child(root, "part", id="P1")
    for i in range(max(bars) + 1):
        measure = child(part, "measure", number=str(i if pickup else i + 1))
        if i == 0 and pickup:
            measure.set("implicit", "yes")
        if i == 0:
            a = child(measure, "attributes")
            child(a, "divisions", divisions)
            child(child(a, "key"), "fifths", fifths)
            time = child(a, "time")
            child(time, "beats", num)
            child(time, "beat-type", den)
            child(a, "staves", 2)
            for staff, clef, line in ((1, "G", 2), (2, "F", 4)):
                c = child(a, "clef", number=str(staff))
                child(c, "sign", clef)
                child(c, "line", line)
        cursor = 0
        for l, r, pitch, voice, staff, stop, start in sorted(
            bars[i], key=lambda row: (row[3], row[0], row[2])
        ):
            if l != cursor:
                child(child(measure, "forward" if l > cursor else "backup"), "duration", abs(l - cursor))
            n = child(measure, "note")
            pitch_element(n, pitch)
            child(n, "duration", r - l)
            ties = [kind for kind, applies in (("stop", stop), ("start", start)) if applies]
            for kind in ties:
                child(n, "tie", type=kind)
            child(n, "voice", voice)
            child(n, "staff", staff)
            if ties:
                notation = child(n, "notations")
                for kind in ties:
                    child(notation, "tied", type=kind)
            cursor = r
        length = boundaries[i + 1] - boundaries[i]
        # MusicXML importers split the piano part into staff streams. Explicit silent
        # voices keep measure boundaries shared when either staff has no late attack.
        for staff in (1, 2):
            if cursor:
                child(child(measure, "backup"), "duration", cursor)
            rest = child(measure, "note", **{"print-object": "no"})
            child(rest, "rest")
            child(rest, "duration", length)
            child(rest, "voice", len(voices) + staff)
            child(rest, "staff", staff)
            cursor = length
    ET.indent(root)
    ET.ElementTree(root).write(output, encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("bwv", type=int)
    parser.add_argument("output", type=Path)
    parser.add_argument("--lilypond", default="lilypond")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        score, pickup = compile_voices(args.archive, args.bwv, args.lilypond, Path(tmp))
        wrap_midi(score, args.bwv, args.output, pickup)
