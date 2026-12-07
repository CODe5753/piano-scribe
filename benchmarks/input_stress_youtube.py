"""Fetch the two designated Joshua Rifkin label uploads and compare their actual waveforms."""

import argparse
import json
import subprocess
import wave
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
from input_stress import CACHE, ROOT, sha
from scipy import signal
from yt_dlp import YoutubeDL

from piano_scribe import recording_clock as rc
from piano_scribe.recording_clock import compare_recordings
from piano_scribe.source import acquire, decode_audio

LABELS = {"Nonesuch": "Rad6UvoGHV8", "Warner": "NCuRzlp4La4"}


def fetch(item, cache_label):
    label, video = item
    folder = CACHE / cache_label / label
    folder.mkdir(parents=True, exist_ok=True)
    url = f"https://www.youtube.com/watch?v={video}"
    src = acquire(url, folder)
    wav = folder / "decoded.wav"
    quality = {}
    seconds = decode_audio(src.path, wav, 0, None, quality=quality)
    with wave.open(str(wav), "rb") as handle:
        frames = handle.getnframes()
    with YoutubeDL({"quiet": True, "noprogress": True, "skip_download": True, "noplaylist": True}) as client:
        meta = client.extract_info(url, download=False)
    fields = ["title", "uploader", "channel", "channel_id", "upload_date", "release_date", "artist", "album", "track", "isrc"]
    info = {k: meta.get(k) for k in fields}
    info["delivery_credit_lines"] = [line for line in (meta.get("description") or "").splitlines()
                                     if any(s in line.lower() for s in ["provided to youtube", "℗", "released on", "piano", "producer"])]
    info.update(url=url, delivery=src.delivery, seconds=seconds, frames=frames, input_quality=quality,
                downloaded_sha256=sha(src.path), decoded_wav_sha256=sha(wav))
    return label, wav, info


