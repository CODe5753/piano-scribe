# /// script
# requires-python = ">=3.11,<3.12"
# dependencies = [
#   "mir-eval==0.8.2",
#   "music21==9.9.1",
#   "pretty-midi==0.2.11.post0",
#   "remotezip==0.12.3",
# ]
# ///
"""Compare a Disklavier transcription with the keys played and a published score."""

import argparse
import hashlib
import json
import subprocess
import wave
from bisect import bisect_right
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NamedTuple
from urllib.request import urlopen

import mir_eval
import numpy as np
import pretty_midi
from music21 import chord, converter, key, meter, stream
from remotezip import RemoteZip

ARCHIVE = "https://zenodo.org/api/records/24585449/files/SMD-piano_v2-1.zip/content"
EDITIONS = (
    "https://raw.githubusercontent.com/pl-wnifc/humdrum-chopin-first-editions/"
    "95dfb105c1669c72d10b04088566154f12d3dc1c/kern/"
)
SCORED_SECONDS = 30.0
CLIP_SECONDS = 31

# Physical 1-based Humdrum line, field, token. Verovio maps each to an MEI <space>.
RHYTHMIC_SPACERS = {
    "066-1-Sam.krn": [(1111, 3, "2."), (1271, 3, "2."), (1523, 3, "2.")],
    "029-1a-Sm.krn": [(1098, 1, "4"), (1105, 1, "2")],
}


class Piece(NamedTuple):
    recording: str
    audio_hash: str
    midi_hash: str
    edition: str
    edition_hash: str
    opening_quarters: float
    first_16_bars_quarters: float
    edition_url: str = ""


PIECES = {
    "etude": Piece(
        "Chopin_Op010-04_007_20100611-SMD",
        "d721f66f9a7523153b7da1c71a63b2375ef77e9ece4621c9522f9c3d6520b846",
        "cd88c064f05f19d1adbf9e29ef71ad8ecf3b1e067970f1673c8aa69933d59e44",
        "010-1b-Sm-004.krn",
        "d3ddbe6211ba4a21cafeedd5752f6c7bd703a81728e2816d9ae4b741b5a2a574",
        9,  # Pickup and first two full bars
        65,  # Pickup and sixteen full bars in 4/4
    ),
    "impromptu": Piece(
        "Chopin_Op066_006_20100611-SMD",
        "ee8daf3dd636b8902e9c2c0f74d57e0700710bfa20d3cb673486a310406d3b29",
        "3aded3e1d79385f8bf871f5510b22afe3a5c2c009a0bb72bb4903504ead54677",
        "066-1-Sam.krn",
        "e971423128e4c0474b1176a1c927010dccb4bc0cd84b0f91846807f2ad9c663b",
        28,  # Bars 1–7, including three bars of four-against-three
        64,  # Sixteen full bars in 2/2
    ),
    "bach-fugue": Piece(
        "Bach_BWV871-02_002_20090916-SMD",
        "8a2b3956e2c127d5e5bcf19559087d8bc11f3004f374ce145453f2873ef898d7",
        "6f096cb77f3362bac1b561462401f922b038cc9461b467aad8684ba230c5bafa",
        "bach.mxl",
        "20ee4f899e23e05025629fb49a96043c16b9e17ef2f2912a5de4c91c27172a53",
        63.5, 63.5,  # First strike follows a half-quarter rest.
        "https://noctavepiano.com/bibliotheque-libre/bach-das-wohltemperierte-clavier-ii-fuga-bwv-871/"
        "bach-das-wohltemperierte-clavier-ii-fuga-bwv-871.mxl",
    ),
    "beethoven-finale": Piece(
        "Beethoven_Op031No2-03_002_20090916-SMD",
        "f292a40d6303e8731189156a29dfa04b3ac5ea1d5c6e8661520cbc2854033633",
        "68a3661bade947d4d5c42798bac73650f8b45d9cb4a4afdf48a3a567f9d3e525",
        "beethoven.musicxml",
        "7ecbc6fb181d39ad63398e49918b662ad83e40dce141dec4d55134db215ad9cd",
        24.75, 24.75,  # Three sixteenths of pickup followed by sixteen 3/8 bars.
        "https://raw.githubusercontent.com/fosfrancesco/asap-dataset/"
        "afc815c75c42e83a79c03feb6da8a35e77d4c6b8/Beethoven/Piano_Sonatas/17-3/xml_score.musicxml",
    ),
    "chopin-prelude": Piece(
        "Chopin_Op028-03_003_20100611-SMD",
        "67b9151286d65871a9d4bd8c23b10d1de58f5ec69c63585b8a9b1270c363b1a7",
        "27a75de239273054c2ffe0a24a45e5eeb37d030517b5e3dec0b748ee674dbfa1",
        "028-1-BH-003.krn",
        "874c0e65209239b258340aa8a6899b49ddc3beda2b17cf67421a17b7feffe4e8",
        64, 64,
    ),
    "chopin-impromptu-1": Piece(
        "Chopin_Op029_004_20100611-SMD",
        "7909fea507f246d7f6a32268b9b34b744ff2a814a6c9ab6c7ad4b68b2f347982",
        "9848c498c2d936c03a362dabf97bfec77be48674e1c311881729f49963b334d2",
        "029-1a-Sm.krn",
        "d44535e7a61267787233c804514c98eac1a9259e639a131c8f8a4319e740aba8",
        64, 64,
    ),
    "bach-five-voice-fugue": Piece(
        "Bach_BWV849-02_001_20090916-SMD",
        "3db2dada28209a22b9029f76654666d0f392468c6957f3d946a322e0ea239133",
        "d133d32d9aa1205d5b1b48ad129b74e226c7df06fb2d9d7720bd66db4fd3d971",
        "bach-bwv849.mxl",
        "f836f7f8e7475b0436463b1faccbbf844ea29b9cb4837415e7d1119aaf1eab5f",
        64, 64,
        "https://noctavepiano.com/bibliotheque-libre/bach-das-wohltemperierte-clavier-i-fuga-iv-bwv-849/"
        "bach-das-wohltemperierte-clavier-i-fuga-iv-bwv-849.mxl",
    ),
}


