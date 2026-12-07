"""Compare two releases of a take using both spectral changes and local waveform matches."""

import subprocess
from itertools import pairwise
from pathlib import Path

import numpy as np
from scipy import fft, signal, stats

RATE = 4000
HOP = 40
WINDOW = 256


def _samples(path: Path):
    run = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-map", "0:a:0",
                          "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"],
                         capture_output=True, check=True)
    return np.frombuffer(run.stdout, dtype="<i2").astype(np.float32) / 32768


def _synchronous_waveform(target, reference):
    # Repeated music can make all global search positions ambiguous. Check
    # whether the two releases already agree at every active half second.
    if abs(len(target) - len(reference)) > RATE * 0.020:
        return None
    shared = min(len(target), len(reference))
    correlations = []
    for start in range(0, shared, RATE // 2):
        a = target[start:min(start + RATE // 2, shared)]
        b = reference[start:start + len(a)]
        a, b = a - a.mean(), b - b.mean()
        powers = (np.sum(a * a), np.sum(b * b))
        if max(powers) < len(a) * 1e-7:
            continue
        corr = abs(np.sum(a * b)) / max(1e-12, np.sqrt(powers[0] * powers[1]))
        if corr < 0.90:
            return None
        correlations.append(corr)
    if len(correlations) < 6 or np.median(correlations) < 0.985:
        return None
    return {"method": "synchronous_waveform_4khz", "active_half_seconds": len(correlations),
            "minimum_correlation": round(float(min(correlations)), 5),
            "median_correlation": round(float(np.median(correlations)), 5),
            "compared_seconds": round(shared / RATE, 5)}


def _spectral_changes(audio):
    frames = np.lib.stride_tricks.sliding_window_view(audio, WINDOW)[::HOP]
    changes = np.empty((len(frames), 12), dtype=np.float32)
    bounds = np.rint(np.array([48, 88, 125, 172, 234, 312, 406, 531, 687,
                               875, 1110, 1406, 1875]) * WINDOW / RATE).astype(int)
    taper = np.hanning(WINDOW).astype(np.float32)
    for first in range(0, len(frames), 1500):
        power = np.abs(fft.rfft(frames[first:first + 1500] * taper, axis=1))**2
        bands = np.stack([power[:, a:b].sum(axis=1) for a, b in pairwise(bounds)], axis=1)
        changes[first:first + len(power)] = np.log(np.maximum(bands, 1e-8))
    return (changes[4:] - changes[:-4]).clip(-5, 5)


def _running_energy(values, length):
    summed = np.concatenate(([0.], np.cumsum(values, dtype=np.float64)))
    return np.maximum(summed[length:] - summed[:-length], 1e-12)


def _waveform_match(target, ref, start, candidate, length):
    # Verify the actual sound at several points. Pitch and beat agreement alone
    # can be very strong even when another pianist played the passage.
    sample_length, search = 640, 340
    scores, offsets = [], []
    for local in np.linspace(0, length - sample_length, 7, dtype=int):
        clip = target[start + local:start + local + sample_length]
        low = max(0, candidate + local - search)
        high = min(len(ref), candidate + local + sample_length + search)
        region = ref[low:high]
        if len(region) < sample_length or np.max(abs(clip)) < 0.0003:
            continue
        clip = clip - clip.mean()
        energy = _running_energy(region * region, sample_length)
        correlation = signal.correlate(region, clip, mode="valid", method="direct")
        correlation = abs(correlation) / np.sqrt(energy * max(1e-12, np.sum(clip * clip)))
        winner = np.argmax(correlation)
        scores.append(correlation[winner])
        offsets.append(low + winner - local)
    if len(scores) < 4:
        return 0., candidate
    order = np.argsort(scores)[-4:]
    return float(np.median(scores)), int(np.median(np.array(offsets)[order]))


def compare_recordings(input_wav: Path, reference_wav: Path, input_start: float = 0, reference_start: float = 0) -> dict:
    """Return relative time evidence; never retime either recording."""
    target, ref = _samples(input_wav), _samples(reference_wav)
    report = {"status": "unverified", "anchors": [], "offset_convention": "input_minus_reference",
              "input_start_seconds": input_start, "reference_start_seconds": reference_start}
    if min(len(target), len(ref)) < 6 * RATE:
        return report
    input_change, ref_change = _spectral_changes(target), _spectral_changes(ref)
    width = 180  # 1.8 seconds of attacks around each location
    ref_energy = _running_energy(np.sum(ref_change**2, axis=1), width)
    starts = np.linspace(0, len(input_change) - width, min(21, len(input_change) // width), dtype=int)
    eligible = 0
    anchors = report["anchors"]
    for start in starts:
        query = input_change[start:start + width]
        query_energy = np.sum(query**2)
        if query_energy < 8:
            continue
        eligible += 1
        cross = signal.fftconvolve(ref_change, query[::-1], mode="valid", axes=0).sum(axis=1)
        # An FFT roundoff residual divided by the energy of silence can
        # outscore the identical passage. Both sides must contain attacks.
        matches = np.full(cross.shape, -1.)
        np.divide(cross, np.sqrt(ref_energy * query_energy), out=matches, where=ref_energy >= 8)
        np.clip(matches, -1., 1., out=matches)
        best = int(np.argmax(matches))
        spectral = float(matches[best])
        if spectral < 0.70:
            continue
        # A literally duplicated passage cannot identify a unique clock position.
        matches[max(0, best - width):best + width + 1] = -1
        if np.max(matches) > spectral - 0.035:
            continue
        waveform, position = _waveform_match(target, ref, start * HOP, best * HOP, width * HOP)
        if waveform < 0.68:
            continue
        midpoint = width * HOP / 2
        anchors.append({"input_seconds": round((start * HOP + midpoint) / RATE + input_start, 5),
                        "reference_seconds": round((position + midpoint) / RATE + reference_start, 5),
                        "spectral_correlation": round(spectral, 3), "waveform_correlation": round(waveform, 3)})
    report["eligible_windows"] = eligible
    if len(anchors) < max(3, 0.6 * eligible):
        synchronous = _synchronous_waveform(target, ref)
        if synchronous is not None:
            offset = input_start - reference_start
            report.update(status="constant_offset" if abs(offset) >= 0.050 else "consistent",
                          waveform_evidence=synchronous, offset_seconds=round(offset, 5),
                          rate_difference_ppm=0., accumulated_difference_seconds=0.)
        return report
    source_times = np.array([a["input_seconds"] for a in anchors])
    ref_times = np.array([a["reference_seconds"] for a in anchors])
    span = source_times[-1] - source_times[0]
    report["observed_input_span_seconds"] = round(span, 3)
    if span < 0.60 * (len(target) / RATE - width * HOP / RATE):
        return report
    deltas = source_times - ref_times
    if np.any(np.diff(ref_times) <= 0):
        report["status"] = "local_timing_change"
        return report
    slope = float(stats.theilslopes(deltas, ref_times).slope)
    offset = float(np.median(deltas - ref_times * slope))
    residual = float(np.quantile(abs(deltas - (offset + slope * ref_times)), 0.90))
    if residual > 0.060 or np.max(abs(np.diff(deltas) - slope * np.diff(ref_times))) > 0.100:
        report["status"] = "local_timing_change"
        return report
    change = slope * (ref_times[-1] - ref_times[0])
    report.update(offset_seconds=round(offset, 5), rate_difference_ppm=round(slope * 1e6, 1),
                  accumulated_difference_seconds=round(change, 5), residual_p90_seconds=round(residual, 5))
    if abs(change) >= 0.060:
        report["status"] = "rate_difference"
    elif abs(np.median(deltas)) >= 0.050:
        report["status"] = "constant_offset"
    else:
        report["status"] = "consistent"
    return report
