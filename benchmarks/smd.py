# /// script
# requires-python = ">=3.11,<3.12"
# dependencies = [
#   "mir-eval==0.8.2",
#   "music21==9.9.1",
#   "pretty-midi==0.2.11.post0",
#   "remotezip==0.12.3",
# ]
# ///
"""Compare Chopin excerpts with Disklavier performances and printed first editions."""

import argparse
import hashlib
import json
import subprocess
import wave
from bisect import bisect_right
from collections import defaultdict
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


class Piece(NamedTuple):
    recording: str
    audio_hash: str
    midi_hash: str
    edition: str
    edition_hash: str
    opening_quarters: int
    first_16_bars_quarters: int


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
        with urlopen(EDITIONS + piece.edition, timeout=30) as response:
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
    matches = len(pairs)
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


def written_events(path: Path) -> tuple[list[Event], dict]:
    if path.suffix == ".krn":
        # The reference windows end at bar 17. Terminate those Humdrum spines there.
        rows = path.read_text(encoding="utf-8").splitlines()
        end = next(i for i, row in enumerate(rows) if row.partition("\t")[0] == "=17")
        terminators = ["*-"] * len(rows[end].split("\t"))
        score = converter.parseData("\n".join(rows[:end + 1] + ["\t".join(terminators)]), format="humdrum")
    else:
        score = converter.parse(str(path), forceSource=True)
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


def score_prefix(written: list[Event], draft: list[Event], quarters: int) -> dict:
    written = [note for note in written if note.onset < quarters]
    draft = [note for note in draft if note.onset < quarters]
    pairs = matching(written, draft, 1 / 16)
    plain = [(written[i], draft[j]) for i, j in pairs if not written[i].tied and not draft[j].tied]
    equal_lengths = sum(abs((a.end - a.onset) - (b.end - b.onset)) < 0.00001 for a, b in plain)
    return {
        "quarters": quarters,
        "pitch_and_written_onset": metric(len(written), len(draft), pairs),
        "same_staff_among_matches": sum(written[i].staff == draft[j].staff for i, j in pairs),
        "matched_and_untied_in_both": len(plain),
        "same_written_duration_among_untied": equal_lengths,
        "edition_triplet_attacks_by_staff": [sum(n.triplet and n.staff == s for n in written) for s in (1, 2)],
        "draft_triplet_attacks_by_staff": [sum(n.triplet and n.staff == s for n in draft) for s in (1, 2)],
    }


def evaluate(piece: Piece, directory: Path, output: Path, full: bool) -> dict:
    until = None if full else SCORED_SECONDS
    reference = performance_events(directory / f"{piece.recording}.mid", until)
    estimate = performance_events(output / "performance.mid" if output.is_dir() else output, until)
    scored_seconds = SCORED_SECONDS
    if full:
        with wave.open(str(directory / f"{piece.recording}.wav"), "rb") as audio:
            scored_seconds = audio.getnframes() / audio.getframerate()
    scored = {}
    for name, offset_ratio in (("pitch_onset", None), ("pitch_onset_key_release", 0.2)):
        pairs = matching(reference, estimate, 0.050, offset_ratio)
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
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--piece", choices=PIECES, default="etude")
    commands = parser.add_subparsers(dest="command", required=True)
    prep = commands.add_parser("prepare", help="fetch and verify the paired reference and recording")
    prep.add_argument("directory", type=Path)
    run = commands.add_parser("evaluate", help="measure an actual piano-scribe output folder")
    run.add_argument("directory", type=Path, help="directory populated by prepare")
    run.add_argument("output", type=Path, help="score folder, or a standalone predicted MIDI to evaluate")
    run.add_argument("--full", action="store_true", help="compare all acoustic notes for a complete recording")
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.piece, args.directory)
    else:
        print(json.dumps(evaluate(PIECES[args.piece], args.directory, args.output, args.full), indent=2))