class Event(NamedTuple):
    onset: float
    end: float
    pitch: int
    staff: int = 0
    triplet: bool = False
    tied: bool = False


def cached(path: Path, digest: str) -> bool:
    if not path.exists():
        return False
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest() == digest


def save_checked(path: Path, data: bytes, digest: str) -> None:
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"{path.name} checksum differs from the pinned release")
    with TemporaryDirectory(dir=path.parent) as temporary:
        staged = Path(temporary) / path.name
        staged.write_bytes(data)
        staged.replace(path)


def prepare(name: str, directory: Path) -> None:
    piece = PIECES[name]
    directory.mkdir(parents=True, exist_ok=True)
    members = {
        f"wav_44100_stereo/{piece.recording}.wav": piece.audio_hash,
        f"midi/{piece.recording}.mid": piece.midi_hash,
    }
    missing = {
        member: digest for member, digest in members.items()
        if not cached(directory / Path(member).name, digest)
    }
    if missing:
        with RemoteZip(ARCHIVE, timeout=90) as archive:
            for member, digest in missing.items():
                save_checked(directory / Path(member).name, archive.read(member), digest)
    edition = directory / piece.edition
    if not cached(edition, piece.edition_hash):
        with urlopen(piece.edition_url or EDITIONS + piece.edition, timeout=30) as response:
            save_checked(edition, response.read(), piece.edition_hash)
    clip = directory / f"{name}-opening.wav"
    with TemporaryDirectory(dir=directory) as temporary:
        staged = Path(temporary) / clip.name
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(directory / f"{piece.recording}.wav"),
            "-t", str(CLIP_SECONDS), "-map_metadata", "-1", "-ac", "1", "-ar", "44100",
            "-c:a", "pcm_s16le", str(staged),
        ], check=True)
        staged.replace(clip)
    print(clip)


def performance_events(midi_path: Path, until: float | None = SCORED_SECONDS) -> list[Event]:
    performance = pretty_midi.PrettyMIDI(str(midi_path))
    return sorted(
        Event(float(note.start), float(note.end), int(note.pitch))
        for track in performance.instruments if not track.is_drum
        for note in track.notes if until is None or note.start < until
    )


def matching(reference, estimate, onset_tolerance, offset_ratio=None):
    if not reference or not estimate:
        return []

    def inputs(notes):
        intervals = np.array([(note.onset, note.end) for note in notes])
        pitches = mir_eval.util.midi_to_hz(np.array([note.pitch for note in notes]))
        return intervals, pitches

    return mir_eval.transcription.match_notes(
        *inputs(reference), *inputs(estimate),
        pitch_tolerance=1.0, onset_tolerance=onset_tolerance,
        offset_ratio=offset_ratio, offset_min_tolerance=0.050,
    )


def metric(reference_count: int, estimate_count: int, pairs) -> dict:
    return metric_counts(reference_count, estimate_count, len(pairs))


