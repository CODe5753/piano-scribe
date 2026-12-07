"""Cross-check two frozen 0.5.1 products in portable LilyPond and MuseScore Studio."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
from tempfile import mkdtemp
from xml.etree import ElementTree as ET

import mido
import pikepdf

BASE = Path("outputs/accuracy-v051/engraving")
CASES = {
    "bwv875": (BASE / "historical/bwv875/bwv875/score.musicxml",
               "8853a0601d2c614de298b3d80b7ab3fe13e588eba6a3d56545d9a3836a83b04f"),
    "maple_leaf": (BASE / "ragtime/Joplin - Maple Leaf Rag/score.musicxml",
                   "6092d4290d9b3a174911a15cf6b4dbf9972517b6309dbc52efa96533a78b2197"),
}
CACHE = Path(".benchmark-cache/lilypond-renderers")
ARCHIVES = {
    "lilypond-2.26.0-darwin-arm64.tar.gz": "18ffc454fef3753c26a015d95a3c232f89b22f052b897c046e0198740a1221be",
    "musescore-4.7.8.dmg": "9d6f24d9cdf7293a1c6e9c5486e8f281ea18c91bf6794c48bc20ded255e63207",
}
PITCH = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def sha(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def read_xml(path):
    # One instrument per test file. Read the exact written cursor, without music21
    # or any renderer. A chord's later heads can still have different durations.
    root = ET.parse(path).getroot()
    part, = root.findall("part")
    heads = []
    divisions = None
    bar = Fraction(0)
    bars = []
    for measure in part.findall("measure"):
        previous = pos = high = Fraction(0)
        for item in measure:
            if item.tag == "attributes" and item.find("divisions") is not None:
                divisions = int(item.findtext("divisions"))
            if item.tag not in {"note", "forward", "backup"}:
                continue
            tick = Fraction(item.findtext("duration", "0")) / divisions
            if item.tag == "forward":
                pos += tick
            elif item.tag == "backup":
                pos -= tick
            elif item.find("grace") is None:
                onset = previous if item.find("chord") is not None else pos
                high = max(high, onset + tick)
                if item.find("chord") is None:
                    previous, pos = onset, onset + tick
                pitch = item.find("pitch")
                if pitch is not None and item.find("tie[@type='stop']") is None:
                    midi = 12 * (int(pitch.findtext("octave")) + 1) + PITCH[pitch.findtext("step")]
                    midi += int(pitch.findtext("alter", "0"))
                    heads.append((bar + onset, midi, item.findtext("staff", "1"), item.findtext("voice", "1")))
            assert pos >= 0, (path, measure.get("number"), pos)
            high = max(high, pos)
        bars.append(high)
        bar += high
    keys = defaultdict(list)
    for onset, midi, staff, voice in heads:
        keys[(onset, midi)].append((staff, voice))
    collisions = [group for group in keys.values() if len(group) > 1]
    last = max(h[0] for h in heads)
    stats = {
        "sha256": sha(path), "measures": len(bars), "measure_length_counts_quarters": dict(Counter(map(str, bars))),
        "duration_quarters": str(bar), "last_quarter": str(last),
        "heads": len(heads), "unique_key_attacks": len(keys),
        "head_count_by_staff": dict(sorted(Counter(h[2] for h in heads).items())),
        "last_heads": [h[1:] for h in heads if h[0] == last],
        "duplicate_groups_same_staff": sum(len({s for s, _ in g}) == 1 for g in collisions),
        "duplicate_groups_multiple_staves": sum(len({s for s, _ in g}) > 1 for g in collisions),
        "grace_heads": len(root.findall(".//note/grace")),
        "tie_starts": len(root.findall(".//note/tie[@type='start']")),
        "tie_stops": len(root.findall(".//note/tie[@type='stop']")),
        "repeat_elements": len(root.findall(".//repeat")), "ending_elements": len(root.findall(".//ending")),
        "jump_marks": sum(len(root.findall(f".//{tag}")) for tag in ("segno", "coda")) +
                      sum(bool(set(sound.attrib) & {"dalsegno", "dacapo", "tocoda"}) for sound in root.iter("sound")),
    }
    return stats, [h[:3] for h in heads]


def matched_heads(reference, candidate):
    groups = defaultdict(lambda: ([], []))
    for side, events in enumerate((reference, candidate)):
        for event in events:
            onset, pitch = event[:2]
            groups[pitch][side].append(onset)
    # Non-crossing earliest feasible pair maximizes cardinality for a common
    # symmetric onset tolerance on an ordered time axis, independently per key.
    count = 0
    tolerance = Fraction(1, 16)
    for ref, pred in groups.values():
        ref.sort()
        pred.sort()
        i = j = 0
        while i < len(ref) and j < len(pred):
            distance = pred[j] - ref[i]
            if distance < -tolerance:
                j += 1
            elif distance > tolerance:
                i += 1
            else:
                count += 1
                i += 1
                j += 1
    return {"reference": len(reference), "estimated": len(candidate), "matched": count,
            "f1": 2 * count / (len(reference) + len(candidate))}


def read_midi(path, reference):
    midi = mido.MidiFile(path)
    assert midi.type in (0, 1) and midi.ticks_per_beat > 0
    tempos, tracks, events = [], [], []
    for index, track in enumerate(midi.tracks):
        tick = 0
        attacks = []
        for message in track:
            tick += message.time
            if message.type == "set_tempo":
                tempos.append({"track": index, "tick": tick, "us_per_quarter": message.tempo})
            elif message.type == "note_on" and message.velocity > 0:
                attacks.append((tick, message.note, message.channel))
                events.append((Fraction(tick, midi.ticks_per_beat), message.note))
        if attacks:
            track_events = [(Fraction(t, midi.ticks_per_beat), p) for t, p, _ in attacks]
            by_staff = {staff: matched_heads([r for r in reference if r[2] == staff], track_events)["matched"]
                        for staff in sorted({r[2] for r in reference})}
            tracks.append({"track": index, "channels": sorted({a[2] for a in attacks}), "note_ons": len(attacks),
                           "first_on_tick": attacks[0][0], "last_on_tick": attacks[-1][0], "end_tick": tick,
                           "matched_input_heads_by_staff": by_staff})
    return {"sha256": sha(path), "format": midi.type, "ticks_per_quarter": midi.ticks_per_beat,
            "tempos": tempos, "tracks_with_notes": tracks, "last_quarter": str(max(e[0] for e in events)),
            "all_written_heads": matched_heads(reference, events),
            "unique_piano_keys": matched_heads({r[:2] for r in reference}, set(events))}


def inspect_files(folder, reference):
    result = {}
    midis = [p for p in (folder / "score.mid", folder / "score.midi") if p.is_file()]
    if midis:
        midi, = midis
        result["midi"] = read_midi(midi, reference)
    pdf = folder / "score.pdf"
    if pdf.is_file():
        with pikepdf.Pdf.open(pdf) as doc:
            assert all(pikepdf.parse_content_stream(page) for page in doc.pages)
            result["pdf"] = {"pages": len(doc.pages), "sha256": sha(pdf)}
    xml = folder / "score.musicxml"
    if xml.is_file():
        details, roundtrip = read_xml(xml)
        result["exported_xml"] = {**details, "against_input": matched_heads(reference, roundtrip)}
    return result


def run(command, folder, log, env=None):
    result = subprocess.run(command, cwd=folder, env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120, check=False)
    output = result.stdout.decode(errors="replace")
    (folder / log).write_text(output)
    return result.returncode, output


def diagnostics(source, output, split, remove_grace):
    tree = ET.parse(source)
    for measure in tree.findall("./part/measure"):
        for item in list(measure):
            if remove_grace and item.tag == "note" and item.find("grace") is not None:
                measure.remove(item)
            elif split and item.findtext("staff") == "2" and item.find("voice") is not None:
                voice = item.find("voice")
                voice.text = str(int(voice.text) + 10)
    tree.write(output, encoding="utf-8", xml_declaration=True)


def lilypond(binary, source, folder, reference, mode):
    folder.mkdir()
    if "remove_grace" in mode or "separate_voices" in mode:
        diagnostic = folder / "diagnostic.musicxml"
        diagnostics(source, diagnostic, split="separate_voices" in mode, remove_grace="remove_grace" in mode)
        assert read_xml(diagnostic)[1] == reference
        source = diagnostic
    conversion, log = run([binary / "musicxml2ly", "-m", "-o", "converted.ly", source], folder, "conversion.log")
    result = {"conversion_status": conversion, "conversion_warnings": log.count("warning:"),
              "negative_skip_warnings": log.count("Negative skip"), "input_xml_sha256": sha(source)}
    if conversion:
        result["conversion_error"] = log.strip().splitlines()[-1]
        return result
    ly = folder / "converted.ly"
    if "round_tempo" in mode:
        # Only the MIDI transport metronome. The input MusicXML remains unchanged
        # for round_tempo, and the written onset unit never depends on BPM.
        text, edits = re.subn(r"(\\tempo\s+4\s*=\s*)\d+\.\d+", r"\g<1>120", ly.read_text())
        assert edits == 1, edits
        ly.write_text(text)
    engraving, log = run([binary / "lilypond", "-dno-point-and-click", "-o", "score", "converted.ly"],
                         folder, "engraving.log")
    errors = [s.strip() for s in log.splitlines() if "error:" in s or "numerical-overflow" in s]
    result.update({"engraving_status": engraving, "engraving_warnings": log.count("warning:"),
                   "errors": errors, **inspect_files(folder, reference)})
    return result


def musescore(binary, source, folder, reference, force):
    folder.mkdir()
    profile = folder / "profile"
    temp = folder / "tmp"
    profile.mkdir()
    temp.mkdir()
    # On macOS the official bundle supplies Cocoa, and Qt uses CoreFoundation
    # for its writable directories. Keep preferences, logs and helpers local.
    env = dict(os.environ, CFFIXED_USER_HOME=str(profile), TMPDIR=str(temp), QT_QPA_PLATFORM="cocoa",
               XDG_CONFIG_HOME=str(profile), XDG_DATA_HOME=str(profile), XDG_CACHE_HOME=str(profile))
    job = folder / "job.json"
    job.write_text(json.dumps([{"in": str(source), "out": [str(folder / ("score" + extension))
                                                              for extension in (".mid", ".pdf", ".musicxml")]}]))
    command = [binary, "-j", job] if not force else [binary, "-f", "-j", job]
    status, _ = run(command, folder, "console.log", env)
    logs = list(profile.glob("**/MuseScore_*.log"))
    if not logs:
        raise RuntimeError(f"MuseScore wrote no application log in {profile}")
    text = logs[-1].read_text()
    version = re.search(r"Started MuseScore Studio (.*) ===", text).group(1)
    errors = sorted({re.sub(r"<.*?>", "", x).split(", path:")[0] for x in re.findall(
        r"<b>(?:Incomplete measure|Element outside measure)</b>[^\n]+", text)})
    return {"exit_status": status, "version": version, "import_errors": errors, **inspect_files(folder, reference)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--output", type=Path, help="JSON report (default: print to stdout)")
    parser.add_argument("--bach", type=Path, default=CASES["bwv875"][0])
    parser.add_argument("--maple", type=Path, default=CASES["maple_leaf"][0])
    args = parser.parse_args()
    cache = args.cache.resolve()
    for name, digest in ARCHIVES.items():
        assert sha(cache / name) == digest, name
    lily = cache / "lilypond-2.26.0/bin"
    muse = cache / "muse-mount/MuseScore 4.app/Contents/MacOS/mscore"
    report = {"frozen_product": "34808f3dfbb1b2aa9f8592b6e8b18c13e71ebdda", "archives_sha256": ARCHIVES,
              "lilypond_version": subprocess.check_output([lily / "lilypond", "--version"], text=True).splitlines()[0],
              "cases": {}}
    # No stale score from an earlier successful run can mask a failed export.
    # Retain per-engine logs and binary products for manual inspection.
    fresh = Path(mkdtemp(dir=cache, prefix="verify-"))
    print(f"Renderer logs and native exports: {fresh}", file=sys.stderr)
    for name, source in (("bwv875", args.bach), ("maple_leaf", args.maple)):
        source = source.resolve()
        assert sha(source) == CASES[name][1], source
        raw, heads = read_xml(source)
        folder = fresh / name
        folder.mkdir()
        modes = ["original", "round_tempo", "separate_voices_and_round_tempo"]
        if name == "bwv875":
            modes.extend(["remove_grace_and_round_tempo", "separate_voices_remove_grace_and_round_tempo"])
        data = {"input": raw, "lilypond": {m: lilypond(lily, source, folder / ("lily-" + m), heads, m)
                                            for m in modes},
                "musescore": {"standard": musescore(muse, source, folder / "muse-standard", heads, False)}}
        if data["musescore"]["standard"]["exit_status"]:
            data["musescore"]["forced"] = musescore(muse, source, folder / "muse-forced", heads, True)
        split_xml = folder / "lily-separate_voices_and_round_tempo/diagnostic.musicxml"
        data["musescore"]["separate_voices"] = musescore(muse, split_xml, folder / "muse-split", heads, False)
        report["cases"][name] = data
    payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(payload)
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
