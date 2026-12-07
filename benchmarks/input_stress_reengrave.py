"""Replay the final notation version on the byte-verified MIDI from each real audio run."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from input_stress import CACHE, PIECES, ROOT, sha


def parts_sha(path):
    """Fingerprint only the printed music, keeping every part, measure and note."""
    parts = ElementTree.parse(path).getroot().findall("part")
    if not parts:
        raise ValueError(f"No parts in {path}")
    digest = hashlib.sha256()
    for index, part in enumerate(parts, 1):
        # music21 assigns fresh document-wide part IDs. Part order identifies the staves here.
        part.set("id", f"P{index}")
        digest.update(ElementTree.canonicalize(ElementTree.tostring(part), strip_text=True).encode())
    return digest.hexdigest()


def audit_excluded_editions(args):
    sys.path.insert(0, str(args.source.resolve()))
    from piano_scribe.catalogue import catalogue_entries, catalogue_score

    index = catalogue_entries()
    manifest = json.loads((ROOT / "benchmarks/catalogue-cases.json").read_text())["cases"]
    rows = {}
    for piece, number in PIECES.items():
        case = next(case for case in manifest if case["case"] == number)
        excluded = set(case["catalogue_mask"]) | {entry["sha256"] for entry in case["gold_files"]}
        source_markers = ("open.uct.ac.za/", "kyle rother") if piece == "Bach" else ("pl-wnifc/humdrum-chopin-first-editions",)
        eligible = []
        for entry in index:
            provenance = " ".join(str(entry.get(k, "")) for k in ("page", "url", "credit", "original_source")).lower()
            if entry["sha256"] not in excluded and not any(marker in provenance for marker in source_markers):
                eligible.append(entry)
        for record in sorted((CACHE / args.label / piece).glob("*.json")):
            info = json.loads(record.read_text())
            if info["status"] != 0:
                continue
            output = ROOT / info["output"]
            midi = output / "performance.mid"
            previous_report = json.loads((output / "report.json").read_text())
            previous = previous_report["notation"]["catalogue"]
            with TemporaryDirectory(dir=CACHE) as tmp:
                directory = Path(tmp)
                score = directory / "score.musicxml"
                details, masked = catalogue_score(midi, score, previous_report["title"], directory, entries=eligible)
                comparison = {
                    "midi_sha256": sha(midi), "excluded": sorted(excluded),
                    "excluded_source_markers": list(source_markers),
                    "catalogue_removed": len(index) - len(eligible),
                    "previous_shortlist_included_gold": any(c["sha256"] in excluded for c in previous["shortlist"]),
                    "previous_selected": previous.get("sha256") if previous.get("accepted") else None,
                    "masked_selected": masked.get("sha256") if details is not None else None,
                    "masked_shortlist": [c["sha256"] for c in masked["shortlist"]],
                }
                if details is not None:
                    comparison["default_parts_sha256"] = parts_sha(output / "score.musicxml")
                    comparison["masked_parts_sha256"] = parts_sha(score)
                rows[f"{piece}/{info['variant']}"] = comparison
            print(piece, info["variant"], comparison["masked_selected"] or "blind", flush=True)
    (CACHE / "excluded-editions.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--from-label", default="v050")
    parser.add_argument("--label", required=True)
    parser.add_argument("--audit-excluded-editions", action="store_true",
                        help="Rerun the catalogue selection after removing each scoring edition, using completed MIDIs.")
    args = parser.parse_args()
    if args.audit_excluded_editions:
        audit_excluded_editions(args)
        return
    env = dict(os.environ, PYTHONPATH=str(args.source.resolve()), OMP_NUM_THREADS="2",
               OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="2")
    out = ROOT / "outputs/accuracy-v05/stress" / args.label
    for piece in PIECES:
        record = CACHE / args.label / piece
        record.mkdir(exist_ok=True, parents=True)
        for earlier in sorted((CACHE / args.from_label / piece).glob("*.json")):
            info = json.loads(earlier.read_text())
            target = record / earlier.name
            if target.exists():
                continue
            title = f"{piece} - {info['variant']}"
            source = ROOT / info["output"]
            destination = out / title
            info.update(label=args.label, output=str(destination.relative_to(ROOT)),
                        acoustic_run=earlier.parent.parent.name)
            if info["status"] == 0:
                midi = source / "performance.mid"
                if not (destination / "report.json").exists():
                    command = [sys.executable, "-m", "piano_scribe.cli", str(midi), "--title", title, "-o", str(out)]
                    with (record / f"{earlier.stem}.log").open("w") as stream:
                        status = subprocess.run(command, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                                check=False).returncode
                else:
                    status = 0
                info["status"] = status
                info["audio_run_midi_sha256"] = sha(midi)
                info["source_audio_report"] = str((source / "report.json").relative_to(ROOT))
                if status == 0 and sha(destination / "performance.mid") != info["audio_run_midi_sha256"]:
                    raise RuntimeError(f"Measured MIDI changed during replay of {piece} {earlier.stem}")
            target.write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n")
            print(piece, earlier.stem, info["status"], flush=True)


if __name__ == "__main__":
    main()