def active_span(path):
    with wave.open(str(path), "rb") as wav:
        rate = wav.getframerate()
        raw = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
    n = round(rate * 0.05)
    frames = raw[:len(raw) // n * n].reshape(-1, n).astype(np.float32)
    power = np.mean(frames ** 2, axis=1)
    active = power > power.max() * 10 ** (-45 / 10)
    stable = np.flatnonzero(np.convolve(active.astype(int), np.ones(4, dtype=int), mode="valid") == 4)
    return [round(stable[0] * n / rate, 4), round((stable[-1] + 4) * n / rate, 4)]


def window_evidence(first, second):
    a, b = rc._samples(first), rc._samples(second)
    af, bf = rc._spectral_changes(a), rc._spectral_changes(b)
    width = 180
    ref_energy = rc._running_energy(np.sum(bf ** 2, axis=1), width)
    rows = []
    for start in np.linspace(0, len(af) - width, min(21, len(af) // width), dtype=int):
        query = af[start:start + width]
        energy = np.sum(query ** 2)
        if energy < 8:
            continue
        cov = signal.fftconvolve(bf, query[::-1], mode="valid", axes=0).sum(axis=1)
        scores = cov / np.sqrt(ref_energy * energy)
        chosen = int(np.argmax(scores))
        best = float(scores[chosen])
        scores[max(0, chosen - width):chosen + width + 1] = -1
        runner_up = int(np.argmax(scores))
        corr, _ = rc._waveform_match(a, b, start * rc.HOP, chosen * rc.HOP, width * rc.HOP)
        alternate, _ = rc._waveform_match(a, b, start * rc.HOP, runner_up * rc.HOP, width * rc.HOP)
        rows.append({"input_window_s": start / 100, "best_s": chosen / 100, "next_s": runner_up / 100,
                     "reference_energy": float(ref_energy[chosen]), "query_energy": float(energy),
                     "spectral": round(best, 5), "next_spectral": round(float(scores[runner_up]), 5),
                     "waveform_correlation_before_veto": round(float(corr), 5), "next_waveform": round(float(alternate), 5),
                     "decision": "spectral" if best < 0.70 else "ambiguous" if scores[runner_up] > best - 0.035
                     else "waveform" if corr < 0.68 else "pass"})
    return rows


def reference_energy_control(first, second):
    """Try the existing query energy threshold on the candidate reference windows as well."""
    original = rc._running_energy

    def usable(values, width):
        energy = original(values, width)
        return np.where(energy >= 8, energy, np.inf) if width == 180 else energy

    with patch.object(rc, "_running_energy", usable):
        return compare_recordings(first, second)


def known_clock_check(target, reference, offset):
    """Verify a known control transformation at widely separated positions without pitch features."""
    a, b = rc._samples(target), rc._samples(reference)
    reports = []
    for ref_time in np.linspace(4, len(b) / rc.RATE - 6, 20):
        ref_i = round(ref_time * rc.RATE)
        target_i = round((ref_time + offset) * rc.RATE)
        clip = b[ref_i:ref_i + 2 * rc.RATE]
        search = a[target_i - 320:target_i + 2 * rc.RATE + 320]
        corr = signal.correlate(search, clip, mode="valid", method="fft")
        energy = np.sqrt(rc._running_energy(search ** 2, len(clip)) * np.sum(clip ** 2))
        peak = int(np.argmax(corr / energy))
        reports.append({"reference_s": round(ref_time, 4), "measured_minus_expected_ms": (peak - 320) / 4,
                        "correlation": round(float(corr[peak] / energy[peak]), 5)})
    return reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse-decoded", action="store_true")
    parser.add_argument("--final-product", action="store_true",
                        help="Reacquire the audio and append the released clock's tests to the original results.")
    args = parser.parse_args()
    out = ROOT / "benchmarks/input-stress-youtube.json"
    cache_label = "rifkin-final" if args.final_product else "rifkin"
    if args.reuse_decoded:
        sources = json.loads(out.read_text())["sources"]
        waves = {label: CACHE / cache_label / label / "decoded.wav" for label in LABELS}
        if any(sha(w) != sources[label]["decoded_wav_sha256"] for label, w in waves.items()):
            raise ValueError("The re-used audio is different from the recorded live download.")
    else:
        with ThreadPoolExecutor(max_workers=2) as pool:
            pending = [pool.submit(fetch, item, cache_label) for item in LABELS.items()]
            data = [p.result() for p in pending]
        waves = {label: w for label, w, _ in data}
        sources = {label: info for label, _, info in data}
    results = {f"{a}_minus_{b}": compare_recordings(waves[a], waves[b])
               for a, b in (("Warner", "Nonesuch"), ("Nonesuch", "Warner"))}
    filter_controls = {} if args.final_product else {f"{a}_minus_{b}": reference_energy_control(waves[a], waves[b])
                       for a, b in (("Warner", "Nonesuch"), ("Nonesuch", "Warner"),
                                    ("Warner", "Warner"), ("Nonesuch", "Nonesuch"))}
    controls = {}
    for label, path in waves.items():
        sources[label]["active_span_45db_s"] = active_span(path)
        controls[f"{label}_self"] = compare_recordings(path, path)
    diagnostic = {} if args.final_product else {f"{a}_minus_{b}": window_evidence(waves[a], waves[b])
                  for a, b in (("Warner", "Warner"), ("Warner", "Nonesuch"), ("Nonesuch", "Warner"))}
    a = sources["Warner"]["active_span_45db_s"]
    b = sources["Nonesuch"]["active_span_45db_s"]
    ratio = (a[1] - a[0]) / (b[1] - b[0])
    # A duration difference alone might be a mastering-speed change. Try both
    # a pitch-preserving stretch and a sample-speed change before interpreting it.
    with TemporaryDirectory(dir=CACHE / cache_label) as tmp:
        for name, filt in (("pitch_preserved", f"atempo={ratio:.10f}"),
                           ("tape_speed", f"asetrate={round(44100 * ratio)},aresample=44100")):
            test = f"{tmp}/{name}.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(waves["Warner"]), "-af", filt,
                            "-c:a", "pcm_s16le", test], check=True)
            controls[name] = {"filter": filt, "result": compare_recordings(test, waves["Nonesuch"])}
        for label, reference in waves.items():
            for offset in (0, 0.5):
                lossy = f"{tmp}/{label}-{offset}.m4a"
                decoded = f"{tmp}/{label}-{offset}.wav"
                command = ["ffmpeg", "-v", "error", "-nostdin", "-i", str(reference)]
                if offset:
                    command += ["-af", "adelay=500:all=1"]
                subprocess.run([*command, "-c:a", "aac", "-b:a", "128k", lossy], check=True)
                decode_audio(lossy, decoded, 0, None)
                key = f"{label}_second_aac128_plus_{offset}s"
                controls[key] = {"result": compare_recordings(decoded, reference),
                                 "known_time_waveform": known_clock_check(decoded, reference, offset)}
                if not args.final_product:
                    filter_controls[key] = reference_energy_control(decoded, reference)
                    if label == "Warner":
                        diagnostic[key] = window_evidence(decoded, reference)
    if args.final_product:
        record = json.loads(out.read_text())
        record["final_product"] = {
            "commit": "1f0d72b33093aa4330144e811a47f4b49dc04172",
            "sources": sources, "comparisons": results, "controls": controls,
            "downloaded_waveforms_same_as_before": {
                label: sources[label]["decoded_wav_sha256"] == record["sources"][label]["decoded_wav_sha256"]
                for label in LABELS},
        }
    else:
        record = {"scope": "delivery and waveform timing only", "input_commit": "984e1ca84c7d5e1a7a00c711f538f9f6c41f6121",
                  "sources": sources, "comparisons": results, "controls": controls, "window_evidence": diagnostic,
                  "reference_energy_control": filter_controls}
    out.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    for key, result in results.items():
        print(key, result["status"], len(result["anchors"]), result.get("offset_seconds"), result.get("rate_difference_ppm"))


if __name__ == "__main__":
    main()
