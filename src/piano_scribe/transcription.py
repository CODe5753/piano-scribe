"""Transcribe a decoded piano recording with the packaged Transkun V2 model.

The window alignment and event reconciliation follow Transkun's segment decoder.
Copyright (c) 2021 Yujia Yan. See licenses/Transkun.txt.
"""

import json
import math
import wave
from collections import defaultdict
from importlib.resources import files
from pathlib import Path

import numpy as np
import torch
from transkun.Data import Note, resolveOverlapping, writeMidi
from transkun.ModelTransformer import Config, TransKun
from transkun.Util import makeFrame


def _load_model() -> TransKun:
    resources = files("transkun.pretrained")
    config = Config()
    settings = json.loads(resources.joinpath("2.0.conf").read_text(encoding="utf-8"))
    vars(config).update(settings["Model"]["config"])
    model = TransKun(config)
    with resources.joinpath("2.0.pt").open("rb") as checkpoint:
        weights = torch.load(checkpoint, map_location="cpu", weights_only=True)
    model.load_state_dict(weights["state_dict"])
    model.eval()
    model.backbone.useGradientCheckpoint = False
    return model


def _read_window(audio: wave.Wave_read, start: int, length: int) -> np.ndarray:
    """Return one normalized mono window with silence outside the recording."""
    first_frame = max(0, start)
    frame_count = min(start + length, audio.getnframes()) - first_frame
    audio.setpos(first_frame)
    pcm = np.frombuffer(audio.readframes(frame_count), dtype="<i2")
    if len(pcm) != frame_count:
        raise ValueError("디코딩된 WAV가 중간에 잘렸습니다.")
    result = np.zeros(length, dtype=np.float32)
    offset = first_frame - start
    result[offset : offset + frame_count] = pcm
    result *= 1.0 / 32768.0
    return result


def _merge_event(events: list[Note], current: Note) -> None:
    """Reconcile two predictions for the same key or pedal in overlapping windows."""
    if events and current.start < events[-1].end:
        if current.hasOnset:
            events[-1] = current
        else:
            events[-1].end = max(events[-1].end, current.end)
            events[-1].hasOffset = current.hasOffset
    elif current.hasOnset:
        events.append(current)


def _decode(audio: wave.Wave_read, model: TransKun) -> list[Note]:
    hop = model.hopSize
    length = math.ceil(model.segmentSizeInSecond * model.fs)
    step_frames = math.ceil(model.segmentHopSizeInSecond * model.fs / hop)
    padding = math.ceil((model.segmentSizeInSecond - model.segmentHopSizeInSecond) * model.fs)
    duration = audio.getnframes() / model.fs
    starts = [padding // hop] * len(model.targetMIDIPitch)
    by_pitch: dict[int, list[Note]] = defaultdict(list)

    for start in range(-padding, audio.getnframes(), step_frames * hop):
        samples = _read_window(audio, start, length)
        if not samples.any():
            starts = [0] * len(starts)
            continue
        frames = makeFrame(torch.from_numpy(samples).unsqueeze(0), hop, model.windowSize)
        batches, ends = model.transcribeFrames(
            frames.unsqueeze(0), forcedStartPos=starts, lastFrameIdx=round(length / hop)
        )
        starts = [max(0, end - step_frames) for end in ends]
        for event in batches[0]:
            event.start = max(0.0, event.start + start / model.fs)
            event.end = min(duration, event.end + start / model.fs)
            if event.end > event.start:
                _merge_event(by_pitch[event.pitch], event)

    completed = []
    for events in by_pitch.values():
        if events:
            events[-1].hasOffset = True
            completed.extend(event for event in events if event.hasOffset)
    return resolveOverlapping(completed)


@torch.inference_mode()
def transcribe(wav_path: Path, midi_path: Path) -> None:
    """Write performed MIDI with key velocities, note releases and pedal events."""
    with wave.open(str(wav_path), "rb") as audio:
        if (audio.getframerate(), audio.getnchannels(), audio.getsampwidth()) != (44100, 1, 2):
            raise ValueError("전사 입력은 44,100 Hz 모노 16비트 PCM WAV여야 합니다.")
        if audio.getnframes() == 0:
            raise ValueError("디코딩된 오디오가 비어 있습니다.")
        events = _decode(audio, _load_model())
    if not any(event.pitch > 0 and event.velocity > 0 for event in events):
        raise ValueError("피아노 음을 검출하지 못했습니다. 피아노가 들리는 구간을 확인하세요.")
    writeMidi(events).write(str(midi_path))