def metric_counts(reference_count: int, estimate_count: int, matches: int) -> dict:
    return {
        "reference": reference_count,
        "predicted": estimate_count,
        "matched": matches,
        "precision": round(matches / estimate_count, 4) if estimate_count else 0.0,
        "recall": round(matches / reference_count, 4) if reference_count else 0.0,
        "f1": round(2 * matches / max(reference_count + estimate_count, 1), 4),
    }


def difficulty(notes: list[Event], seconds: float) -> dict:
    onsets = [note.onset for note in notes]
    peak = max(i + 1 - bisect_right(onsets, end - 1.0) for i, end in enumerate(onsets))
    active = simultaneous = 0
    edges = [(note.onset, 1) for note in notes] + [(note.end, -1) for note in notes]
    for _, delta in sorted(edges):  # Process key-up before key-down at the same time.
        active += delta
        simultaneous = max(active, simultaneous)
    by_pitch = defaultdict(list)
    for note in notes:
        by_pitch[note.pitch].append(note.onset)
    repeat_gaps = [b - a for starts in by_pitch.values() for a, b in pairwise(starts)]
    return {
        "attacks_per_second": round(len(notes) / seconds, 2),
        "peak_attacks_in_one_second": peak,
        "peak_simultaneously_held_keys": simultaneous,
        "shortest_same_pitch_reattack_ms": round(min(repeat_gaps) * 1000, 1),
    }


def written_events(path: Path, *, full_edition: bool = False, playback_order: bool = False) -> tuple[list[Event], dict]:
    if path.suffix == ".krn" and not full_edition:
        # The reference windows end at bar 17. Terminate those Humdrum spines there.
        rows = path.read_text(encoding="utf-8").splitlines()
        end = next(i for i, row in enumerate(rows) if row.partition("\t")[0] == "=17")
        terminators = ["*-"] * len(rows[end].split("\t"))
        score = converter.parseData("\n".join(rows[:end + 1] + ["\t".join(terminators)]), format="humdrum")
    else:
        score = converter.parse(str(path), forceSource=True)
    if playback_order:
        score = score.expandRepeats()
    events = []
    for staff_no, part in enumerate(score.parts, 1):
        for obj in part.flatten().notes:
            if obj.duration.isGrace:
                continue
            start = float(obj.offset)
            end = start + float(obj.quarterLength)
            triplet = any(t.numberNotesActual == 3 and t.numberNotesNormal == 2 for t in obj.duration.tuplets)
            members = obj.notes if isinstance(obj, chord.Chord) else (obj,)
            for member in members:
                if member.tie is not None and member.tie.type in {"stop", "continue"}:
                    continue
                events.append(Event(start, end, member.pitch.midi, staff_no, triplet, member.tie is not None))
    first = min(note.onset for note in events)
    normalized = sorted(note._replace(onset=note.onset - first, end=note.end - first) for note in events)
    top_staff = score.parts[0]
    barlines = [float(m.offset) for m in top_staff.getElementsByClass(stream.Measure) if m.offset > first]
    signature = top_staff.recurse().getElementsByClass(meter.TimeSignature).first()
    tonality = top_staff.recurse().getElementsByClass(key.KeySignature).first()
    return normalized, {
        "staves": len(score.parts),
        "meter": signature.ratioString if signature else None,
        "key_fifths": tonality.sharps if tonality is not None else None,
        "quarters_from_first_attack_to_next_barline": round(barlines[0] - first, 4) if barlines else None,
    }


def score_prefix(written: list[Event], draft: list[Event], quarters: float | None) -> dict:
    if quarters is not None:
        written = [note for note in written if note.onset < quarters]
        draft = [note for note in draft if note.onset < quarters]
    pairs = pitchwise_matching(written, draft, 1 / 16)
    plain = [(written[i], draft[j]) for i, j in pairs if not written[i].tied and not draft[j].tied]
    equal_lengths = sum(abs((a.end - a.onset) - (b.end - b.onset)) < 0.00001 for a, b in plain)
    return {
        "quarters": quarters,
        "pitch_and_written_onset": metric(len(written), len(draft), pairs),
        "edition_vs_draft_pitch_ceiling": pitch_ceiling(written, draft),
        "same_staff_among_matches": sum(written[i].staff == draft[j].staff for i, j in pairs),
        "matched_and_untied_in_both": len(plain),
        "same_written_duration_among_untied": equal_lengths,
        "edition_triplet_attacks_by_staff": [sum(n.triplet and n.staff == s for n in written) for s in (1, 2)],
        "draft_triplet_attacks_by_staff": [sum(n.triplet and n.staff == s for n in draft) for s in (1, 2)],
    }


