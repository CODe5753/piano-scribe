"""Re-engrave only the 14 previously disclosed SMD performances, then grade their primary PDFs."""

import argparse
import json
import os
import subprocess
import sys
from collections import Counter
from hashlib import file_digest
from pathlib import Path

GROUPS = (("catalogue", "third", ["etude10-3", "prelude28-4", "bwv875", "beethoven17-2", "mozart265"]),
          ("structure", "fourth", ["polonaise26-1", "haydn52", "bwv888", "jeux"]),
          ("navigation", "fifth", ["nocturne48-1", "brahms10-1"]),
          ("methods", "sixth", ["prelude28-11", "beethoven13-3", "tableau39-1"]))
# Independent grading only. These exclusions are never read by the application's normal release.
# PDMX exports both the submitted score and a re-export; source identity, not its ZIP hash, controls.
RELATED = {"haydn52": ["Sapp Haydn"], "jeux": ["6323707"], "tableau39-1": ["6249454"],
           "brahms10-1": ["6348501"], "mozart265": ["5848442"],
           "nocturne48-1": ["Institut Chopin", "Fryderyk Chopin Institute"]}


def digest(file):
    with file.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def cases():
    old = {r["key"]: r for r in json.loads(Path("benchmarks/release-041-results.json").read_bytes())["historical_default"]}
    more = json.loads(Path("benchmarks/methods-results.json").read_bytes())["post_disclosure_041_regression"]["cases"]
    for group, data, keys in GROUPS:
        published = json.loads(Path(f"benchmarks/{group}-cases.json").read_bytes())["cases"]
        for key, row in zip(keys, published, strict=True):
            if group == "methods":
                original = more[row["case"] - 1]
                folder = Path(original["output_directory"])
                filename = original["gold_file"]
            else:
                original = old[key]
                folder = Path(original["output"])
                filename = row["gold_files"][0]["filename"]
            gold = Path(f".benchmark-cache/{data}-lockbox") / filename
            mask = list(row["catalogue_mask"]) + [item["sha256"] for item in row["gold_files"]]
            yield key, folder, gold, row.get("native_humdrum", group in {"navigation", "structure"}), mask


def exclude(entry, key, masked):
    identities = " ".join(str(entry.get(field, "")) for field in ("collection", "credit", "page", "original_source"))
    return entry["sha256"] in masked or any(mark in identities for mark in RELATED.get(key, []))


def child(args):
    from piano_scribe import catalogue, cli

    (key, folder, _, _, mask), = (case for case in cases() if case[0] == args.key)
    if args.mask:
        raw = catalogue.catalogue_entries
        catalogue.catalogue_entries = lambda: [entry for entry in raw() if not exclude(entry, key, mask)]
    return cli.main([str(folder / "performance.mid"), "--title", key, "-o", str(args.output)])


def run(args):
    args.output.mkdir(exist_ok=True, parents=True)
    for key, *_ in cases():
        if args.keys and key not in args.keys:
            continue
        cmd = [str(args.python), __file__, "child", key, str(args.output)]
        if args.mask:
            cmd.append("--mask")
        target = args.output / key
        if not (target / "score.pdf").is_file():
            with (args.output / f"{key}.log").open("w") as log:
                subprocess.run(cmd, env=dict(os.environ, PYTHONPATH=str(args.source.resolve()), OMP_NUM_THREADS="1"),
                               stdout=log, stderr=log, check=True)
        print(key, target, flush=True)


