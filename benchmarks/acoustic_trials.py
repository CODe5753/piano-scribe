"""Compare Transkun interval priors and window hops on exactly the same audio."""

import argparse
import json
import math
import wave
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

import mir_eval
import numpy as np
import pretty_midi
import torch
from transkun.Data import resolveOverlapping, writeMidi
from transkun.Util import makeFrame

from piano_scribe.source import decode_audio
from piano_scribe.transcription import _decode, _load_model, _read_window


def centered(audio, model):
    """Use each window's interior to give both sides of every onset real context."""
    step = round(model.segmentHopSizeInSecond * model.fs / model.hopSize) * model.hopSize
    length = math.ceil(model.segmentSizeInSecond * model.fs)
    margin = (length - step) // 2
    limit = audio.getnframes() / model.fs
    keys = defaultdict(list)
    for core in range(0, audio.getnframes(), step):
        origin = core - margin
        samples = _read_window(audio, origin, length)
        frames = makeFrame(torch.from_numpy(samples).unsqueeze(0), model.hopSize, model.windowSize)
        batches, _ = model.transcribeFrames(frames.unsqueeze(0), lastFrameIdx=round(length / model.hopSize))
        for event in batches[0]:
            event.start = max(0, event.start + origin / model.fs)
            event.end = min(limit, event.end + origin / model.fs)
            if event.end <= event.start:
                continue
            active = keys[event.pitch]
            if (active and not active[-1].hasOffset and event.hasOffset
                    and event.start < active[-1].end < event.end):
                active[-1].end = event.end
                active[-1].hasOffset = True
            if core <= event.start * model.fs < core + step and event.hasOnset:
                if active and abs(event.start - active[-1].start) < 0.015:
                    continue
                active.append(event)
    return resolveOverlapping([event for key in keys.values() for event in key])


def events(path, seconds):
    piece = pretty_midi.PrettyMIDI(str(path))
    notes = sorted(
        (n.start, n.end, n.pitch) for track in piece.instruments if not track.is_drum
        for n in track.notes if seconds is None or n.start < seconds
    )
    array = np.asarray(notes, dtype=float).reshape(-1, 3)
    return array[:, :2], mir_eval.util.midi_to_hz(array[:, 2])


def compare(gold, prediction):
    results = {}
    for label, release in (("onset", None), ("onset_offset", 0.2)):
        matched = mir_eval.transcription.match_notes(
            *gold, *prediction, onset_tolerance=0.05, pitch_tolerance=1.0,
            offset_ratio=release, offset_min_tolerance=0.05,
        )
        results[label] = len(matched)
        results[label + "_f1"] = round(2 * len(matched) / (len(gold[0]) + len(prediction[0])), 6)
    return {"reference": len(gold[0]), "detected": len(prediction[0]), **results}


@torch.inference_mode()
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path)
    parser.add_argument("sensor_midi", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seconds", type=float, help="Score this many seconds, with one second of right context")
    parser.add_argument("--bias", type=float, nargs="+", default=[0, 1, 2])
    parser.add_argument("--hop", type=float, nargs="+", default=[8])
    parser.add_argument("--center", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    gold = events(args.sensor_midi, args.seconds)
    model = _load_model()
    original = model.processFramesBatch
    pitched = [i for i, pitch in enumerate(model.targetMIDIPitch) if pitch >= 0]

    with TemporaryDirectory(dir=args.output) as temporary:
        wav = Path(temporary) / "audio.wav"
        decode_audio(args.recording, wav, 0, None if args.seconds is None else args.seconds + 1)
        for hop in args.hop:
            if not 0 < hop <= model.segmentSizeInSecond:
                parser.error("hop must be greater than zero and at most one window")
            model.segmentHopSizeInSecond = hop
            for bias in args.bias:
                def apply_prior(frames, bias=bias):
                    crf, context = original(frames)
                    # The last tensor axis contains all keys and pedals. Bias pitched
                    # intervals once per event and preserve the trained pedal priors.
                    if bias:
                        crf.score[:, :, pitched] += bias
                    return crf, context

                model.processFramesBatch = apply_prior
                with wave.open(str(wav), "rb") as audio:
                    detected = centered(audio, model) if args.center else _decode(audio, model)
                mode = "center" if args.center else "causal"
                out = args.output / f"{mode}-bias{bias:g}-hop{hop:g}.mid"
                writeMidi(detected).write(str(out))
                stats = compare(gold, events(out, args.seconds))
                print(json.dumps({"mode": mode, "bias": bias, "hop": hop, **stats}), flush=True)


if __name__ == "__main__":
    main()
