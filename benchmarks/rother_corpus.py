"""Build and verify a compact collection of the 48 Rother/UCT engraved fugues."""

import argparse
import hashlib
import io
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from edition_piano import compile_voices, track_attacks, wrap_midi
from music21 import converter

from piano_scribe.reference import read_guide

SOURCES = {
    1: (
        "2e57f26c-ff7b-4900-a360-b3974ce7a134",
        "944dc725ee7c6e7fa48431b1f1f5c004a1535c956b9fa56295b055636d9c5542",
    ),
    2: (
        "30a7b504-7756-4cc9-b10f-ef4a5b2f4409",
        "5999eddb324ab7aa913dea858994ee1f29a9c63042926b2548010335d9b78829",
    ),
}
CONTAINER = b'<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="score.musicxml" media-type="application/vnd.recordare.musicxml+xml"/></rootfiles></container>'


def member(zipped, path, data):
    item = ZipInfo(path, (1980, 1, 1, 0, 0, 0))
    item.compress_type = ZIP_DEFLATED
    item.external_attr = 0o100644 << 16
    zipped.writestr(item, data)


def build_one(job):
    bwv, archive, lilypond = job
    with TemporaryDirectory() as work:
        work = Path(work)
        midi, pickup = compile_voices(archive, bwv, lilypond, work)
        path = work / "score.musicxml"
        wrap_midi(midi, bwv, path, pickup)
        ticks = midi.ticks_per_beat
        expected = Counter(
            (start, pitch) for track in midi.tracks for start, _, pitch in track_attacks(track)
        )
        guide = read_guide(converter.parse(str(path), forceSource=True))
        got = Counter(
            (round(float(start) * ticks), int(pitch)) for start, pitch in zip(guide.onsets, guide.pitches)
        )
        if got != expected:
            raise ValueError(
                f"BWV {bwv}: MIDI and MusicXML differ in {(expected - got).total()} missing and {(got - expected).total()} extra pitch/start pairs"
            )
        stream = io.BytesIO()
        with ZipFile(stream, "w") as zipped:
            member(zipped, "META-INF/container.xml", CONTAINER)
            member(zipped, "score.musicxml", path.read_bytes())
    data = stream.getvalue()
    book = 1 if bwv < 870 else 2
    number = (bwv - 846) % 24 + 1
    uid, _ = SOURCES[book]
    info = {
        "bwv": bwv,
        "book": book,
        "number": number,
        "member": f"bwv{bwv:04d}.mxl",
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "notes": expected.total(),
        "source_url": f"https://open.uct.ac.za/server/api/core/bitstreams/{uid}/content",
    }
    return info, data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("book_1", type=Path)
    parser.add_argument("book_2", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--lilypond", default="lilypond")
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    for index, path in enumerate((args.book_1, args.book_2), 1):
        if hashlib.sha256(path.read_bytes()).hexdigest() != SOURCES[index][1]:
            raise ValueError(f"Original score archive {index} differs from the pinned UCT release.")
    jobs = [(bwv, args.book_1 if bwv < 870 else args.book_2, args.lilypond) for bwv in range(846, 894)]
    args.output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.output) as work, ProcessPoolExecutor(args.workers) as executor:
        work = Path(work)
        entries = []
        with ZipFile(work / "rother-wtc.zip", "w") as archive:
            for record, data in executor.map(build_one, jobs):
                member(archive, record["member"], data)
                entries.append(record)
        (work / "rother-wtc.json").write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n")
        for file in work.iterdir():
            file.replace(args.output / file.name)


if __name__ == "__main__":
    main()
