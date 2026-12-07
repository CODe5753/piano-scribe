"""Recheck all fourteen prior real SMD recordings against the archived 0.4.1 outputs."""

import argparse
import hashlib
import inspect
import json
import os
import subprocess
import sys
import wave
from importlib.metadata import version
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory


def read(path):
    return json.loads(Path(path).read_text())


def digest(path):
    with Path(path).open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def verify(path, expected):
    if digest(path) != expected:
        raise ValueError(f"{path} differs from its published SHA-256")


def historical():
    releases = read("benchmarks/release-041-results.json")["historical_default"]
    recent = read("benchmarks/methods-results.json")["post_disclosure_041_regression"]["cases"]
    families = (
        ("catalogue", "third", releases[:5]),
        ("structure", "fourth", releases[5:9]),
        ("navigation", "fifth", releases[9:]),
        ("methods", "sixth", recent),
    )
    for name, lockbox, published in families:
        manifest = read(f"benchmarks/{name}-cases.json")
        cache = Path(".benchmark-cache") / f"{lockbox}-lockbox"
        prefix = manifest.get("file_prefix", "w")
        for case, baseline in zip(manifest["cases"], published, strict=True):
            number = case["case"]
            output = Path(baseline.get("output") or baseline["output_directory"])
            score = baseline.get("score") or baseline["strict_written"]
            yield {
                "key": baseline.get("key", f"methods-{number}"),
                "recording": case["recording"],
                "wav": cache / f"{prefix}{number}.wav",
                "wav_sha256": case["wav_sha256"],
                "sensor": cache / f"{prefix}{number}.mid",
                "sensor_sha256": case["mid_sha256"],
                "gold": cache / (baseline.get("gold_file") or case["gold_files"][0]["filename"]),
                "gold_sha256": baseline.get("gold_sha256") or case["gold_files"][0]["sha256"],
                "native": name != "catalogue",
                "midi": output / "performance.mid",
                "midi_sha256": baseline.get("midi_sha256") or baseline["performance_midi_sha256"],
                "title": output.name,
                "baseline": {k: score[k] for k in ("matched", "reference", "predicted")},
                "baseline_pages": baseline.get("pages") or baseline["pdf_pages"],
                "baseline_xml": baseline.get("xml_sha256") or baseline["score_musicxml_sha256"],
                "baseline_pdf": baseline.get("pdf_sha256") or baseline["score_pdf_sha256"],
            }


def decode(case):
    from piano_scribe.source import decode_audio

    verify(case["wav"], case["wav_sha256"])
    with TemporaryDirectory() as scratch:
        decoded = Path(scratch) / "input.wav"
        kwargs = {"quality": {}} if "quality" in inspect.signature(decode_audio).parameters else {}
        decode_audio(case["wav"], decoded, 0, None, **kwargs)
        pcm = hashlib.sha256()
        with wave.open(str(decoded), "rb") as source:
            channels, width, rate, frames = source.getparams()[:4]
            while block := source.readframes(65536):
                pcm.update(block)
    return {"source_wav_sha256": case["wav_sha256"], "pcm_sha256": pcm.hexdigest(),
            "channels": channels, "sample_width_bytes": width, "rate_hz": rate, "frames": frames}


def decoder_manifest():
    import piano_scribe.transcription

    weights = files("transkun.pretrained")
    return {
        "transcribe_py_sha256": digest(piano_scribe.transcription.__file__),
        "transkun_version": version("transkun"),
        "torch_version": version("torch"),
        "numpy_version": version("numpy"),
        "weights_sha256": digest(weights / "2.0.pt"),
        "config_sha256": digest(weights / "2.0.conf"),
        "ffmpeg": subprocess.check_output(["ffmpeg", "-version"], text=True).splitlines()[0],
        "cases": {case["key"]: decode(case) for case in historical()},
    }


