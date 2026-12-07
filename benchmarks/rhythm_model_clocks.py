"""Run blind pulse estimators on performance data. Model assets are supplied by the caller."""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from collections import defaultdict, deque
from pathlib import Path
from time import perf_counter

import numpy as np
import pretty_midi

from piano_scribe.score_grid import _TICKS, _grid_positions

WEIGHTS = {
    "beat-this-small": ("beat-this-small0.ckpt", "6074be2c4d490c5f6101fcc374a1ec72ae93456e23bb6019783b849f5dc7d47b"),
    "beat-this-final": ("beat-this-final0.ckpt", "8c328b45f59d8dd3dff219253ff6a8d6482be57d0133a29140e2febbf8eb8331"),
    "pm2s": ("pm2s-beat.pth", "939e0181f119a473200aece6307906e3dee69d4e2c44abcc878755bf6a18beb6"),
    "midi2score": ("midi2score.ckpt", "7b8ec6e3da365b97443fb67a8f0b37d63997e93c152d665d43cb2011245db638"),
}
PM2S_PARTS = {
    "RNNHandPartModel.pth": "35d0b768fc68f9ec23f77b512ce3cada9b4e9dd816e3ab1c2a1714fa05bc5805",
    "RNNKeySignatureModel.pth": "62ce9004f9a8b3bf24864a5bf15211e1a27c7d2c1eb7071e6672d6d8e265e5de",
    "CNNTimeSignatureModel.pth": "35cd59c456542c1546f870ee639e0c3f87f7b81a48d7f2bfe10dedc89c4d3180",
}


def checked_file(assets, name, checksum):
    path = assets / name
    with path.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    if digest != checksum:
        raise ValueError(f"Unexpected {name} checkpoint digest {digest}")
    return path


def performance(midi_path):
    tracks = pretty_midi.PrettyMIDI(str(midi_path)).instruments
    return np.asarray(sorted((n.start, n.end, n.pitch, n.velocity) for tr in tracks if not tr.is_drum for n in tr.notes))


def project_clock(notes, beat):
    """Treat each detected pulse as one quarter. Extrapolate both tails using the adjacent tempo."""
    if len(beat) < 2 or np.any(np.diff(beat) <= 0):
        raise ValueError("Need at least two strictly increasing beat times")
    time = np.concatenate((notes[:, 0], notes[:, 1]))
    left = np.clip(np.searchsorted(beat, time, side="right") - 1, 0, len(beat) - 2)
    position = left + (time - beat[left]) / (beat[left + 1] - beat[left])
    # Keep the tracker's grid phase while avoiding negative bar positions in the engraver.
    starts, ends = np.split(position - np.floor(position.min()), 2)
    starts, ends = _grid_positions(starts, ends)
    origin = starts.min()
    return np.column_stack(((starts - origin) / _TICKS, (ends - origin) / _TICKS, notes[:, 2], np.zeros(len(notes))))


def render_clock(notes, beat, target, title):
    from collections import Counter

    from piano_scribe.notation import _audit
    from piano_scribe.render import write_pdf
    from piano_scribe.score_grid import (
        _assign_staves,
        _grand_staff,
        _measures,
        _signature,
    )

    estimate = project_clock(notes, beat)
    starts = np.rint(estimate[:, 0] * _TICKS).astype(int)
    ends = np.rint(estimate[:, 1] * _TICKS).astype(int)
    pitches = estimate[:, 2].astype(int)
    # The trial measures clocks. Give both estimators the same engraving choices.
    bars = _measures(ends.max(), "4/4", _signature(pitches, ends - starts), None, False)
    xml = target.with_suffix(".musicxml")
    _grand_staff(xml, title, round(60 / np.median(np.diff(beat)), 1), bars, starts, ends, pitches,
                 _assign_staves(starts, pitches), [], preserve_reattacks=True)
    if _audit(xml)[0] != Counter(pitches):
        raise ValueError("Exported MusicXML changed the physical attacks")
    return write_pdf(xml, target.with_suffix(".pdf"), title=title)


