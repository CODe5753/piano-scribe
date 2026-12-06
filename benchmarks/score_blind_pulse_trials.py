"""Ablate pulse recovery on a fixed performance, then score the actual exported MusicXML.

uv run --frozen --with remotezip==0.12.3 python benchmarks/score_blind_pulse_trials.py \
    performance.mid printed-edition.krn [--duet-output DIRECTORY] [--check-spacers]

The edition is opened only after all candidate placement and MusicXML export have finished.
"""

import argparse
import json
import shutil
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
from duet.midi import read_performance_midi
from smd import Event, explicit_spacer_check, metric, pitchwise_matching, written_events

from piano_scribe.notation import _audit, _load_model
from piano_scribe.score_blind_compound import (
    _bass_groups,
    _lead_in,
    _pulse_clock,
    _recurrences,
    _repair_gaps,
)
from piano_scribe.score_grid import _TICKS, write_grid_score
from piano_scribe.score_patterns import align_repeated_figures
from piano_scribe.score_rhythm import performance_quarters, place_runs


def _compound_ablations(data, prediction, frames):
    meters = set(prediction["meters"])
    if len(meters) != 1:
        return {}
    meter = str(next(iter(meters)))
    num, den = map(int, meter.split("/"))
    if den != 8 or num not in (6, 9, 12):
        return {}
    starts, grid = performance_quarters(data, prediction, frames, meter)
    times, pitches = data["ref_onset"], data["ref_pitch"]
    staves = prediction["notes"][:, 3]
    axis = np.arange(len(grid))
    local = np.interp(times, grid, axis)
    releases = np.interp(data["ref_offset"], grid, axis)
    ends = starts + np.maximum(0, prediction["notes"][:, 2])
    place_runs(starts, ends, local, releases, staves)
    align_repeated_figures(starts, ends, local, pitches, staves, 4 * num / den)
    pulse, beats = 12 / den, num // 3
    variants = {"global_dotted_pulse_as_quarter": starts / pulse}
    origin = _lead_in(prediction, pulse, beats)
    if origin is None:
        return variants
    raw = (starts - origin) / pulse
    variants["global_pulse_and_ornamental_origin"] = np.maximum(0, raw)
    groups = _bass_groups(times, staves)
    if len(groups) < 64:
        return variants
    bass_time = np.array([np.median(times[group]) for group in groups])
    bass_q = np.array([np.median(raw[group]) for group in groups])
    clock = _pulse_clock(grid, origin, pulse, bass_time)
    if clock is not None:
        walking, period, beats_in_time = clock
        continuous = np.interp(times, beats_in_time, np.arange(len(beats_in_time)))
        variants["entire_performance_local_clock_triplets"] = np.rint(continuous * 3) / 3
        references = _recurrences(groups, pitches, bass_time)
        moved, _ = _repair_gaps(times, raw, bass_time, bass_q, walking, period, beats_in_time,
                                references, beats)
        variants["count_motion_and_motif_bar_phase"] = np.maximum(0, moved)
    return variants


def experiment(midi, model_dir, scratch):
    data = read_performance_midi(midi)
    with np.load(model_dir / "score.npz", allow_pickle=False) as saved:
        prediction = dict(saved.items())
    if not np.array_equal(data["ref_pitch"], prediction["notes"][:, 0]):
        raise ValueError("The cached score and supplied MIDI disagree on the pitch sequence.")
    source = model_dir / "score.musicxml"
    expected = Counter(map(int, data["ref_pitch"]))
    native = _audit(source)[0] == expected
    summary = json.loads((model_dir / "report.json").read_text())["engraving"]["summary"]
    variants = _compound_ablations(data, prediction, pd.read_csv(model_dir / "frames.csv"))
    methods = {}
    for name, quarters in variants.items():
        ticks = np.rint(quarters * _TICKS).astype(int)
        placements = (ticks - ticks.min()) / _TICKS
        methods[name] = sorted(Event(q, q + 1, int(p)) for q, p in zip(placements, data["ref_pitch"]))

    exported = None
    diagnostics = {}
    for label, enabled in [("previous_B_MusicXML", False), ("candidate_MusicXML", True)]:
        exported = scratch / f"{label}.musicxml"
        if native:
            shutil.copyfile(source, exported)
            details = {"engine": "DuET"}
        else:
            details = write_grid_score(
                data, prediction, exported, title="Piano", bpm=None, meter=None, summary=summary,
                frames_path=model_dir / "frames.csv", readable_path=source, infer_opening=enabled,
            )
        if _audit(exported)[0] != expected:
            raise ValueError(f"{label} changed the performed pitch multiset.")
        methods[label], _ = written_events(exported)
        diagnostics[label] = {k: details[k] for k in ("engine", "meter", "opening_pulse", "compound_pulse")
                              if k in details}
    return methods, diagnostics, exported


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("performance_midi", type=Path)
    parser.add_argument("edition", type=Path)
    parser.add_argument("--duet-output", type=Path, help="reuse a DuET inference for this exact performance")
    parser.add_argument("--check-spacers", action="store_true", help="score a registered Humdrum spacer fix too")
    parser.add_argument("--save-xml", type=Path, help="copy the candidate MusicXML to this path")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="blind-pulse-eval-") as temporary:
        scratch = Path(temporary)
        model_dir = args.duet_output or scratch / "duet"
        if args.duet_output is None:
            _load_model().transcribe(args.performance_midi, model_dir, title="Piano", engraving_config={
                "auto_gliss": False, "min_note_dur": 0.125, "compound_snap": False,
            })
        methods, diagnostics, output = experiment(args.performance_midi, model_dir, scratch)
        if args.save_xml:
            shutil.copyfile(output, args.save_xml)
    reference, _ = written_events(args.edition, full_edition=True)
    report = {}
    for name, events in methods.items():
        matches = pitchwise_matching(reference, events, 1 / 16)
        report[name] = metric(len(reference), len(events), matches)
    result = {"duration": "entire as-written edition", "ticks_per_quarter": _TICKS, "methods": report,
              "diagnostics": diagnostics}
    if args.check_spacers:
        checked = explicit_spacer_check(args.edition, reference, methods["candidate_MusicXML"])
        result["candidate_explicit_spacers"] = checked["entire_as_written"]
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
