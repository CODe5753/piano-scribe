"""Grade the independent score, sensor attacks and a sensor-to-score estimate of the quarter pulse."""

import argparse
import json
import subprocess
from collections import defaultdict
from difflib import SequenceMatcher

import numpy as np
from catalogue_evaluation import check_output_pdf, gold_events
from input_stress import (
    CACHE,
    CUT_END,
    CUT_START,
    DATA,
    PACKET_STOP,
    PIECES,
    ROOT,
    mapped,
    sha,
)
from input_stress_reengrave import parts_sha
from smd import (
    Event,
    metric_counts,
    performance_events,
    pitchwise_matching,
    written_events,
)


def first_written_onset(path):
    from music21 import converter

    score = converter.parse(str(path), forceSource=True)
    return min(float(note.offset) for part in score.parts for note in part.flatten().notes
               if not note.duration.isGrace and (note.tie is None or note.tie.type == "start"))


def transformed(notes, variant):
    result = []
    for n in notes:
        a, b = float(mapped(n.onset, variant)), float(mapped(n.end, variant))
        if np.isnan(a):
            continue
        if variant in ("cut", "packet-gap") and n.onset < CUT_START < n.end:
            b = CUT_START
        if variant == "repeat" and n.onset < CUT_END <= n.end:
            b = CUT_END
        result.append(n._replace(onset=a, end=max(a + 1e-6, b)))
        if variant == "repeat" and CUT_START <= n.onset < CUT_END:
            length = CUT_END - CUT_START
            result.append(n._replace(onset=n.onset + length, end=n.end + length))
    return sorted(result)


def chord_order(events):
    """Put near-synchronous measured keys in pitch order, from each attack cluster's first key."""
    ordered = sorted(events, key=lambda n: n.onset)
    out = []
    i = 0
    while i < len(ordered):
        j = i + 1
        while j < len(ordered) and ordered[j].onset - ordered[i].onset < 0.030:
            j += 1
        out.extend(sorted(ordered[i:j], key=lambda n: n.pitch))
        i = j
    return out


def quarter_pulses(written, measured):
    """Estimate timing from monotone exact pitch runs without calling the product's score aligner."""
    written = sorted(written, key=lambda n: (n.onset, n.pitch))
    measured = chord_order(measured)
    pairs = SequenceMatcher(None, [n.pitch for n in written], [n.pitch for n in measured], autojunk=False)
    grouped = defaultdict(list)
    hits = 0
    for a, b, size in pairs.get_matching_blocks():
        if size < 4:
            continue
        for i in range(size):
            grouped[written[a + i].onset].append(measured[b + i].onset)
            hits += 1
    q, t = [], []
    for position, seconds in sorted(grouped.items()):
        time = float(np.median(seconds))
        if not t or time > t[-1]:
            q.append(position)
            t.append(time)
    beats = np.arange(np.ceil(q[0]), np.floor(q[-1]) + 1) if len(q) >= 2 else []
    raw = np.interp(beats, q, t) if len(beats) else []
    # Do not invent pulses across a large unmatched gap. The bound is in score quarters.
    good = [i for i, beat in enumerate(beats)
            if beat in grouped or q[np.searchsorted(q, beat)] - q[np.searchsorted(q, beat) - 1] <= 4]
    gaps = np.diff(np.asarray(raw)[good])
    adjacent = np.diff(np.asarray(beats)[good]) == 1
    evidence = {
        "matched_notes_in_exact_runs": hits, "written_notes": len(written), "measured_notes": len(measured),
        "quarters_with_measured_anchor": len(q), "included_quarter_pulses": len(good),
    }
    if np.any(adjacent):
        evidence["quarter_seconds_p10_p50_p90"] = np.quantile(gaps[adjacent], [0.1, 0.5, 0.9]).tolist()
    return [Event(float(raw[i]), float(raw[i]) + 0.001, 60) for i in good], evidence


