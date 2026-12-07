"""Transfer a published score's clock via other pianists playing the same piece (research only)."""

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pretty_midi
from duet.midi import read_performance_midi
from local_alignment_cases import read_beats
from music21 import converter
from rapidfuzz.distance import Levenshtein

from piano_scribe import reference as ref
from piano_scribe.performance_clock import (
    ClockTemplate,
    _combine_clocks,
    _match_performance,
    align_via_performances,
    identity,
)
from piano_scribe.reference_multistaff import multistaff_readings


@dataclass(frozen=True)
class Template(ClockTemplate):
    strict_quarters: np.ndarray | None


def score_beats(directory):
    score_times, kinds = read_beats(directory / "midi_score_annotations.txt")
    midi = pretty_midi.PrettyMIDI(str(directory / "midi_score.mid"))
    return np.array([midi.time_to_tick(t) / midi.resolution for t in score_times]), kinds


def prepare(directory):
    score = converter.parse(str(directory / "xml_score.musicxml"), forceSource=True)
    if len(score.parts) == 2:
        guide = ref.read_guide(score)
    else:
        reading, = multistaff_readings(score, certified_solo_piano=True)
        guide = reading.guide
    score_q, score_kinds = score_beats(directory)
    down = score_q[np.array(score_kinds) == "db"]
    bars = np.array([m.start / guide.ticks for m in guide.bars])
    distances = abs(bars[None, :] - down[:, None])
    on_bar = np.min(distances, axis=1) <= 1 / 48
    if np.mean(on_bar) < 0.98 or np.any(np.diff(np.argmin(distances, axis=1)[on_bar]) <= 0):
        raise ValueError("The score MIDI beat annotations use different bar positions from the written edition.")
    templates = []
    for midi in sorted(directory.glob("*.mid")):
        if midi.name == "midi_score.mid":
            continue
        annotations = midi.with_name(f"{midi.stem}_annotations.txt")
        if not annotations.exists():
            continue
        human_t, kinds = read_beats(annotations)
        if kinds != score_kinds:
            continue
        data = read_performance_midi(midi)
        p, s = data["ref_pitch"], data["ref_onset"]
        order = ref._chord_order(s, p)
        qs = ref._warp(s, (human_t, score_q))
        strict = ref.align(data, guide)
        strict_q = ref._warp(s, strict[1])[order] if strict else None
        templates.append(Template(midi.stem, identity(p, s), p[order], qs[order], strict_q))
    return guide, templates


def direct_control(data, guide):
    """Existing score-note assignment before its acceptance gates; never a shipping candidate."""
    pitches, seconds = data["ref_pitch"], data["ref_onset"]
    order = ref._chord_order(seconds, pitches)
    blocks = Levenshtein.opcodes(guide.pitches.tolist(), pitches[order].tolist()).as_matching_blocks()
    pairs = [(order[b.b + i], b.a + i) for b in blocks if b.size >= 2 for i in range(b.size)]
    anchors = ref._anchors(pairs, seconds, guide.onsets)
    for _ in range(2):
        matched = ref._nearby(pitches, ref._warp(seconds, anchors), guide)
        anchors = ref._anchors(matched.items(), seconds, guide.onsets)
    ornaments = ref._decorated_attacks(pitches, seconds, guide, matched, anchors)
    sounding = set(zip(guide.onsets, guide.pitches))
    found = {(guide.onsets[g], guide.pitches[g]) for g in matched.values()}
    target_mask = np.isin(np.arange(len(pitches)), list(matched.keys() | ornaments.keys()))
    source_mask = np.array([key in found for key in zip(guide.onsets, guide.pitches)])
    return (matched, anchors, ornaments), {
        "mode": "direct-control", "matched": len(matched), "ornaments": len(ornaments),
        "source_unique_pitches_and_beats": len(sounding), "covered_source_unique": len(found),
        "printed_coverage": len(found) / len(sounding), "performance_coverage": float(target_mask.mean()),
        "target_weak_windows": ref.weak_windows(np.flatnonzero(target_mask), len(target_mask)),
        "printed_weak_windows": ref.weak_windows(np.flatnonzero(source_mask), len(source_mask)),
    }


def transfer(data, guide, templates, mode="consensus"):
    if mode == "consensus":
        return align_via_performances(data, guide, templates)
    pitches, seconds = data["ref_pitch"], data["ref_onset"]
    order = ref._chord_order(seconds, pitches)
    own = identity(pitches, seconds)
    usable = [ClockTemplate(t.name, t.identity, t.pitches, t.strict_quarters) for t in templates
              if t.identity != own and t.strict_quarters is not None]
    bridges = [b for t in usable if (b := _match_performance(t, data, order)) is not None]
    info = {"mode": mode, "attacks": len(pitches), "eligible": len(usable), "bridges": [b["name"] for b in bridges]}
    if not bridges:
        return None, dict(info, accepted=False, reason="no strict template")
    return _combine_clocks(data, guide, bridges, order, info)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asap_piece", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--mode", choices=["strict-single", "consensus", "direct-control"], default="consensus")
    parser.add_argument("--xml", type=Path)
    args = parser.parse_args()
    g, templates = prepare(args.asap_piece)
    data = read_performance_midi(args.target)
    aligned, info = direct_control(data, g) if args.mode == "direct-control" else transfer(data, g, templates, args.mode)
    if aligned and args.xml:
        details = ref._write(data, g, aligned, args.xml, args.target.stem)
        info.update(measures=details["measures"], notes=details["score_notes"])
    print(json.dumps(info, ensure_ascii=False, default=int))


if __name__ == "__main__":
    main()