def pitchwise_matching(reference, estimate, onset_tolerance, offset_ratio=None):
    # Integral MIDI pitches give disjoint components of the same mir_eval bipartite graph.
    def indices_by_pitch(notes):
        groups = defaultdict(list)
        for i, note in enumerate(notes):
            groups[note.pitch].append(i)
        return groups

    ref_groups = indices_by_pitch(reference)
    est_groups = indices_by_pitch(estimate)
    pairs = []
    for pitch in sorted(ref_groups.keys() & est_groups.keys()):
        refs, ests = ref_groups[pitch], est_groups[pitch]
        local = matching([reference[i] for i in refs], [estimate[i] for i in ests], onset_tolerance, offset_ratio)
        pairs.extend((refs[i], ests[j]) for i, j in local)
    return sorted(pairs)


def pitch_ceiling(reference, performance):
    printed = Counter(n.pitch for n in reference)
    played = Counter(n.pitch for n in performance)
    matches = (printed & played).total()
    return {
        "printed": printed.total(),
        "played": played.total(),
        "maximum_same_key_matches": matches,
        "surplus_printed": (printed - played).total(),
        "surplus_played": (played - printed).total(),
        "maximum_f1_ignoring_all_times": round(2 * matches / max(printed.total() + played.total(), 1), 6),
    }


def explicit_spacer_check(path: Path, raw: list[Event], draft: list[Event]) -> dict:
    rows = [row.split("\t") for row in path.read_text().splitlines()]
    for line, field, token in RHYTHMIC_SPACERS[path.name]:
        if rows[line - 1][field - 1] != token:
            raise ValueError(f"{path.name} line {line}, field {field} differs from the pinned rhythmic spacer.")
        rows[line - 1][field - 1] = token + "ryy"  # Silent, nonprinting rest of the encoded duration.
    with TemporaryDirectory() as temporary:
        staged = Path(temporary) / path.name
        staged.write_text("\n".join("\t".join(row) for row in rows) + "\n")
        corrected, _ = written_events(staged, full_edition=True)
    orig = Counter((n.onset, n.pitch) for n in raw)
    fixed = Counter((n.onset, n.pitch) for n in corrected)
    return {
        "historic_only_quarter_pitch": sorted((orig - fixed).elements()),
        "explicit_spacer_only_quarter_pitch": sorted((fixed - orig).elements()),
        "entire_as_written": score_prefix(corrected, draft, None),
    }


def evaluate(
    piece: Piece, directory: Path, output: Path, full: bool,
    playback: bool = False, diagnostic_scale: Fraction | None = None, check_spacers: bool = False,
) -> dict:
    until = None if full else SCORED_SECONDS
    reference = performance_events(directory / f"{piece.recording}.mid", until)
    estimate = performance_events(output / "performance.mid" if output.is_dir() else output, until)
    scored_seconds = SCORED_SECONDS
    if full:
        with wave.open(str(directory / f"{piece.recording}.wav"), "rb") as audio:
            scored_seconds = audio.getnframes() / audio.getframerate()
    scored = {}
    for name, offset_ratio in (("pitch_onset", None), ("pitch_onset_key_release", 0.2)):
        pairs = pitchwise_matching(reference, estimate, 0.050, offset_ratio)
        scored[name] = metric(len(reference), len(estimate), pairs)
    result = {
        "piece": piece.recording,
        "scored_seconds": scored_seconds,
        "difficulty": difficulty(reference, scored_seconds),
        "performance_midi": scored,
    }
    if output.is_dir():
        written, edition = written_events(directory / piece.edition)
        draft, draft_info = written_events(output / "score.musicxml")
        result["musicxml_opening"] = {
            "edition": edition,
            "draft": draft_info,
            **score_prefix(written, draft, piece.opening_quarters),
        }
        result["musicxml_first_16_full_bars"] = score_prefix(written, draft, piece.first_16_bars_quarters)
        if full:
            entire, _ = written_events(directory / piece.edition, full_edition=True)
            result["musicxml_entire_as_written"] = score_prefix(entire, draft, None)
            result["edition_vs_sensor_pitch_ceiling"] = pitch_ceiling(entire, reference)
            result["edition_vs_detected_pitch_ceiling"] = pitch_ceiling(entire, estimate)
            if playback:
                expanded, _ = written_events(directory / piece.edition, full_edition=True, playback_order=True)
                played_draft, _ = written_events(output / "score.musicxml", playback_order=True)
                result["supplementary_playback_order"] = {
                    **score_prefix(expanded, played_draft, None),
                    "edition_vs_sensor_pitch_ceiling": pitch_ceiling(expanded, reference),
                }
            if diagnostic_scale is not None:
                scale = float(diagnostic_scale)
                scaled = [n._replace(onset=n.onset * scale, end=n.end * scale) for n in draft]
                result["supplementary_fixed_output_scale"] = {
                    "draft_quarter_multiplier": str(diagnostic_scale),
                    "first_16_full_bars": score_prefix(entire, scaled, piece.first_16_bars_quarters),
                    "entire_as_written": score_prefix(entire, scaled, None),
                }
            if check_spacers:
                result["supplementary_explicit_spacers"] = explicit_spacer_check(directory / piece.edition, entire, draft)
    return result


