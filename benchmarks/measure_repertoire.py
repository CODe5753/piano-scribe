"""Grade new complete recordings against separate editions; compare only paired recordings across runs."""

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from statistics import mean

from catalogue_evaluation import gold_events, sha256
from engraved_events import engraved_events
from field_inputs import run_case
from smd import metric_counts, performance_events, pitchwise_matching

from piano_scribe.source import youtube_url


def f1(counts):
    return 2 * counts["matched"] / max(1, counts["reference"] + counts["predicted"])


def engraver_grade(result, reference):
    counts = metric_counts(len(reference), 0, 0)
    if not result["pages"]:
        return {"score": counts, "error": "no_valid_pdf"}
    try:
        engraved = engraved_events(Path(result["output"]) / "score.musicxml", playback=False)
        hits = len(pitchwise_matching(reference, engraved, 1 / 16))
        return {"score": metric_counts(len(reference), len(engraved), hits)}
    except (OSError, ValueError, KeyError, IndexError, RuntimeError) as exc:
        return {"score": counts, "error": str(exc)}


def asset(directory, value, expected=None):
    path = (directory / Path(value).expanduser()).resolve()
    digest = sha256(path)
    if expected and digest != expected:
        raise ValueError(f"Expected {expected} for {path}, received {digest}")
    return path, digest


def sensor_score(sensor, timebase, result):
    played = performance_events(sensor, None)
    raw = {"timebase": timebase, "reference_notes": len(played)}
    if "error" in result:
        return dict(raw, status="no_performance_midi")
    quality = result.get("input_quality") or {}
    zero = (quality.get("presentation_clock") or {}).get("decoded_zero_source_seconds", 0)
    offset, scale = -zero, 1.
    begin, end = 0., result.get("audio_seconds")
    if timebase == "timing_reference":
        comparison = quality.get("recording_comparison") or {}
        if comparison.get("status") not in {"consistent", "constant_offset", "rate_difference"}:
            return dict(raw, status="clock_unverified", comparison=comparison.get("status"))
        offset += comparison["offset_seconds"]
        scale += comparison["rate_difference_ppm"] / 1e6
        anchors = comparison.get("anchors", [])
        if anchors and not comparison.get("waveform_evidence"):
            begin = max(begin, anchors[0]["input_seconds"] - zero)
            end = min(end, anchors[-1]["input_seconds"] - zero)
    detected = performance_events(Path(result["output"]) / "performance.mid", None)
    aligned = [n._replace(onset=scale * n.onset + offset, end=scale * n.end + offset) for n in played]
    if end is not None:
        aligned = [n for n in aligned if begin <= n.onset < end]
        detected = [n for n in detected if begin <= n.onset < end]
    hits = len(pitchwise_matching(aligned, detected, .050))
    return dict(raw, status="measured", applied_scale=scale, applied_offset_seconds=offset,
                measured_start_seconds=begin, measured_end_seconds=end, outside_sensor_notes=len(played) - len(aligned),
                score=metric_counts(len(aligned), len(detected), hits))


def compare(a, b):
    if a["edition_sha256"] != b["edition_sha256"]:
        return {"status": "edition_changed"}
    if a["work"] != b["work"]:
        return {"status": "work_changed"}
    if (a.get("source_sha256") or a["source"]) != (b.get("source_sha256") or b["source"]):
        return {"status": "recording_changed"}
    old_pcm = ((a.get("input_quality") or {}).get("levels") or {}).get("pcm_sha256")
    new_pcm = ((b.get("input_quality") or {}).get("levels") or {}).get("pcm_sha256")
    same_pcm = (old_pcm == new_pcm) if old_pcm and new_pcm else None
    if not b.get("source_sha256") and same_pcm is not True:
        return {"status": "decoded_input_changed" if same_pcm is False else "input_unverified", "same_decoded_pcm": same_pcm}
    paired = {"status": "paired", "difference_percentage_points": 100 * (f1(b["score"]) - f1(a["score"])),
              "same_decoded_pcm": same_pcm,
              "source_verification": "file_sha256" if b.get("source_sha256") else "same_video_id_and_decoded_pcm"}
    if a.get("engraver") and b.get("engraver"):
        paired["engraver_difference_percentage_points"] = 100 * (f1(b["engraver"]["score"]) - f1(a["engraver"]["score"]))
    return paired


def paired_summary(rows, previous):
    by_work = defaultdict(list)
    for row in rows:
        if row.get("baseline_comparison", {}).get("status") == "paired":
            by_work[row["work"]].append((f1(previous[row["id"]]["score"]), f1(row["score"])))
    summary = {"works": len(by_work), "recordings": sum(map(len, by_work.values()))}
    if by_work:
        old = mean(mean(a for a, _ in pairs) for pairs in by_work.values())
        new = mean(mean(b for _, b in pairs) for pairs in by_work.values())
        summary.update(baseline_work_macro_f1=old, work_macro_f1=new, difference_percentage_points=100 * (new - old))
    return summary