def regenerate(case, old, new, root, force_wave=False):
    key = case["key"]
    fields = ("transcribe_py_sha256", "transkun_version", "torch_version", "numpy_version",
              "weights_sha256", "config_sha256")
    same_engine = all(old[f] == new[f] for f in fields)
    same_pcm = old["cases"][key] == new["cases"][key]
    archived_midi = case["midi"].is_file()
    reuse_midi = same_engine and same_pcm and archived_midi and not force_wave
    if archived_midi:
        verify(case["midi"], case["midi_sha256"])
    verify(case["gold"], case["gold_sha256"])
    verify(case["sensor"], case["sensor_sha256"])
    input_path = case["midi"] if reuse_midi else case["wav"]
    destination = root / key
    destination.mkdir(parents=True, exist_ok=True)
    output = destination / case["title"]
    if output.exists():
        raise ValueError(f"Use a fresh output directory; {output} already exists")
    log = destination / "cli.log"
    cmd = [sys.executable, "benchmarks/public_cli.py", str(input_path),
           "--title", case["title"], "-o", str(destination), "--debug"]
    with log.open("w") as stream:
        completed = subprocess.run(cmd, check=False, stdout=stream, stderr=subprocess.STDOUT)
    grade_file = destination / "grade.json"
    grading = ["uv", "run", "--offline", "benchmarks/catalogue_evaluation.py", "--save", str(grade_file)]
    if completed.returncode == 0:
        grading += ["score", str(case["gold"]), str(output)]
    else:
        grading += ["failed", str(case["gold"]), str(log)]
    grading += ["--sensor", str(case["sensor"])]
    if case["native"]:
        grading.append("--native-humdrum")
    with (destination / "grade.log").open("w") as stream:
        env = dict(os.environ)
        env.pop("PYTHONPATH", None)
        subprocess.run(grading, env=env, stdout=stream, stderr=subprocess.STDOUT, check=True)
    grade = read(grade_file)
    counts = grade["as_written"]["pitch_and_written_onset"]
    predicted = {field: counts[field] for field in ("matched", "reference", "predicted")}
    return {
        "key": key, "recording": case["recording"], "used_archived_detected_midi": reuse_midi,
        "decoded_pcm_identical": same_pcm, "transcription_engine_identical": same_engine,
        "source_wav_sha256": case["wav_sha256"], "gold_sha256": case["gold_sha256"],
        "baseline_performance_midi_sha256": case["midi_sha256"],
        "candidate_performance_midi_sha256": grade.get("performance_midi_sha256"),
        "baseline_counts": case["baseline"], "candidate_counts": predicted,
        "identical_counts": predicted == case["baseline"],
        "baseline_pdf_pages": case["baseline_pages"], "candidate_pdf_pages": grade["pdf_pages"],
        "baseline_pdf_sha256": case["baseline_pdf"], "baseline_xml_sha256": case["baseline_xml"],
        "candidate_pdf_sha256": digest(output / "score.pdf") if grade["pdf_pages"] else None,
        "candidate_xml_sha256": digest(output / "score.musicxml") if grade["pdf_pages"] else None,
        "candidate_mode": grade["mode"], "output_directory": str(output),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=("decode", "regenerate"))
    parser.add_argument("save", type=Path)
    parser.add_argument("--case", action="append", help="historical key, repeatable; default all")
    parser.add_argument("--force-wave", action="store_true", help="re-run the full waveform even if PCM is identical")
    parser.add_argument("--baseline-pcm", type=Path)
    parser.add_argument("--candidate-pcm", type=Path)
    parser.add_argument("--output", type=Path, default=Path("outputs/accuracy-v05/expanded/historical"))
    args = parser.parse_args()
    if args.task == "decode":
        record = decoder_manifest()
    else:
        if not args.baseline_pcm or not args.candidate_pcm:
            parser.error("regenerate requires both PCM verification JSON files")
        baseline_pcm, candidate_pcm = read(args.baseline_pcm), read(args.candidate_pcm)
        record = {"baseline_decoder": baseline_pcm, "candidate_decoder": candidate_pcm, "cases": []}
        for item in historical():
            if args.case and item["key"] not in args.case:
                continue
            record["cases"].append(regenerate(item, baseline_pcm, candidate_pcm, args.output, args.force_wave))
            print(item["key"], flush=True)
    args.save.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n")