def aggregate(paths: list[Path]) -> dict:
    reports = [json.loads(path.read_text()) for path in paths]
    pieces = [report["piece"] for report in reports]
    if len(set(pieces)) != len(pieces):
        raise ValueError("Supply one full score report per distinct recording.")
    summaries = {"recordings": pieces}
    for section in ("musicxml_first_16_full_bars", "musicxml_entire_as_written"):
        scores = [report[section]["pitch_and_written_onset"] for report in reports]
        ref = sum(s["reference"] for s in scores)
        pred = sum(s["predicted"] for s in scores)
        hits = sum(s["matched"] for s in scores)
        f1 = [2 * s["matched"] / max(s["reference"] + s["predicted"], 1) for s in scores]
        summaries[section] = {"micro": metric_counts(ref, pred, hits), "macro_f1": round(sum(f1) / len(f1), 6)}
    return summaries


def positive_ratio(value: str) -> Fraction:
    try:
        ratio = Fraction(value)
    except (ZeroDivisionError, ValueError) as error:
        raise argparse.ArgumentTypeError("expected a positive ratio, e.g. 2/3") from error
    if ratio <= 0:
        raise argparse.ArgumentTypeError("expected a positive ratio, e.g. 2/3")
    return ratio


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--piece", choices=PIECES, default="etude")
    commands = parser.add_subparsers(dest="command", required=True)
    prep = commands.add_parser("prepare", help="fetch and verify the paired reference and recording")
    prep.add_argument("directory", type=Path)
    run = commands.add_parser("evaluate", help="measure an actual piano-scribe output folder")
    run.add_argument("directory", type=Path, help="directory populated by prepare")
    run.add_argument("output", type=Path, help="score folder, or a standalone predicted MIDI to evaluate")
    run.add_argument("--full", action="store_true", help="compare all acoustic and notated attacks for a complete recording")
    run.add_argument("--playback-order", action="store_true", help="also score the entire edition and draft with repeat signs expanded")
    run.add_argument("--diagnostic-scale", type=positive_ratio, metavar="RATIO", help="also measure a fixed positive multiplier of the output score's quarter axis, e.g. 2/3")
    run.add_argument("--check-spacers", action="store_true", help="cross-check a pinned Humdrum edition with its rhythm-only tokens encoded as explicit invisible rests")
    combined = commands.add_parser("aggregate", help="pool raw counts and average per-work F1 from full score reports")
    combined.add_argument("reports", nargs="+", type=Path)
    compare = commands.add_parser("compare-scores", help="measure written notes for a recording with an edition but no sensor MIDI")
    compare.add_argument("edition", type=Path)
    compare.add_argument("draft", type=Path)
    compare.add_argument("--check-spacers", action="store_true")
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.piece, args.directory)
    elif args.command == "aggregate":
        print(json.dumps(aggregate(args.reports), indent=2))
    elif args.command == "compare-scores":
        original, _ = written_events(args.edition, full_edition=True)
        predicted, _ = written_events(args.draft, full_edition=True)
        comparison = {"musicxml_entire_as_written": score_prefix(original, predicted, None)}
        if args.check_spacers:
            if args.edition.name not in RHYTHMIC_SPACERS:
                parser.error("This edition has no registered rhythm-only spacer check.")
            comparison["supplementary_explicit_spacers"] = explicit_spacer_check(args.edition, original, predicted)
        print(json.dumps(comparison, indent=2))
    else:
        if (args.playback_order or args.diagnostic_scale is not None or args.check_spacers) and (not args.full or not args.output.is_dir()):
            parser.error("Supplementary score diagnostics require --full and an output folder containing score.musicxml")
        if args.check_spacers and PIECES[args.piece].edition not in RHYTHMIC_SPACERS:
            parser.error("This edition has no registered rhythm-only spacer check.")
        print(json.dumps(evaluate(
            PIECES[args.piece], args.directory, args.output, args.full, args.playback_order, args.diagnostic_scale, args.check_spacers,
        ), indent=2))
