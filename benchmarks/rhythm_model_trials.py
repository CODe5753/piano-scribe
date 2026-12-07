"""Grade blind models on the 11 previously published SMD cases and Chamayou's Ondine."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from collections import Counter
from itertools import pairwise
from pathlib import Path

import numpy as np
from catalogue_evaluation import gold_events, verify_pdf
from rhythm_model_clocks import performance, project_clock
from smd import Event, pitchwise_matching, written_events

MODELS = ("beat-this-small", "beat-this-final", "pm2s", "pm2s-native", "nakamura-notehmm", "midi2score")
FOLDERS = {"midi2score": "transformer-cpu", "nakamura-metrical128": "nakamura-metricalhmm128"}


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def cases(root, assets):
    snap = json.loads((root / "benchmarks/release-033-results.json").read_text())
    youtube = next(item for item in snap["youtube_field_trials"]["performances"] if "h95vM_zxe2M" in item["url"])
    yield "ondine", youtube["title"], root / youtube["output"] / "performance.mid", assets / "ondine.wav", \
        root / ".benchmark-cache/independent-editions/ravel-ondine-pdmx.musicxml", False
    groups = {"catalogue": ("third", "w"), "structure": ("fourth", "f"), "navigation": ("fifth", "w")}
    for case in snap["recordings"]:
        group, num = case["cohort"], case["case"]
        source = json.loads((root / f"benchmarks/{group}-cases.json").read_text())["cases"][num - 1]
        tag, prefix = groups[group]
        folder = root / f".benchmark-cache/{tag}-lockbox"
        yield (group + str(num), case["recording"], root / case["default"]["output"] / "performance.mid",
               folder / f"{prefix}{num}.wav", folder / source["gold_files"][0]["filename"], group != "catalogue")


def positions(events):
    return np.asarray([(n.onset, n.end, n.pitch, n.staff or 0) for n in events])


def relative_clock(physical, blind, beats):
    # Pair the k-th attack of an equally represented pitch in MIDI and the *blind* XML; ignore ambiguous pitches.
    seconds, written = [], []
    for pitch in np.intersect1d(physical[:, 2], blind[:, 2]):
        times = np.sort(physical[physical[:, 2] == pitch, 0])
        quarters = np.sort(blind[blind[:, 2] == pitch, 0])
        if len(times) == len(quarters):
            seconds.extend(times)
            written.extend(quarters)
    seconds, written = np.asarray(seconds), np.asarray(written)
    if len(seconds) < 32:
        return None
    edges = np.linspace(seconds.min(), seconds.max(), 17)
    knots = []
    for lo, hi in pairwise(edges):
        indices = (seconds >= lo) & (seconds < hi)
        if not np.any(indices):
            return None
        beat_index = np.interp(seconds[indices], beats, np.arange(len(beats)))
        knots.append((np.median(written[indices]), np.median(beat_index)))
    delta = np.diff(knots, axis=0)
    if np.any(delta <= 0):
        return None
    return np.quantile(delta[:, 1] / delta[:, 0], [0.1, 0.5, 0.9])


def clock_consensus(notes, blind, audio, symbolic):
    ratios = [relative_clock(notes, blind, beats) for beats in (audio, symbolic)]
    scale = 1
    if all(row is not None for row in ratios):
        for factor in [0.5, 2]:
            if all(np.max(np.abs(np.log2(row / factor))) < 0.25 for row in ratios):
                scale = factor
    return blind * [scale, scale, 1, 1], {"scale": scale, "audio_midi_ratio_p10_p50_p90": [
        None if row is None else np.round(row, 5).tolist() for row in ratios]}


def count_matches(gold, estimate, horizon=None):
    gold = [n for n in gold if horizon is None or n.onset < horizon]
    notes = [Event(float(s), max(float(s) + 1e-8, float(e)), int(p)) for s, e, p, _ in estimate
             if horizon is None or s < horizon]
    hits = len(pitchwise_matching(gold, notes, 1 / 16))
    return {"matched": hits, "reference": len(gold), "predicted": len(notes), "f1": 2 * hits / (len(gold) + len(notes))}


def independent_score_choice(raw, baseline, transformer, rubato_xml):
    direct = written_events(rubato_xml, full_edition=True)[0]
    rubato = positions(direct)
    agreement = count_matches(direct, transformer)
    physical = Counter(map(int, raw[:, 2]))
    choices = {"midi2score": transformer, "rubato": rubato}
    support = {}
    for model, notes in choices.items():
        pitches = Counter(map(int, notes[:, 2]))
        support[model] = 2 * (physical & pitches).total() / (physical.total() + pitches.total())
    selected = max(support, key=support.get) if agreement["f1"] >= 0.90 else "release_blind"
    return choices.get(selected, baseline), {"selected": selected, "agreement": agreement,
                                            "pitch_count_f1_vs_input": support, "rubato_xml_sha256": digest(rubato_xml)}


def evaluate(case, name, midi, wav, gold_path, native, assets, rubato_xml):
    raw = performance(midi)
    blind_dir = assets / "current-blind" / case
    blind_xml = blind_dir / "score.musicxml"
    if not blind_xml.is_file():
        from piano_scribe.notation import write_score

        blind_dir.mkdir(exist_ok=True, parents=True)
        write_score(midi, blind_xml, title="Piano")
    blind = positions(written_events(blind_xml, full_edition=True)[0])
    models = {"release_blind": blind}
    metadata = {}
    clocks = {}
    for method in (*MODELS, "nakamura-metrical128"):
        output = assets / FOLDERS.get(method, method) / f"{case}.npz"
        xml = output.with_suffix(".musicxml")
        if not output.is_file() or (method == "midi2score" and not xml.is_file()):
            metadata[method] = {"failure": "No completed output"}
            models[method] = np.empty((0, 4))
            continue
        with np.load(output) as stored:
            metadata[method] = {"seconds": round(float(stored["elapsed"]), 3)}
            if method == "midi2score":
                models[method] = positions(written_events(xml, full_edition=True)[0])
                metadata[method]["xml_sha256"] = digest(xml)
            elif "beat" in stored:
                beat = stored["beat"]
                models[method] = project_clock(raw, beat)
                clocks[method] = beat
                metadata[method].update(beats=len(beat), downbeats=len(stored["down"]))
            else:
                models[method] = stored["score"]
    if "beat-this-final" in clocks and "pm2s" in clocks:
        models["blind_clock_consensus"], consensus = clock_consensus(raw, blind, clocks["beat-this-final"], clocks["pm2s"])
    else:
        models["blind_clock_consensus"] = blind
        consensus = {"scale": 1, "reason": "Unavailable audio or symbolic beat track"}
    if rubato_xml is not None:
        models["independent_score_agreement"], metadata["independent_score_agreement"] = independent_score_choice(
            raw, blind, models["midi2score"], rubato_xml)
    # Only grading below this boundary reads the independent printed edition.
    gold = gold_events(gold_path, native_humdrum=native)
    result = {"recording": name, "midi_sha256": digest(midi), "wav_sha256": digest(wav),
              "gold_sha256": digest(gold_path), "blind_xml_sha256": digest(blind_xml),
              "last_gold_quarter": max(n.onset for n in gold), "consensus": consensus, "methods": {}}
    for method, estimate in models.items():
        stats = dict(metadata.get(method, {}))
        if len(estimate):
            stats["last_quarter"] = float(estimate[:, 0].max())
        stats["opening_4_quarters"] = count_matches(gold, estimate, 4)
        if method != "nakamura-metrical128":
            stats["opening_16_quarters"] = count_matches(gold, estimate, 16)
            stats["full"] = count_matches(gold, estimate)
        rendered = assets / "rendered" / method / f"{case}.musicxml"
        if rendered.is_file() and rendered.with_suffix(".pdf").is_file():
            events = positions(written_events(rendered, full_edition=True)[0])
            stats["exported"] = {"full": count_matches(gold, events), "xml_sha256": digest(rendered),
                                 "pdf_pages": verify_pdf(rendered.with_suffix(".pdf"))}
        result["methods"][method] = stats
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--assets", type=Path, default=Path(".benchmark-cache/rhythm-models"))
    parser.add_argument("--output", type=Path, default=Path("benchmarks/rhythm-model-results.json"))
    parser.add_argument("--run-model", choices=[*MODELS, "nakamura-metrical128"],
                        help="infer this model for the 12 performances and exit without grading")
    parser.add_argument("--python", type=Path, default=Path(sys.executable), help="interpreter for isolated inference")
    args = parser.parse_args()
    if args.run_model:
        method, assets = args.run_model, args.assets.resolve()
        environment = dict(os.environ)
        extras = [assets / "author-music21", assets / "tf-tools"] if method == "midi2score" else [assets / "tools"]
        environment["PYTHONPATH"] = os.pathsep.join(map(str, [*extras, args.root / "src"]))
        for case, _, midi, wav, _, _ in cases(args.root, assets):
            output = assets / FOLDERS.get(method, method) / f"{case}.npz"
            subprocess.run([args.python, args.root / "benchmarks/rhythm_model_clocks.py", method, midi, output,
                            "--assets", assets, "--wav", wav], check=True, env=environment)
        return
    # The output directory is selected solely by the identity of the frozen acoustic MIDI.
    rubato_outputs = {}
    manifest = args.root / ".benchmark-cache/score-research-04/cases.json"
    if manifest.is_file():
        for short, source in json.loads(manifest.read_text()).items():
            xml = args.root / f"outputs/accuracy-v034/audio-to-score/{short}/direct.musicxml"
            if xml.is_file():
                rubato_outputs[(args.root / source["midi"]).resolve()] = xml
    inputs = list(cases(args.root, args.assets))
    if rubato_outputs and not all(midi.resolve() in rubato_outputs for _, _, midi, _, _, _ in inputs):
        print("Skipping the score agreement comparison because the Rubato cohort is incomplete.", file=sys.stderr)
        rubato_outputs.clear()
    results = {case: evaluate(case, name, midi, wav, gold, native, args.assets, rubato_outputs.get(midi.resolve()))
               for case, name, midi, wav, gold, native in inputs}
    controls = [r for case, r in results.items() if case != "ondine"]
    means = {}
    for method in results["ondine"]["methods"]:
        horizon = "opening_4_quarters" if method == "nakamura-metrical128" else "full"
        rows = [r["methods"][method][horizon] for r in controls]
        means[method] = {"horizon": horizon, "macro_f1": float(np.mean([r["f1"] for r in rows])),
                         "micro_f1": 2 * sum(r["matched"] for r in rows) / sum(r["reference"] + r["predicted"] for r in rows)}
    args.output.write_text(json.dumps({"smd_11": means, "recordings": results}, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
