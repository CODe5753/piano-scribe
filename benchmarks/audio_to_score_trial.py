"""Render Rubato's direct score and a Transkun fusion, then grade the completed PDFs.

The render process takes only a predicted score and a detected MIDI. The independent
grade process takes the resulting directory and an explicitly supplied written edition.
"""

import argparse
import json
from pathlib import Path


def render(transcript, midi, folder):
    import numpy as np
    from duet.midi import read_performance_midi
    from music21 import converter
    from rubato.convert import read_score, score_to_musicxml

    from piano_scribe.reference import _nearby, _warp, _write, read_guide
    from piano_scribe.render import write_pdf

    score = read_score(transcript.read_text())
    folder.mkdir(exist_ok=True, parents=True)
    direct = folder / "direct.musicxml"
    direct.write_text(score_to_musicxml(score, title=folder.name, tempo="bars"))
    result = {"predicted_bars": len(score.bars), "stamps": len(score.stamps)}
    try:
        result["direct_pages"] = write_pdf(direct, direct.with_suffix(".pdf"), title=folder.name)
    except Exception as exc:  # noqa: BLE001 - retain a failed experiment in the denominator
        result["direct_error"] = repr(exc)
    try:
        guide = read_guide(converter.parse(direct, forceSource=True))
        # Use Rubato's own clock, compensating for differences between its internal
        # bar lengths and the bars constructed by its MusicXML exporter.
        starts = [bar.start / guide.ticks for bar in guide.bars]
        if len(starts) != len(score.bars) or not starts:
            raise ValueError("The exported and predicted bar sequences differ.")
        written_q = np.array([float(b.start * 4) for b in score.bars] + [float(score.end() * 4)])
        exported_q = np.array(starts + [(guide.bars[-1].start + guide.bars[-1].length) / guide.ticks])
        result["max_bar_shift_quarters"] = float(np.max(abs(written_q - exported_q)))
        times, quarters = [], []
        for position, seconds in sorted(score.stamps.items()):
            q = float(np.interp(float(position * 4), written_q, exported_q))
            if (not times or (seconds > times[-1] and q > quarters[-1])) and np.isfinite(seconds):
                times.append(seconds)
                quarters.append(q)
        if len(times) < 2:
            raise ValueError("No monotone clock.")
        anchors = np.asarray(times), np.asarray(quarters)
        data = read_performance_midi(midi)
        matched = _nearby(data["ref_pitch"], _warp(data["ref_onset"], anchors), guide)
        result["clock_seconds"] = [times[0], times[-1]]
        result["matched_to_prediction"] = len(matched)
        result["transkun_notes"] = len(data["ref_pitch"])
        result["rubato_heads"] = len(guide.pitches)
        fused = folder / "fusion.musicxml"
        _write(data, guide, (matched, anchors, {}), fused, folder.name)
        result["fusion_pages"] = write_pdf(fused, fused.with_suffix(".pdf"), title=folder.name)
    except Exception as exc:  # noqa: BLE001 - retain a failed experiment in the denominator
        result["fusion_error"] = repr(exc)
    (folder / "render.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def grade(folder, gold, native):
    from catalogue_evaluation import gold_events, verify_pdf
    from smd import metric_counts, pitchwise_matching, written_events

    reference = gold_events(gold, native_humdrum=native)
    result = {}
    for name in ("direct", "fusion"):
        xml = folder / f"{name}.musicxml"
        try:
            pages = verify_pdf(xml.with_suffix(".pdf"))
            notes = written_events(xml, full_edition=True)[0]
            matches = pitchwise_matching(reference, notes, 1 / 16)
            result[name] = dict(metric_counts(len(reference), len(notes), len(matches)), pages=pages)
        except Exception as exc:  # noqa: BLE001 - retain a failed experiment in the denominator
            result[name] = dict(metric_counts(len(reference), 0, 0), pages=0, error=repr(exc))
    (folder / "grade.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    runs = commands.add_parser("render")
    runs.add_argument("transcript", type=Path)
    runs.add_argument("midi", type=Path)
    scores = commands.add_parser("grade")
    scores.add_argument("gold", type=Path)
    scores.add_argument("--native-humdrum", action="store_true")
    for command in (runs, scores):
        command.add_argument("folder", type=Path)
    args = parser.parse_args()
    if args.command == "render":
        output = render(args.transcript, args.midi, args.folder)
    else:
        output = grade(args.folder, args.gold, args.native_humdrum)
    print(json.dumps(output))