def evaluate(case, directory, output, no_reference):
    ident = case["id"]
    edition, edition_sha = asset(directory, case["edition"], case.get("edition_sha256"))
    notes = gold_events(edition, native_humdrum=edition.suffix.lower() == ".krn")
    empty = metric_counts(len(notes), 0, 0)
    failure = {"id": ident, "work": case["work"], "edition_sha256": edition_sha, "score": empty, "pages": 0,
               "engraver": {"score": empty, "error": "no_valid_pdf"}}
    try:
        url = youtube_url(case["source"])
    except ValueError as exc:
        return dict(failure, source=case["source"], error=str(exc))
    try:
        source, source_sha = (url, None) if url else asset(directory, case["source"], case.get("source_sha256"))
    except OSError as exc:
        return dict(failure, source=str((directory / case["source"]).resolve()), error=str(exc))
    reference = sensor = None
    reference_sha = sensor_sha = None
    if case.get("timing_reference"):
        reference, reference_sha = asset(directory, case["timing_reference"], case.get("timing_reference_sha256"))
    if case.get("sensor"):
        sensor, sensor_sha = asset(directory, case["sensor"], case.get("sensor_sha256"))
        if case.get("sensor_clock") not in {"input", "timing_reference"}:
            raise ValueError(f"{ident}: identify the sensor's clock as input or timing_reference")
        if case["sensor_clock"] == "timing_reference" and reference is None:
            raise ValueError(f"{ident}: a timing_reference recording is required to compare that sensor")
    row = run_case(output, ident, str(source), notes, edition, score_only=False,
                   timing_reference=reference, no_reference=no_reference)
    row["engraver"] = engraver_grade(row, notes)
    selected = row.get("catalogue_source") or {}
    row.update(id=ident, work=case["work"], source_sha256=source_sha, timing_reference_sha256=reference_sha,
               selected_exact_scoring_file=selected.get("sha256") == edition_sha if selected else False)
    if sensor is not None:
        row["sensor_sha256"] = sensor_sha
        row["sensor_measurement"] = sensor_score(sensor, case["sensor_clock"], row)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", required=True, type=Path, help="bundles for this run and summary.json")
    parser.add_argument("--baseline", type=Path, help="previous summary.json for these recording IDs")
    parser.add_argument("--no-reference", action="store_true", help="measure transcription with the score catalogue disabled")
    args = parser.parse_args()
    cases = json.loads(args.manifest.read_text())["recordings"]
    ids = [c["id"] for c in cases]
    if not ids or len(ids) != len(set(ids)) or any(not re.fullmatch(r"[\w-]+", i) for i in ids):
        parser.error("Give each recording a unique, nonempty id made of letters, digits, underscores or hyphens.")
    if any(not c.get("work") for c in cases):
        parser.error("Give each recording a work name so multiple takes of a piece can receive equal work weight.")
    args.output.mkdir(parents=True, exist_ok=True)
    summary = args.output / "summary.json"
    if summary.exists():
        parser.error(f"A previous summary already exists in {args.output}; choose a new run directory.")
    previous = {}
    if args.baseline:
        previous = {r["id"]: r for r in json.loads(args.baseline.read_text())["recordings"]}
    rows = []
    by_work = defaultdict(list)
    for case in cases:
        row = evaluate(case, args.manifest.resolve().parent, args.output, args.no_reference)
        if row["id"] in previous:
            row["baseline_comparison"] = compare(previous[row["id"]], row)
        rows.append(row)
        by_work[row["work"]].append(row)
        print(f"{row['id']}  written {f1(row['score']):.2%}  Verovio {f1(row['engraver']['score']):.2%}  PDF {row['pages']}", flush=True)
    scores = [r["score"] for r in rows]
    result = {"manifest_sha256": sha256(args.manifest), "public_catalogue_enabled": not args.no_reference,
              "works": len(by_work), "recording_count": len(rows), "failures": sum("error" in r for r in rows),
              "work_macro_f1": mean(mean(f1(r["score"]) for r in group) for group in by_work.values()),
              "engraver_work_macro_f1": mean(mean(f1(r["engraver"]["score"]) for r in group) for group in by_work.values()),
              "engraver_failures": sum("error" in r["engraver"] for r in rows), "recording_macro_f1": mean(map(f1, scores)),
              "pooled": metric_counts(*(sum(s[k] for s in scores) for k in ("reference", "predicted", "matched"))),
              "recordings": rows}
    if args.baseline:
        result["same_recording_comparison"] = paired_summary(rows, previous)
    summary.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(f"{len(by_work)} works, macro F1 {result['work_macro_f1']:.2%}  {summary}")
    return int(bool(result["failures"] or result["engraver_failures"]))


if __name__ == "__main__":
    raise SystemExit(main())
