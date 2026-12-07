# /// script
# requires-python = ">=3.11,<3.12"
# dependencies = ["synctoolbox==1.4.2"]
# ///
"""Run Sync Toolbox's published full audio/score MRMSDTW pipeline on one complete recording."""

import argparse
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
from synctoolbox.dtw.mrmsdtw import sync_via_mrmsdtw
from synctoolbox.dtw.utils import make_path_strictly_monotonic
from synctoolbox.feature.chroma import pitch_to_chroma, quantize_chroma
from synctoolbox.feature.csv_tools import (
    df_to_pitch_features,
    df_to_pitch_onset_features,
)
from synctoolbox.feature.dlnco import pitch_onset_features_to_DLNCO
from synctoolbox.feature.pitch import audio_to_pitch_features
from synctoolbox.feature.pitch_onset import audio_to_pitch_onset_features
from synctoolbox.feature.utils import estimate_tuning


def features(pitch, onsets):
    chroma = quantize_chroma(pitch_to_chroma(pitch))
    attacks = pitch_onset_features_to_DLNCO(f_peaks=onsets, feature_rate=50,
                                            feature_sequence_length=chroma.shape[1])
    return chroma, attacks


def sync(wav, guide, output):
    sample_rate = 22050
    decoded = subprocess.run(["ffmpeg", "-v", "error", "-i", str(wav), "-ac", "1", "-ar",
                              str(sample_rate), "-f", "f32le", "-"], capture_output=True, check=True)
    audio = np.frombuffer(decoded.stdout, dtype="<f4")
    tuning = estimate_tuning(audio[:60 * sample_rate], Fs=sample_rate)
    live_chroma, live_onsets = features(
        audio_to_pitch_features(f_audio=audio, Fs=sample_rate, tuning_offset=tuning, feature_rate=50),
        audio_to_pitch_onset_features(f_audio=audio, Fs=sample_rate, tuning_offset=tuning))
    notes = pd.read_csv(guide)
    seconds_per_quarter = (len(audio) / sample_rate) / (notes.start + notes.duration).max()
    notes = notes[notes.pitch.between(21, 108)].copy()
    notes[["start", "duration"]] *= seconds_per_quarter
    notes["velocity"] = 64
    notes["instrument"] = "piano"
    chart_chroma, chart_onsets = features(df_to_pitch_features(notes, feature_rate=50),
                                          df_to_pitch_onset_features(notes))
    path = sync_via_mrmsdtw(f_chroma1=live_chroma, f_chroma2=chart_chroma, f_onset1=live_onsets,
                            f_onset2=chart_onsets, input_feature_rate=50,
                            step_weights=np.array([1.5, 1.5, 2.0]), threshold_rec=1_000_000)
    route = make_path_strictly_monotonic(path) / 50
    np.savez(output, seconds=route[0], quarters=route[1] / seconds_per_quarter, tuning=tuning)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav", type=Path)
    parser.add_argument("guide", type=Path, help="CSV with start, duration in quarters and MIDI pitch")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    sync(args.wav, args.guide, args.output)