def track(assets, method, midi_path, wav_path):
    import torch

    weight = checked_file(assets, *WEIGHTS[method])
    if method == "pm2s":
        sys.path.insert(0, str(assets / "PM2S"))
        from pm2s.features.beat import RNNJointBeatProcessor
        from pm2s.io.midi_read import read_note_sequence

        processor = RNNJointBeatProcessor(str(weight))
        with torch.inference_mode():
            return processor.process_note_seq(read_note_sequence(str(midi_path)))
    if wav_path is None:
        raise ValueError("Beat This! requires the actual WAV")
    sys.path.insert(0, str(assets / "beat_this"))
    from beat_this.inference import File2Beats

    processor = File2Beats(str(weight), device="cpu")
    with torch.inference_mode():
        return processor(str(wav_path))


def pm2s_native(assets, midi_path, output):
    import mido
    import torch

    sys.path.insert(0, str(assets / "PM2S"))
    from pm2s.pm2s import CRNNJointPM2S

    beat = checked_file(assets, *WEIGHTS["pm2s"])
    parts = [str(checked_file(assets, name, checksum)) for name, checksum in PM2S_PARTS.items()]
    model = CRNNJointPM2S(str(beat), *parts)
    end = pretty_midi.PrettyMIDI(str(midi_path)).get_end_time() + 1
    target = output.with_suffix(".mid")
    with torch.inference_mode():
        model.convert(str(midi_path), str(target), start_time=0, end_time=end, include_time_signature=True)
    # The native MIDI has a variable tempo map. Written onsets are absolute ticks / TPQN.
    midi = mido.MidiFile(target)
    notes = []
    for track in midi.tracks:
        tick, pending = 0, defaultdict(deque)
        for message in track:
            tick += message.time
            if message.type == "note_on" and message.velocity:
                pending[message.channel, message.note].append(tick)
            elif message.type in {"note_off", "note_on"} and pending[message.channel, message.note]:
                first = pending[message.channel, message.note].popleft()
                notes.append((first / midi.ticks_per_beat, max(tick, first + 1) / midi.ticks_per_beat,
                              message.note, message.channel + 1))
    notes = np.asarray(notes)
    notes[:, :2] -= notes[:, 0].min()
    return notes


def nakamura(assets, method, midi_path, output):
    binaries = assets / "nakamura/RT"
    raw = output.with_suffix(".input.tr")
    parsed = output.with_suffix(".output.tr")
    subprocess.run([binaries / "MIDIToTranscr", midi_path, raw], check=True, stdout=subprocess.DEVNULL)
    name = "RT_NoteHMM"
    if method == "nakamura-metrical128":
        lines = raw.read_text().splitlines()[:130]
        if len(lines) == 130 and not lines[-1].startswith("end"):
            last = float(lines[-1].split()[2])
            raw.write_text("\n".join([*lines, f"end\t{last + 0.5:.6f}\t-1"]) + "\n")
        name = "RT_MetricalHMM"
    subprocess.run([binaries / name, raw, parsed], check=True, stdout=subprocess.DEVNULL)
    lines = parsed.read_text().splitlines()
    tpqn = int(lines[0].split()[-1])
    result = []
    for line in lines[2:-1]:
        cols = line.split()
        start, duration = map(int, cols[7:9])
        result.append((start / tpqn, (start + max(1, duration)) / tpqn, pretty_midi.note_name_to_number(cols[3]), 0))
    result = np.asarray(result)
    result[:, :2] -= result[:, 0].min()
    return result


