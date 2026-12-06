"""Recover the pulse behind overlapping lines with different subdivisions."""

from __future__ import annotations

import numpy as np


def performance_quarters(data, prediction, frames, meter):
    """Place performed attacks/releases on DuET's local tempo map after correcting window rewinds."""
    from duet.readable.config import Config
    from duet.readable.grid import build_grid, fix_rewinds
    from duet.readable.meter import parse
    from scipy.signal import find_peaks

    m = parse(meter)
    cfg = Config()
    onsets = data["ref_onset"]
    predicted = prediction["notes"][:, 1]
    peaks, _ = find_peaks(frames.p_any_beat, height=cfg.rewind_frame_conf, distance=cfg.beat_peak_distance)
    evidence = (frames.performance_time_sec.values[peaks], frames.p_downbeat.values[peaks] > 0.5)
    # The corpus may contain long stretches of rubato. Fit against local beat
    # times, including slow-downs; a single BPM would progressively displace notes.
    corrected = fix_rewinds(onsets, predicted, float(m.bar_q), cfg, lambda _: None, evidence)
    grid, shift_at = build_grid(
        frames, onsets, corrected, m.bar_q, cfg, lambda _: None, pulse=m.pulse_q
    )
    corrected = corrected + np.asarray([shift_at(t) for t in onsets])
    return corrected, grid


def _regular_run(times: np.ndarray, first: int):
    """Find a sustained regular figure while allowing the pianist to lead or lag the beat."""
    best = None
    for division in (2, 3, 4, 6, 8, 12, 16):
        step = 1 / division
        stop = first + 1
        # Re-anchor periodically; a single figure should not bridge arbitrary tempo changes.
        while stop < min(len(times), first + 32):
            gap = times[stop] - times[stop - 1]
            drift = times[stop] - times[first] - (stop - first) * step
            if not 0.37 * step <= gap <= 1.8 * step or abs(drift) > max(0.21, 1.4 * step):
                break
            stop += 1
        count = stop - first
        if count < 6:
            continue
        duration_ratio = (times[stop - 1] - times[first]) / ((count - 1) * step)
        if not 0.83 <= duration_ratio <= 1.17:
            continue
        residual = times[first:stop] - np.arange(count) * step
        # Both ends pin the count. Interior notes may be displaced together by
        # a rubato phrase or by one hand slightly anticipating the other.
        center = (np.median(residual[:2]) + np.median(residual[-2:])) / 2
        start = round(center * division) / division
        if start < 0 or np.median(abs(residual - start)) > max(0.1, step * 0.68):
            continue
        rank = (count, -abs(duration_ratio - 1))
        if best is None or rank > best[0]:
            best = rank, start, step
    return best


def place_runs(starts, ends, actual, releases, staves):
    """Quantize regular rapid passages independently on each staff, preserving 4-against-3 etc."""
    adjusted = 0
    for staff_no in (0, 1):
        ids = np.flatnonzero(staves == staff_no)
        groups = []
        for idx in ids:
            if groups and actual[idx] - actual[groups[-1][0]] < 0.055:
                groups[-1].append(idx)
            else:
                groups.append([idx])
        times = np.asarray([np.median(actual[group]) for group in groups])
        first = 0
        while first + 6 <= len(times):
            run = _regular_run(times, first)
            if run is None:
                first += 1
                continue
            (count, _), anchor, step = run
            positions = np.asarray([np.median(starts[group]) for group in groups[first:first + count]])
            # Regular timing alone is not a reason to overwrite a musician's
            # notated rhythm. Correct a competing subdivision or a run that
            # the model has collapsed into a series of duplicated onsets.
            outside = abs(positions / step - np.rint(positions / step)) > 0.17
            collisions = np.count_nonzero(np.diff(positions) < step / 4)
            if np.count_nonzero(outside) < max(3, count / 4) and collisions < 2:
                first += count
                continue
            for j, group in enumerate(groups[first:first + count]):
                on = anchor + j * step
                for idx in group:
                    length = ends[idx] - starts[idx]
                    if releases[idx] - actual[idx] < 1.75 * step:
                        length = step
                    adjusted += int(abs(starts[idx] - on) > 0.001)
                    starts[idx], ends[idx] = on, on + length
            first += count
    return adjusted
