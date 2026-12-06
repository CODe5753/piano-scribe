# /// script
# requires-python = ">=3.11,<3.12"
# dependencies = [
#   "basic-pitch[onnx]==0.4.0",
#   "librosa==0.11.0",
#   "numpy==1.26.4",
#   "onnxruntime==1.32.0",
#   "setuptools==80.10.2",
# ]
# ///
"""Render two Spotify Basic Pitch comparison MIDIs using its released CPU ONNX model."""

import argparse
from importlib.resources import files
from pathlib import Path

from basic_pitch.inference import Model, predict

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    model = Model(files("basic_pitch").joinpath("saved_models", "icassp_2022", "nmp.onnx"))
    args.output.mkdir(parents=True, exist_ok=True)
    for suffix, minimum_ms in (("default", 127.70), ("35ms", 35.0)):
        _, performance, _ = predict(args.audio, model_or_model_path=model, minimum_note_length=minimum_ms)
        target = args.output / f"basic-pitch-{suffix}.mid"
        performance.write(str(target))
        print(target)
