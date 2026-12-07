"""Run a frozen product source on anonymous audio and independently grade the exported PDFs."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path


def run_case(case, mode, args, environment, mask):
    number = case["case"]
    base = args.cache / f"c{number}"
    title = f"Case {number}"
    target = args.output / mode / title
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        raise ValueError(f"Use a fresh output directory; {target} already exists")
    report_dir = args.output / "grades" / mode
    report_dir.mkdir(parents=True, exist_ok=True)
    log = report_dir / f"case-{number}.log"
    midi = args.output / "default" / title / "performance.mid"
    waveform = base / "input.wav"
    if mode == "default":
        cmd = ["benchmarks/public_cli.py", str(waveform)]
    elif mode == "blind":
        cmd = ["-m", "piano_scribe.cli", str(midi), "--no-reference"]
    else:
        source = waveform if mode == "masked-wave" else midi
        mask_file = report_dir / f"case-{number}-excluded.json"
        mask_file.write_text(json.dumps(mask, indent=2) + "\n")
        cmd = ["benchmarks/masked_catalogue.py", str(mask_file), str(source)]
    cmd += ["--title", title, "-o", str(target.parent), "--debug"]
    with log.open("w") as stream:
        status = subprocess.run([sys.executable, *cmd], env=environment, stdout=stream, stderr=subprocess.STDOUT,
                                check=False)
    grade = report_dir / f"case-{number}.json"
    grading = ["uv", "run", "benchmarks/expanded_audio_grade.py", str(base), str(target), str(log),
               str(case["seconds"]), "--save", str(grade)]
    subprocess.run(grading, check=True)
    if mode in {"masked", "masked-wave"}:
        measured = json.loads(grade.read_text())
        visible = {q["sha256"] for q in measured.get("shortlist", [])}
        if selected := measured.get("edition"):
            visible.add(selected["sha256"])
        if set(mask) & visible:
            raise ValueError(f"{title}: a masked edition reached the final shortlist")
    print(f"{title}, {mode}: CLI exit {status.returncode}, grade {grade}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="src directory of the product checkout")
    parser.add_argument("output", type=Path, help="new output directory to keep this version separate")
    parser.add_argument("--cache", type=Path, default=Path(".benchmark-cache/expanded-audio"))
    parser.add_argument("--manifest", type=Path, default=Path("benchmarks/expanded-audio-assets.json"))
    parser.add_argument("--mode", choices=["all", "default", "masked", "blind", "masked-wave"], default="all")
    parser.add_argument("--case", type=int, action="append")
    parser.add_argument("--lineages", type=Path, default=Path("benchmarks/expanded-audio-index.json"),
                        help="audited expanded index and exclusion lists for these exact snapshots")
    args = parser.parse_args()
    env = dict(os.environ, PYTHONPATH=str(args.source.resolve()), OMP_NUM_THREADS="2",
               OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="2")
    loaded = subprocess.check_output([sys.executable, "-c", "import piano_scribe; print(piano_scribe.__file__)"],
                                     env=env, text=True).strip()
    if not Path(loaded).is_relative_to(args.source.resolve()):
        parser.error(f"The selected Python loaded a different product package: {loaded}")
    cases = json.loads(args.manifest.read_text())["cases"]
    modes = ("default", "masked", "blind", "masked-wave") if args.mode == "all" else [args.mode]
    use_candidate_masks = False
    if any(m in {"masked", "masked-wave"} for m in modes):
        index = json.loads(args.lineages.read_text())
        inspect_index = ("import hashlib; from piano_scribe.catalogue import catalogue_entries; "
                         "print(hashlib.sha256(chr(10).join(sorted(x['sha256'] for x in catalogue_entries()))"
                         ".encode()).hexdigest())")
        fingerprint = subprocess.check_output([sys.executable, "-c", inspect_index], env=env, text=True).strip()
        if fingerprint == index["candidate_entry_multiset_sha256"]:
            use_candidate_masks = True
        elif fingerprint != index["baseline_entry_multiset_sha256"]:
            parser.error("This catalogue version requires its own same-edition ancestry audit.")
    for current_mode in modes:
        for item in cases:
            if args.case and item["case"] not in args.case:
                continue
            if current_mode == "masked-wave" and not use_candidate_masks and not item["additional_masked_wave"]:
                continue
            mask = index["cases"][item["case"] - 1]["all_excluded_sha256"] if use_candidate_masks else item["catalogue_mask"]
            run_case(item, current_mode, args, env, mask)
