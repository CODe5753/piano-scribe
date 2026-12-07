"""Post-score audit of three recordings and the two independently engraved editions of Ondine."""

import hashlib
import json
import warnings
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from itertools import pairwise
from pathlib import Path

import numpy as np
import pretty_midi
from catalogue_evaluation import verify_pdf
from input_stress_reengrave import parts_sha
from music21 import converter, stream
from smd import (
    difficulty,
    metric_counts,
    performance_events,
    pitch_ceiling,
    pitchwise_matching,
    written_events,
)

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("Bertrand Chamayou", "Samson François", "Martha Argerich")
GOLD = ROOT / ".benchmark-cache/independent-editions/ravel-ondine-pdmx.musicxml"
EDITION = "ca2523ae124d11e4d7c8806102b1b32001f7bb78e2d4b0eef12698b6eabc3e71"
GUIDE = "b5d4c208aa1824dceeea9e223d36a27a7dac347c1eeef338d31c9fe13b3fe143"
TOLERANCE = 1 / 16


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def grade(reference, prediction):
    return metric_counts(len(reference), len(prediction), len(pitchwise_matching(reference, prediction, TOLERANCE)))


def bars(path):
    score = converter.parse(str(path), forceSource=True)
    return [(float(m.offset), m.measureNumberWithSuffix()) for m in score.parts[0].getElementsByClass(stream.Measure)]


def contents(notes):
    duplicate = Counter((n.onset, n.pitch) for n in notes)
    return {"heads": len(notes), "unique_key_onsets": len(duplicate), "heads_above_unique_key_onsets": len(notes) - len(duplicate),
            "by_staff": dict(sorted(Counter(n.staff for n in notes).items())), "last_attack_quarter": notes[-1].onset}


def unique_keys(notes):
    return sorted({(note.onset, note.pitch) for note in notes})