def grade(args):
    from catalogue_evaluation import gold_events, verify_pdf
    from smd import performance_events, pitchwise_matching, written_events

    results = []
    sensors = {}
    for group, data, keys in GROUPS:
        manifest = json.loads(Path(f"benchmarks/{group}-cases.json").read_bytes())
        prefix = manifest.get("file_prefix", "w")
        sensors.update({key: Path(f".benchmark-cache/{data}-lockbox/{prefix}{i}.mid") for i, key in enumerate(keys, 1)})
    for key, origin, gold, native, mask in cases():
        target = origin if args.published else args.output / key
        if not (target / "score.pdf").is_file():
            raise FileNotFoundError(target / "score.pdf")
        heard = target / "performance.mid"
        if digest(heard) != digest(origin / "performance.mid"):
            raise ValueError(f"The transcribed MIDI differs for {key}")
        reference = gold_events(gold, native_humdrum=native)
        predicted = written_events(target / "score.musicxml", full_edition=True)[0]
        matched = pitchwise_matching(reference, predicted, 1 / 16)
        hits = len(matched)
        scored_ends = len(pitchwise_matching(reference, predicted, 1 / 16, 0.20))
        same_staff = sum(reference[i].staff == predicted[j].staff for i, j in matched)
        actual = performance_events(heard, until=None)
        sensor = performance_events(sensors[key], until=None)
        physical = {}
        for label, ratio in (("onset", None), ("onset_and_key_release", 0.20)):
            pairs = len(pitchwise_matching(sensor, actual, 0.05, ratio))
            physical[label] = {"reference": len(sensor), "predicted": len(actual), "matched": pairs,
                               "f1": 2 * pairs / (len(sensor) + len(actual))}
        report = json.loads((target / "report.json").read_bytes())["notation"]
        retrieval = report.get("catalogue", {})
        source = retrieval.get("source", {})
        results.append({"key": key, "matched": hits, "predicted": len(predicted), "reference": len(reference),
                        "f1": 2 * hits / (len(reference) + len(predicted)), "pages": verify_pdf(target / "score.pdf"),
                        "written_end_matched": scored_ends, "written_end_f1": 2 * scored_ends / (len(reference) + len(predicted)),
                        "same_staff_among_matches": same_staff, "acoustic_vs_sensor": physical,
                        "midi_sha256": digest(heard), "gold_sha256": digest(gold), "output": str(target),
                        "event_keys": len(Counter((n.pitch, n.onset) for n in predicted)),
                        "xml_sha256": digest(target / "score.musicxml"), "pdf_sha256": digest(target / "score.pdf"),
                        "mode": report["mode"], "candidates": retrieval.get("candidates"), "index": retrieval.get("editions"),
                        "chord_clock": retrieval.get("chord_clock"), "source": source,
                        "related_edition": bool(source and exclude(source, key, mask))})
    args.save.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n")


def controls(args):
    import numpy as np
    from duet.midi import read_performance_midi

    from piano_scribe.catalogue import (
        DEFAULT_CACHE,
        _cached_score,
        catalogue_entries,
        performance_candidates,
    )
    from piano_scribe.reference import read_edition, read_guide
    from piano_scribe.reference_chords import align_chords

    result = {}
    original = [e for e in catalogue_entries() if not e.get("catalogue_extension")]
    for key, folder, *_ in cases():
        if key not in {"prelude28-11", "nocturne48-1"}:
            continue
        data = read_performance_midi(folder / "performance.mid")
        (_, candidate), = performance_candidates(data, original)
        guide = read_guide(read_edition(_cached_score(candidate, DEFAULT_CACHE)))
        pitches, seconds = data["ref_pitch"], data["ref_onset"]
        size = len(pitches)
        order = np.argsort(seconds)
        lo, hi = size // 4, size // 2
        order[lo:hi] = order[lo:hi][::-1].copy()
        keep = (seconds < seconds.max() * 0.42) | (seconds > seconds.max() * 0.49)
        early = seconds < seconds.max() * 0.88
        trials = {"original": (pitches, seconds), "slower_15_percent": (pitches, seconds * 1.15),
                  "omit_middle": (pitches[keep], seconds[keep]), "omit_end": (pitches[early], seconds[early]),
                  "reverse_quarter": (pitches[order], np.sort(seconds)), "cyclic_shift": (np.roll(pitches, size // 3), seconds)}
        result[key] = {label: align_chords({"ref_pitch": p, "ref_onset": t}, guide)[1]
                       for label, (p, t) in trials.items()}
    args.save.write_text(json.dumps(result, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    child_args = modes.add_parser("child")
    child_args.add_argument("key")
    child_args.add_argument("output", type=Path)
    child_args.add_argument("--mask", action="store_true")
    run_args = modes.add_parser("run")
    run_args.add_argument("source", type=Path)
    run_args.add_argument("output", type=Path)
    run_args.add_argument("--python", type=Path, default=Path(sys.executable))
    run_args.add_argument("--mask", action="store_true")
    run_args.add_argument("--keys", nargs="*")
    grading = modes.add_parser("grade")
    grading.add_argument("output", type=Path)
    grading.add_argument("save", type=Path)
    grading.add_argument("--published", action="store_true", help="Grade the frozen 0.4.1 original PDF paths.")
    counterfactuals = modes.add_parser("controls")
    counterfactuals.add_argument("save", type=Path)
    args = parser.parse_args()
    if args.mode == "child":
        return child(args)
    if args.mode == "run":
        return run(args)
    if args.mode == "controls":
        return controls(args)
    return grade(args)


if __name__ == "__main__":
    raise SystemExit(main())
