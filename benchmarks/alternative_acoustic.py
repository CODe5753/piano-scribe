"""Evaluate Kong's original piano checkpoint and corroborated additions to Transkun.

Inference and evaluation are separate commands so the note selection never reads
sensor labels. The inference command uses piano-transcription-inference 0.0.6,
torchlibrosa 0.1.0, librosa 0.11.0, NumPy 1.26.4 and PyTorch 2.8.0.
"""

import argparse
import hashlib
import json
import subprocess
from collections import defaultdict
from pathlib import Path


def infer(args):
    import numpy as np
    from piano_transcription_inference import PianoTranscription

    with args.checkpoint.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != "c3fa9730725bf4a762f1c14bc80cd5986eacda01b026f5a4a2525cd607876141":
            raise ValueError("Expected the original checkpoint from Zenodo record 4034264.")
    engine = PianoTranscription(checkpoint_path=str(args.checkpoint), device="cpu")
    command = ["ffmpeg", "-v", "error", "-i", str(args.recording)]
    if args.seconds is not None:
        command += ["-t", str(args.seconds + 1)]
    command += ["-ac", "1", "-ar", "16000", "-f", "f32le", "pipe:1"]
    samples = np.frombuffer(subprocess.check_output(command), dtype="<f4").copy()
    result = engine.transcribe(samples, str(args.output))
    activations = result["output_dict"]
    confidence = []
    for note in result["est_note_events"]:
        key, start = int(note["midi_note"]), float(note["onset_time"])
        frame = max(0, min(len(activations["frame_output"]) - 1, round(100 * start)))
        onset_peak = activations["reg_onset_output"][max(0, frame - 1) : frame + 2, key - 21]
        attack_frames = activations["frame_output"][frame : frame + 5, key - 21]
        confidence.append({
            "pitch": key, "start": start, "onset_conf": float(np.max(onset_peak)),
            "frame_conf": float(np.max(attack_frames)),
        })
    args.output.with_suffix(".json").write_text(json.dumps(confidence), encoding="utf-8")


def proposals(primary, secondary, corroborator, confidence):
    from smd import matching

    # Both alignments use the same predeclared pitch and ±50 ms onset rule.
    def unmatched(notes):
        used = {j for _, j in matching(primary, notes, 0.05)}
        return [n for j, n in enumerate(notes) if j not in used]

    extra = unmatched(secondary)
    result = {"union": primary + extra}
    if confidence is not None:
        by_pitch = defaultdict(list)
        for row in confidence:
            by_pitch[row["pitch"]].append(row)
        strong = []
        for note in extra:
            peak = min(by_pitch[note.pitch], key=lambda row: abs(row["start"] - note.onset))
            if abs(peak["start"] - note.onset) > 0.003:
                raise ValueError("The confidence file and secondary MIDI describe different attacks.")
            if peak["onset_conf"] >= 0.8 and peak["frame_conf"] >= 0.5 and note.end - note.onset >= 0.04:
                strong.append(note)
        result["strong_union"] = primary + strong
    if corroborator is not None:
        additional = unmatched(corroborator)
        pairs = matching(extra, additional, 0.05)
        result["corroborator"] = corroborator
        result["confirmed_kong_events"] = primary + [extra[i] for i, _ in pairs]
        result["confirmed_transkun_events"] = primary + [additional[j] for _, j in pairs]
    return result


def compare(args):
    from smd import matching, metric, performance_events

    primary = performance_events(args.primary, args.seconds)
    secondary = performance_events(args.secondary, args.seconds)
    corroborator = performance_events(args.support, args.seconds) if args.support is not None else None
    confidence = json.loads(args.confidence.read_text()) if args.confidence is not None else None
    candidates = {"transkun": primary, "kong": secondary}
    candidates.update(proposals(primary, secondary, corroborator, confidence))
    reference = performance_events(args.reference, args.seconds)
    for name, notes in candidates.items():
        notes = sorted(notes)
        attacks = matching(reference, notes, 0.05)
        releases = matching(reference, notes, 0.05, 0.2)
        print(json.dumps({
            "method": name, "attack": metric(len(reference), len(notes), attacks),
            "release": metric(len(reference), len(notes), releases),
            "false_positive": len(notes) - len(attacks), "false_negative": len(reference) - len(attacks),
        }))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    inference = commands.add_parser("infer")
    inference.add_argument("recording", type=Path)
    inference.add_argument("checkpoint", type=Path)
    inference.add_argument("output", type=Path)
    inference.add_argument("--seconds", type=float, help="Scored duration, with one additional second of right context")
    inference.set_defaults(run=infer)
    evaluation = commands.add_parser("compare")
    evaluation.add_argument("reference", type=Path, help="Disklavier sensor MIDI")
    evaluation.add_argument("primary", type=Path, help="Transkun performance MIDI")
    evaluation.add_argument("secondary", type=Path, help="Kong performance MIDI")
    evaluation.add_argument("--support", type=Path, help="An independent decode, such as centered Transkun with +1 prior")
    evaluation.add_argument("--confidence", type=Path, help="The JSON produced with the secondary MIDI")
    evaluation.add_argument("--seconds", type=float)
    evaluation.set_defaults(run=compare)
    options = parser.parse_args()
    options.run(options)