def transformer(assets, midi_path, output):
    import torch
    from music21 import chord

    sys.path.insert(0, str(assets / "MIDI2ScoreTransformer/midi2scoretransformer"))
    from config import MyModelConfig
    from models.roformer import Roformer
    from score_utils import postprocess_score
    from tokenizer import MultistreamTokenizer

    path = checked_file(assets, *WEIGHTS["midi2score"])
    with torch.serialization.safe_globals([MyModelConfig]):
        saved = torch.load(path, map_location="cpu", weights_only=True, mmap=True)
    model = Roformer(**saved["hyper_parameters"]).eval()
    model.load_state_dict(saved["state_dict"], strict=True)
    x = {key: value[None] for key, value in MultistreamTokenizer.tokenize_midi(str(midi_path)).items()}
    size = x["pitch"].shape[1]
    overlap, chunk_size = 64, 512
    output_tokens = None
    torch.manual_seed(1)
    # Use the authors' greedy decoder, chunk sizes and KV cache. Keep the final chunk at its real length.
    with torch.inference_mode():
        for pos in range(0, max(1, size - overlap), chunk_size - overlap):
            segment = {key: value[:, pos:pos + chunk_size] for key, value in x.items()}
            context = None
            if output_tokens is not None:
                context = {key: value[:, -overlap:, 0] if key == "pad" else value[:, -overlap:]
                           for key, value in output_tokens.items()}
            result = model.generate(x=segment, y=context, top_k=1, max_length=segment["pitch"].shape[1], kv_cache=True)
            if output_tokens is None:
                output_tokens = result
            else:
                output_tokens = {key: torch.cat((prev, result[key][:, overlap:]), dim=1)
                                 for key, prev in output_tokens.items()}
    decoded = MultistreamTokenizer.detokenize_mxl({key: value[0, :size] for key, value in output_tokens.items()})
    score = postprocess_score(decoded, inPlace=True)
    from music21.musicxml.xmlObjects import MusicXMLExportException

    from piano_scribe.score_grid import _express_rare_durations

    try:
        score.write("musicxml", fp=output.with_suffix(".musicxml"), makeNotation=False)
    except MusicXMLExportException:
        _express_rare_durations(score)
        score.splitAtDurations(recurse=True)
        _express_rare_durations(score)
        score.write("musicxml", fp=output.with_suffix(".musicxml"), makeNotation=False)
    events = []
    for staff, part in enumerate(score.parts, 1):
        for symbol in part.flatten().notes:
            if symbol.duration.isGrace:
                continue
            members = symbol.notes if isinstance(symbol, chord.Chord) else (symbol,)
            for note in members:
                if note.tie is None or note.tie.type not in {"continue", "stop"}:
                    events.append((float(symbol.offset), float(symbol.offset + symbol.quarterLength), note.pitch.midi, staff))
    events = np.asarray(events)
    events[:, :2] -= events[:, 0].min()
    return events


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("method", choices=[*WEIGHTS, "pm2s-native", "nakamura-notehmm", "nakamura-metrical128"])
    parser.add_argument("midi", type=Path)
    parser.add_argument("output", type=Path, help="NPZ file for pulse times or written heads")
    parser.add_argument("--wav", type=Path)
    parser.add_argument("--assets", type=Path, default=Path(".benchmark-cache/rhythm-models"))
    parser.add_argument("--render", action="store_true", help="engrave a clock or the native Transformer XML to PDF")
    args = parser.parse_args()
    args.output.parent.mkdir(exist_ok=True, parents=True)
    start = perf_counter()
    if args.method.startswith("nakamura"):
        data = {"score": nakamura(args.assets, args.method, args.midi, args.output)}
    else:
        import torch

        torch.set_num_threads(2)
        torch.set_num_interop_threads(1)
        if args.method == "midi2score":
            data = {"score": transformer(args.assets.resolve(), args.midi, args.output)}
        elif args.method == "pm2s-native":
            data = {"score": pm2s_native(args.assets.resolve(), args.midi, args.output)}
        else:
            beat, down = track(args.assets.resolve(), args.method, args.midi, args.wav)
            data = {"beat": beat, "down": down}
    np.savez(args.output, **data, elapsed=perf_counter() - start)
    if args.render:
        if "beat" in data:
            render_clock(performance(args.midi), data["beat"], args.output, args.method)
        elif args.method == "midi2score":
            from piano_scribe.render import write_pdf

            write_pdf(args.output.with_suffix(".musicxml"), args.output.with_suffix(".pdf"), title=args.method)
        else:
            parser.error("PDF rendering is available for a beat clock or MIDI2ScoreTransformer")


if __name__ == "__main__":
    main()