def timing(reference, estimate, window):
    pairs = pitchwise_matching(reference, estimate, window)
    values = metric_counts(len(reference), len(estimate), len(pairs))
    if pairs:
        delta = np.array([estimate[j].onset - reference[i].onset for i, j in pairs]) * 1000
        values.update(median_signed_ms=round(float(np.median(delta)), 3),
                      median_absolute_ms=round(float(np.median(abs(delta))), 3),
                      p90_absolute_ms=round(float(np.quantile(abs(delta), 0.90)), 3))
    return values


def grade(label):
    rows = []
    for piece, index in PIECES.items():
        sensor_file = DATA / f"w{index}.mid"
        edition = DATA / ("g2.krn" if index == 2 else "g3.mxl")
        sensor = performance_events(sensor_file, None)
        gold = gold_events(edition, native_humdrum=index == 2)
        pulses, evidence = quarter_pulses(gold, sensor)
        for source in sorted((CACHE / label / piece).glob("*.json")):
            record = json.loads(source.read_text())
            variant = record["variant"]
            output = ROOT / record["output"]
            oracle = transformed(sensor, variant)
            pulse_oracle = transformed(pulses, variant)
            detected, printed, predicted_beats = [], [], []
            projected = {}
            pages, error, mode = 0, None, None
            if record["status"] == 0:
                report = json.loads((output / "report.json").read_text())
                pages, error = check_output_pdf(output / "score.pdf", report["pdf_pages"])
                detected = performance_events(output / "performance.mid", None)
                printed, _ = written_events(output / "score.musicxml", full_edition=True)
                predicted_beats, projected = quarter_pulses(printed, detected)
                mode = report["notation"]["mode"]
                record.update(engraving_engine=report["notation"]["engine"], model=report["acoustic_model"],
                              pages=pages, measures=report["notation"]["measures"], versions=report["versions"],
                              score_sha256=sha(output / "score.musicxml"), parts_sha256=parts_sha(output / "score.musicxml"),
                              pdf_sha256=sha(output / "score.pdf"))
                if "input_quality" in report:
                    record["product_input_quality"] = report["input_quality"]
                elif record.get("source_audio_report"):
                    audio_run = json.loads((ROOT / record["source_audio_report"]).read_text())
                    record["product_input_quality"] = audio_run["input_quality"]
                    record["audio_model_from_frozen_recording_run"] = audio_run["acoustic_model"]
                catalogue = report["notation"].get("catalogue", {})
                record["selected_edition"] = catalogue.get("source") if catalogue.get("accepted") else None
            record.update(mode=mode, pages=pages, pdf_error=error, sensor_sha256=sha(sensor_file), grade_edition_sha256=sha(edition),
                          notes_clock_adjusted=timing(oracle, detected, 0.05), notes_original_clock=timing(sensor, detected, 0.05),
                          written_pitch_and_onset=timing(gold, printed, 1 / 16),
                          performed_quarter_pulse=timing(pulse_oracle, predicted_beats, 0.07),
                          pulse_reference_alignment=evidence, pulse_output_alignment=projected)
            # The written score unit is quarters; offsets there have no millisecond interpretation.
            record["written_pitch_and_onset"] = {k: v for k, v in record["written_pitch_and_onset"].items()
                                                if not k.endswith("_ms")}
            if piece == "Chopin" and variant in ("original", "near-antiphase") and printed:
                reference_start = first_written_onset(edition)
                output_start = first_written_onset(output / "score.musicxml")
                delta = output_start - reference_start
                fixed = [n._replace(onset=n.onset + delta, end=n.end + delta) for n in printed]
                record["printed_bar_origin_control"] = {
                    "reference_first_attack_q": reference_start, "output_first_attack_q": output_start,
                    "score": metric_counts(len(gold), len(fixed), len(pitchwise_matching(gold, fixed, 1 / 16))),
                }
            if variant == "packet-gap":
                record["missing_sensor_attacks"] = [{"seconds": n.onset, "pitch": n.pitch}
                                                     for n in sensor if CUT_START <= n.onset < PACKET_STOP]
                record["detected_around_resume"] = [{"seconds": n.onset, "pitch": n.pitch}
                                                    for n in detected if PACKET_STOP - 0.075 <= n.onset < PACKET_STOP + 0.075]
                compacted = [n._replace(onset=n.onset - (PACKET_STOP - CUT_START), end=n.end - (PACKET_STOP - CUT_START))
                             if n.onset >= PACKET_STOP else n for n in oracle]
                record["deliberately_compacted_clock"] = timing(compacted, detected, 0.05)
            rows.append(record)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("labels", nargs="+")
    args = parser.parse_args()
    rows = [r for label in args.labels for r in grade(label)]
    out = ROOT / "benchmarks/input-stress-results.json"
    catalogue = json.loads((ROOT / "benchmarks/catalogue-cases.json").read_text())
    selected = [r for r in catalogue["cases"] if r["case"] in PIECES.values()]
    methods = {
        "actual_ffmpeg": subprocess.check_output(["ffmpeg", "-version"], text=True).splitlines()[0],
        "v041_source_commit": "ee3e2e600cb93b3fe7244febbebbe56e75e4aa85",
        "first_input_candidate": "38ccee289ba936d9d2c3d2b89ccc0ae33e7129c4",
        "clock_candidate": "1fa583bf53f2a742bafaa08f4ae648a9bb57fcd7",
        "final_input_candidate": "984e1ca84c7d5e1a7a00c711f538f9f6c41f6121",
        "final_notation_and_clock": "1f0d72b33093aa4330144e811a47f4b49dc04172",
        "sensor_archive": catalogue["smd_archive"], "selected_smd_and_gold_sha256": selected,
        "attack_matching": "one-to-one MIDI pitch with measured onset within 50ms; no fitted time shift",
        "written_matching": "one-to-one MIDI pitch and onset within 1/16 quarter; original edition for every condition",
        "pulse_matching": "score-sensor exact pitch runs >=4, interpolation gaps <=4 quarters, one-to-one within 70ms",
        "landmark_waveforms": "mono 8kHz; six source excerpts; normalized cross-correlation within 100ms of the analytical edit",
        "drift_source_seconds_to_output": "t * 44100 / 44320",
        "delay": "t + 1.5 seconds",
        "cut": "remove [40,44) seconds; later t -> t-4",
        "repeat": "duplicate [40,44) seconds at 44; later t -> t+4",
        "packet_gap": "drop 70 consecutive 441-sample PCM packets at 44.1kHz in [40.0,40.7) seconds; preserve original PTS and the remaining sensor clock",
    }
    pcm = {f"{p.parent.name}/{p.stem}": json.loads(p.read_text()) for p in sorted((CACHE / "model-pcm").glob("*/*.json"))}
    latest_pcm = {f"{p.parent.name}/{p.stem}": json.loads(p.read_text()) for p in sorted((CACHE / "final-pcm").glob("*/*.json"))}
    recording_clocks = {}
    for path in sorted((CACHE / "released-pcm-clocks").glob("*/*.json")):
        pair = json.loads(path.read_text())
        measured = pair["final"]
        recording_clocks[f"{path.parent.name}/{path.stem}"] = {
            "same_model_pcm_as_984e1ca": pair["identical_mono_pcm"],
            "model_pcm_sha256": measured["mono_pcm_sha256"],
            "model_samples": measured["samples"],
            "comparison_against_clean_recording": measured["recording_comparison"],
        }
    edition_audit = CACHE / "excluded-editions.json"
    out.write_text(json.dumps({"methods": methods, "mono_model_input_comparison": pcm,
                               "final_input_model_pcm_all_conditions": latest_pcm,
                               "released_recording_clocks_all_conditions": recording_clocks,
                               "removed_grading_editions": json.loads(edition_audit.read_text()) if edition_audit.exists() else {},
                               "trials": rows},
                              ensure_ascii=False, indent=2) + "\n")
    for row in rows:
        print(row["label"], row["piece"], row["variant"], row["status"],
              *[row[k]["f1"] for k in ("notes_clock_adjusted", "notes_original_clock",
                                         "written_pitch_and_onset", "performed_quarter_pulse")])


if __name__ == "__main__":
    main()