def clock_from_editions(guide, gold, width=9):
    """Use ordered, exact, jointly unique pitch phrases printed in both editions; no performance data."""
    a, b = (unique_keys(n) for n in (guide, gold))
    x, y = ([pitch for _, pitch in seq] for seq in (a, b))
    left, right = (Counter(tuple(seq[i:i + width]) for i in range(len(seq) - width + 1)) for seq in (x, y))
    pairs = defaultdict(set)
    for box in SequenceMatcher(None, x, y, autojunk=False).get_matching_blocks():
        for d in range(box.size - width + 1):
            i, j = box.a + d, box.b + d
            needle = tuple(x[i:i + width])
            if left[needle] == right[needle] == 1:
                pairs[a[i + width // 2][0]].add(b[j + width // 2][0])
    anchors = []
    for q, hits in sorted(pairs.items()):
        r = float(np.median(list(hits)))
        if max(hits) - min(hits) <= TOLERANCE and (not anchors or r > anchors[-1][1]):
            anchors.append((q, r))
    return np.array(anchors).T


def reproject(notes, x, y):
    # Interpolate a position difference rather than a position to preserve unit slope outside the anchors.
    times = np.array([n.onset for n in notes])
    shifts = np.interp(times, x, y - x)
    return [n._replace(onset=n.onset + delta, end=n.end + delta) for n, delta in zip(notes, shifts, strict=True)]


def register(path):
    return {"folder": str(path.relative_to(ROOT)), "midi_sha256": sha(path / "performance.mid"),
            "xml_sha256": sha(path / "score.musicxml"), "parts_sha256": parts_sha(path / "score.musicxml"),
            "pdf_sha256": sha(path / "score.pdf"), "pdf_verified_pages": verify_pdf(path / "score.pdf")}


def midi_delta(prior, current):
    attack_sets, key_sets, control_sets = [], [], []
    for folder in (prior, current):
        midi = pretty_midi.PrettyMIDI(str(folder / "performance.mid"))
        attack_sets.append(Counter((i, n.pitch, round(float(n.start), 9), n.velocity, round(float(n.end), 9))
                                   for i, track in enumerate(midi.instruments) for n in track.notes))
        key_sets.append(Counter(a[:4] for a in attack_sets[-1].elements()))
        control_sets.append(Counter((i, c.number, round(float(c.time), 9), c.value)
                                    for i, track in enumerate(midi.instruments) for c in track.control_changes))
    old, new = attack_sets
    return {"attacks_with_same_pitch_onset_velocity": (key_sets[0] & key_sets[1]).total(),
            "note_rows_with_same_pedal_independent_key_end": (old & new).total(),
            "old_and_new_cc_count": [c.total() for c in control_sets], "identical_cc": control_sets[0] == control_sets[1],
            "old_note_row_examples": list((old - new).elements())[:8], "new_note_row_examples": list((new - old).elements())[:8],
            "row_order": ["instrument", "pitch", "seconds", "velocity", "end_seconds"]}


def run():
    new_base = ROOT / "outputs/accuracy-v05/youtube"
    old_base = ROOT / "outputs/accuracy-v041/youtube"
    sample = old_base / f"{NAMES[0]} - Ravel Ondine" / "report.json"
    guide_path = Path(json.loads(sample.read_text())["notation"]["catalogue"]["file"])
    assert sha(guide_path) == GUIDE and sha(GOLD) == EDITION
    guide, gold = (written_events(path, full_edition=True)[0] for path in (guide_path, GOLD))
    guide_bars, gold_bars = bars(guide_path), bars(GOLD)
    x, y = clock_from_editions(guide, gold)
    comparisons = {"ASAP": guide}
    edition = {"score_sha256": [GUIDE, EDITION], "contents": {"ASAP": contents(guide), "PDMX": contents(gold)},
               "measure_elements": [len(guide_bars), len(gold_bars)], "unaltered": grade(gold, guide),
               "pitch_count_ceiling": pitch_ceiling(gold, guide),
               "clock_anchors": len(x), "anchor_range_asap": [x[0], x[-1]], "largest_anchor_gap_quarters": max(np.diff(x)),
               "reprojected": grade(gold, reproject(guide, x, y))}
    recorded = {}
    for artist in NAMES:
        name = f"{artist} - Ravel Ondine"
        prior = old_base / name
        new = new_base / name
        use_new = (new / "report.json").is_file()
        source = new if use_new else prior
        report = json.loads((source / "report.json").read_text())
        notes, _ = written_events(source / "score.musicxml", full_edition=True)
        comparisons[artist] = notes
        notation = report["notation"]
        cat = notation["catalogue"]
        quality = report.get("input_quality", {})
        pts = quality.get("presentation_clock", {})
        prior_files = register(prior)
        current_files = register(new) if use_new else None
        recorded[artist] = {
            "url": report["source"], "audio_seconds": report["audio_seconds"], "pdf_pages": report["pdf_pages"],
            "reported_version": report["versions"]["piano-scribe"], "pts_status": pts.get("status"),
            "pts_clock_divergence": pts.get("clock_divergence"), "stereo_handling": quality.get("stereo", {}).get("mode"),
            "current_full_audio": use_new, "files_050": current_files, "files_041": prior_files,
            "same_acoustic_midi": current_files["midi_sha256"] == prior_files["midi_sha256"] if use_new else None,
            "same_musical_parts": current_files["parts_sha256"] == prior_files["parts_sha256"] if use_new else None,
            "midi_events_041_vs_050": midi_delta(prior, new) if use_new else None,
            "detected_event_density": difficulty(performance_events(source / "performance.mid", None), report["audio_seconds"]),
            "input_notes": notation["input_notes"], "shared_key_heads": notation["shared_key_heads"],
            "grace_attacks": notation["grace_attacks"], "score_notes": notation["score_notes"], "measures": notation["measures"],
            "guide_accepted": {k: cat[k] for k in ("matched_attacks", "performance_only", "reference_only", "omitted_reference_heads",
                                                   "locally_inferred_passages", "performance_clock") if k in cat},
            "output_contents": contents(notes), "vs_guide": grade(guide, notes), "vs_gold": grade(gold, notes),
            "vs_gold_pitch_count_ceiling": pitch_ceiling(gold, notes), "vs_gold_after_edition_clock": grade(gold, reproject(notes, x, y)),
        }
    ranges = []
    edges = [0, 60, 63, 84, 183, 201, 229.5, 292.5, np.inf]
    for a, b in pairwise(edges):
        ref = [n for n in gold if a <= n.onset < b]
        ranges.append({"start": a, "stop": None if np.isinf(b) else b,
                       "raw": {k: grade(ref, [n for n in v if a <= n.onset < b]) for k, v in comparisons.items()}})
    estimation_controls = {}
    for width in (7, 11):
        mx, my = clock_from_editions(guide, gold, width)
        estimation_controls[str(width)] = {"anchor_count": len(mx),
                                          "reprojected_counts": {k: grade(gold, reproject(v, mx, my)) for k, v in comparisons.items()}}
    per_bar = []
    for k, (start, label) in enumerate(guide_bars):
        stop = guide_bars[k + 1][0] if k + 1 < len(guide_bars) else guide[-1].onset + 3
        selected = (x >= start) & (x < stop)
        shifts = (y - x)[selected]
        center = float(np.median(y[selected])) if len(shifts) else None
        target = max((i for i, (q, _) in enumerate(gold_bars) if q <= center), default=None) if center is not None else None
        reference = [n for n in gold if start <= n.onset < stop]
        strict = {key: grade(reference, [n for n in val if start <= n.onset < stop]) for key, val in comparisons.items()}
        per_bar.append({"asap_ordinal": k + 1, "asap_printed": label, "asap_start": start, "asap_stop": stop,
                        "anchor_count": len(shifts), "pdmx_median_anchor_measure": gold_bars[target][1] if target is not None else None,
                        "median_pdmx_minus_asap_quarters": round(float(np.median(shifts)), 5) if len(shifts) else None,
                        "shift_range": [round(float(min(shifts)), 5), round(float(max(shifts)), 5)] if len(shifts) else [],
                        "raw_same_absolute_quarter_window": strict})
    local_checks = []
    for start, stop, shift in [(90, 93, 0.125), (204.5, 207.5, 0.75)]:
        target = [n for n in gold if start + shift <= n.onset < stop + shift]
        original = [n for n in gold if start <= n.onset < stop]
        rows = {}
        for key, notes in comparisons.items():
            passage = [n for n in notes if start <= n.onset < stop]
            translated = [n._replace(onset=n.onset + shift, end=n.end + shift) for n in passage]
            rows[key] = {"same_absolute_time": grade(original, passage), "translated": grade(target, translated)}
        local_checks.append({"start": start, "stop": stop, "pdmx_minus_asap_quarters": shift, "grades": rows})
    oracle = {}
    for artist, subdir in [(NAMES[0], "Ondine - supplied target edition"), (NAMES[1], "François - supplied target edition")]:
        diagnostic = ROOT / "outputs/accuracy-v040/diagnostics" / subdir
        baseline = json.loads((diagnostic / "grade.json").read_text())
        assert baseline["gold_sha256"] == EDITION and sha(diagnostic / "performance.mid") == recorded[artist]["files_041"]["midi_sha256"]
        oracle[artist] = {"release": "0.4.0", "files": register(diagnostic), "mode": baseline["mode"],
                          "same_midi_as_041": True, "regraded_with_target": grade(gold, written_events(diagnostic / "score.musicxml", full_edition=True)[0])}
    return {"raw_unit": "quarter from first regular note; same MIDI pitch and onset within 1/16, one-to-one; ties continued and grace attacks excluded",
            "diagnostic_clock": "from both printed editions only, exact and globally unique 9-pitch sequence centers in monotone matching blocks; linear interpolation of their shifts",
            "editions": edition, "recordings": recorded, "absolute_quarter_ranges": ranges, "per_guide_bar": per_bar,
            "edition_clock_other_widths": estimation_controls, "fixed_offset_examples": local_checks,
            "previous_target_supplied_diagnostics": oracle}


if __name__ == "__main__":
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        result = run()
    (ROOT / "benchmarks/ondine-audit-05.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
