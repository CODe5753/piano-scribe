"""Measure the selected audio stream before it is reduced to the model's mono PCM."""

import hashlib
import json
import math
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np


def _number(value):
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (TypeError, ValueError):
        return None


def stream_info(path: Path) -> dict:
    probe = shutil.which("ffprobe")
    if not probe:
        return {}
    run = subprocess.run(
        [probe, "-v", "error", "-select_streams", "a:0", "-show_entries",
         "stream=codec_name,sample_rate,channels,channel_layout,bit_rate,start_time:format=start_time",
         "-of", "json", str(path)], capture_output=True, text=True, errors="replace", check=False,
    )
    if run.returncode:
        return {}
    data = json.loads(run.stdout)
    streams = data.get("streams", [])
    if not streams:
        return {}
    stream = streams[0]
    return {
        "codec": stream.get("codec_name"), "channels": stream.get("channels"),
        "channel_layout": stream.get("channel_layout"), "sample_rate_hz": _number(stream.get("sample_rate")),
        "audio_bit_rate_bps": _number(stream.get("bit_rate")),
        "stream_start_seconds": _number(stream.get("start_time")),
        "container_start_seconds": _number(data.get("format", {}).get("start_time")),
    }


def presentation_clock(source: Path, stream: dict, start: float, duration: float | None) -> dict:
    """Compare decoded frame PTS against sample counts, excluding codec priming and seek boundaries."""
    sample_rate = stream.get("sample_rate_hz")
    if not sample_rate:
        return {"status": "unavailable"}
    origin = stream.get("container_start_seconds") or 0
    begin = start + origin
    end = begin + duration if duration is not None else math.inf
    command = ["ffprobe", "-v", "error", "-select_streams", "a:0",
               "-show_frames", "-show_entries", "frame=best_effort_timestamp_time,nb_samples",
               "-of", "compact=p=0:nk=0"]
    if start or duration is not None:
        # Read across the largest gap eligible for padding, including when the
        # entire excerpt lies between its last and next decoded frames.
        read_from = max(origin, begin - 5.1)
        read_to = "" if duration is None else str(end + 5.1)
        command.extend(["-read_intervals", f"{read_from}%{read_to}"])
    command.append(str(source))
    previous_end = previous_pts = None
    events = []
    gaps = overlaps = frames = 0
    gap_seconds = longest_gap = 0.
    sample_span = accumulated = low = high = 0.
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True) as process:
        for line in process.stdout:
            values = dict(v.split("=", 1) for v in line.strip().split("|") if "=" in v)
            pts = _number(values.get("best_effort_timestamp_time"))
            samples = _number(values.get("nb_samples"))
            if pts is None or not samples:
                continue
            frame_end = pts + samples / sample_rate
            if frame_end > begin and pts < end:
                frames += 1
            if previous_end is not None and min(previous_end, pts) < end and max(previous_end, pts) > begin:
                delta = pts - previous_end
                if abs(delta) >= 0.050:
                    if delta > 0:
                        gaps += 1
                        gap_seconds += delta
                        longest_gap = max(longest_gap, delta)
                    else:
                        overlaps += 1
                    if len(events) < 32:
                        events.append({"at_source_seconds": round(previous_end - origin, 6),
                                       "delta_seconds": round(delta, 6)})
                elif previous_pts >= begin and pts < end:
                    sample_span += previous_end - previous_pts
                    accumulated += delta
                    low, high = min(low, accumulated), max(high, accumulated)
            previous_pts, previous_end = pts, frame_end
        if process.wait() or (frames < 2 and not gaps):
            return {"status": "unavailable", "frames_checked": frames}
    divergence = sample_span >= 5 and high - low >= 0.050
    status = "clock_divergence" if divergence else "continuous"
    return {"status": "discontinuities" if gaps or overlaps else status, "clock_divergence": divergence,
            "frames_checked": frames, "gap_count": gaps, "overlap_count": overlaps,
            "continuous_sample_span_seconds": round(sample_span, 6),
            "cumulative_pts_minus_samples_seconds": round(accumulated, 6),
            "cumulative_range_seconds": round(high - low, 6),
            "positive_gap_seconds": round(gap_seconds, 6), "largest_gap_seconds": round(longest_gap, 6),
            "events": events}


def _db(ratio):
    return round(10 * math.log10(max(ratio, 1e-12)), 2)


def stereo_mix(input_command: list[str]) -> dict:
    """Use a single channel only when coherent, opposite-polarity channels cancel sustained music."""
    command = [*input_command, "-map", "0:a:0", "-vn", "-ar", "12000", "-c:a", "pcm_f32le", "-f", "f32le", "-"]
    active = cancelled = coherent = 0
    left_power = right_power = sum_power = 0.
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
        while raw := process.stdout.read(12_000 * 2 * 4 // 2):
            audio = np.frombuffer(raw, dtype="<f4").reshape(-1, 2).astype(np.float64)
            left, right = audio.T
            l2, r2 = np.mean(left * left), np.mean(right * right)
            if max(l2, r2) < 1e-7:
                continue
            cross = np.mean(left * right)
            mid = max(0., (l2 + r2 + 2 * cross) / 4)
            active += 1
            cancelled += bool(cross < -0.94 * math.sqrt(l2 * r2) and mid < 0.032 * max(l2, r2))
            coherent += bool(abs(cross) > 0.97 * math.sqrt(l2 * r2) and min(l2, r2) > 0.75 * max(l2, r2))
            left_power += l2 * len(left)
            right_power += r2 * len(left)
            sum_power += mid * len(left)
        if process.wait():
            return {"mode": "standard", "analysis": "unavailable"}
    report = {"mode": "standard", "active_windows": active, "cancelling_windows": cancelled,
              "coherent_windows": coherent}
    if active:
        report["mono_power_relative_to_louder_channel_db"] = _db(sum_power / max(left_power, right_power))
    sustained = active and cancelled >= 0.90 * active and sum_power < 0.032 * max(left_power, right_power)
    # Some dual-mono edits change polarity mid-recording. Keeping one channel
    # retains both sections when nearly all active windows carry the same signal.
    dual_mono_edit = cancelled >= 2 and cancelled >= 0.10 * active and coherent >= 0.98 * active
    if sustained or dual_mono_edit:
        report["mode"] = "left" if left_power >= right_power else "right"
    return report


def waveform_levels(path: Path) -> dict:
    total = energy = peak = rails = 0
    digest = hashlib.sha256()
    with wave.open(str(path), "rb") as wav:
        while raw := wav.readframes(65_536):
            digest.update(raw)
            samples = np.frombuffer(raw, dtype="<i2").astype(np.float64)
            total += samples.size
            peak = max(peak, float(np.max(abs(samples))))
            energy += float(np.sum(samples * samples))
            rails += int(np.count_nonzero((samples == 32767) | (samples == -32768)))
    return {
        "decoded_samples": total, "pcm_sha256": digest.hexdigest(),
        "peak_dbfs": _db((peak / 32768)**2) if peak else None,
        "rms_dbfs": _db(energy / (32768**2 * total)) if energy else None,
        "full_scale_sample_fraction": round(rails / total, 8),
    }
