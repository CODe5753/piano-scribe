"""Run actual FFmpeg encodes and the unmodified piano-scribe CLI on two complete SMD performances."""

import argparse
import hashlib
import itertools
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".benchmark-cache/quality-stress"
DATA = ROOT / ".benchmark-cache/third-lockbox"
PIECES = {"Chopin": 2, "Bach": 3}
RATE = 44_100
DRIFT_RATE = 44_320
CUT_START = 40
CUT_END = 44
PACKET_STOP = 40.70
VARIANTS = ("original", "opus", "aac", "lead", "drift", "cut", "repeat", "low", "positive", "antiphase",
            "near-antiphase", "packet-gap")
DECODE_CONTROLS = ("phase-switch", "packet-drift")


def sha(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def mapped(t, variant):
    t = np.asarray(t, dtype=float)
    if variant == "lead":
        return t + 1.5
    if variant == "drift":
        return t * RATE / DRIFT_RATE
    if variant == "cut":
        return np.where(t < CUT_START, t, np.where(t < CUT_END, np.nan, t - (CUT_END - CUT_START)))
    if variant == "repeat":
        return np.where(t < CUT_END, t, t + CUT_END - CUT_START)
    if variant == "packet-gap":
        return np.where((t >= CUT_START) & (t < PACKET_STOP), np.nan, t)
    return t


def encode(original, variant, path):
    cfg = {
        "opus": ["-c:a", "libopus", "-b:a", "128k", "-vbr", "on", "-ar", "48000"],
        "aac": ["-c:a", "aac", "-b:a", "128k"],
        "lead": ["-af", "adelay=1500:all=1"],
        "drift": ["-af", f"asetrate={DRIFT_RATE},aresample={RATE}"],
        "low": ["-af", "lowpass=f=2400", "-ar", "12000", "-ac", "1", "-c:a", "aac", "-b:a", "24k"],
        "packet-gap": ["-af", "asetnsamples=n=441:p=0,aselect='not(between(n,4000,4069))'", "-c:a", "pcm_s16le"],
        "packet-drift": ["-af", "asetnsamples=n=441:p=0,asetpts=PTS*1.005", "-c:a", "pcm_s16le"],
        "phase-switch": ["-af", "pan=mono|c0=0.5*c0+0.5*c1,aeval=exprs='val(0)|if(between(t,35,55),-val(0),val(0))':c=stereo"],
    }
    if variant in ("positive", "antiphase", "near-antiphase"):
        gain = {"positive": 1, "antiphase": -1, "near-antiphase": -0.98}[variant]
        args = ["-af", f"pan=mono|c0=0.5*c0+0.5*c1,pan=stereo|c0=c0|c1={gain}*c0"]
    elif variant in ("cut", "repeat"):
        left_end = CUT_START if variant == "cut" else CUT_END
        right_start = CUT_END if variant == "cut" else CUT_START
        args = ["-filter_complex", (f"[0:a]asplit=2[l][r];[l]atrim=end_sample={left_end * RATE},asetpts=PTS-STARTPTS[a];"
                f"[r]atrim=start_sample={right_start * RATE},asetpts=PTS-STARTPTS[b];[a][b]concat=n=2:v=0:a=1[out]"),
                "-map", "[out]"]
    else:
        args = cfg[variant]
    if path.suffix == ".wav":
        args += ["-c:a", "pcm_s16le"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-nostdin", "-i", str(original), *args, str(path)], check=True)
    return args


def decoded(path):
    stream = subprocess.check_output(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-ar", "8000",
                                      "-ac", "2", "-c:a", "pcm_f32le", "-f", "f32le", "-"])
    return np.frombuffer(stream, dtype="<f4").reshape(-1, 2)


def pcm_sha(path):
    command = ["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-ar", "44100", "-ac", "2",
               "-c:a", "pcm_s16le", "-f", "s16le", "-"]
    with subprocess.Popen(command, stdout=subprocess.PIPE) as process:
        with process.stdout as raw:
            result = hashlib.file_digest(raw, "sha256").hexdigest()
        if process.wait():
            raise RuntimeError("Could not verify the decoded stereo waveform.")
    return result


def inspect(original, generated, variant):
    metadata = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                          "stream=codec_name,channels,sample_rate,start_time,duration:format=duration,bit_rate",
                          "-of", "json", str(generated)]))
    waveform = decoded(generated)
    l, r = waveform.T
    mono = waveform.mean(axis=1)
    frequencies, power = signal.welch(l, fs=8000, nperseg=1024)
    high_band = float(np.sum(power[frequencies >= 2800]) / max(np.sum(power[frequencies >= 50]), 1e-20))
    gold = original.mean(axis=1)
    clocks = []
    for t in (8, 26, 52, 74, 98, 107):
        presentation = float(mapped(t, variant))
        # With a timestamp hole, the simple PCM pipe above concatenates the available samples.
        offset = presentation - (PACKET_STOP - CUT_START if variant == "packet-gap" and t >= PACKET_STOP else 0)
        delta = np.arange(-1600, 1600) / 8000
        speed = DRIFT_RATE / RATE if variant == "drift" else 1
        a = np.interp((t + delta * speed) * 8000, np.arange(len(gold)), gold)
        center = round(offset * 8000)
        b = mono[center - 2400:center + 2400]
        energy = np.sqrt(np.sum(a * a) * signal.convolve(b.astype(float) ** 2, np.ones(len(a)), mode="valid"))
        if energy.max() < 1e-8:
            continue
        similarity = signal.correlate(b, a, mode="valid", method="fft") / np.maximum(1e-12, energy)
        k = int(np.argmax(similarity))
        clocks.append({"source_s": t, "predicted_s": offset, "presentation_time_s": presentation,
                       "observed_minus_predicted_ms": (k - 800) / 8,
                       "correlation": round(float(similarity[k]), 4)})
    holes = []
    if variant == "packet-gap":
        packets = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a:0",
                       "-show_entries", "packet=pts_time,duration_time", "-of", "json", str(generated)]))["packets"]
        for a, b in itertools.pairwise(packets):
            previous_end = round(float(a["pts_time"]) + float(a["duration_time"]), 5)
            next_start = float(b["pts_time"])
            if next_start - previous_end > 0.005:
                holes.append([previous_end, next_start])
    return {"stream": metadata["streams"][0], "container": metadata["format"], "sha256": sha(generated),
            "stereo_pcm_44100_s16le_sha256": pcm_sha(generated),
            "concatenated_pcm_s": len(mono) / 8000, "packet_holes_seconds": holes,
            "left_power_fraction_2p8_to_4khz_over_50hz_to_4khz": high_band,
            "left_rms": float(np.sqrt(np.mean(l ** 2))), "right_rms": float(np.sqrt(np.mean(r ** 2))),
            "stereo_correlation": round(float(np.corrcoef(l, r)[0, 1]), 6),
            "arithmetic_mono_rms": float(np.sqrt(np.mean(mono ** 2))), "waveform_landmarks": clocks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Frozen source directory containing piano_scribe")
    parser.add_argument("--label", required=True)
    parser.add_argument("--piece", choices=PIECES, required=True)
    parser.add_argument("--variants", nargs="+", choices=VARIANTS, default=VARIANTS)
    parser.add_argument("--with-timing-reference", action="store_true",
                        help="Give a candidate CLI the same unedited performance for an independent clock check.")
    parser.add_argument("--verify-waveforms", action="store_true",
                        help="Re-encode completed cases and save the verified decoded PCM digest.")
    args = parser.parse_args()
    original = DATA / f"w{PIECES[args.piece]}.wav"
    observed = decoded(original)
    record = CACHE / args.label / args.piece
    record.mkdir(exist_ok=True, parents=True)
    output = ROOT / "outputs/accuracy-v05/stress" / args.label
    output.mkdir(exist_ok=True, parents=True)
    env = dict(os.environ, PYTHONPATH=str(args.source.resolve()), OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="2")
    for variant in args.variants:
        evidence = record / f"{variant}.json"
        if evidence.exists() and not args.verify_waveforms:
            continue
        ext = {"opus": "webm", "aac": "m4a", "low": "m4a", "packet-gap": "mka"}.get(variant, "wav")
        path = original if variant == "original" else record / f"{variant}.{ext}"
        enc = [] if variant == "original" else encode(original, variant, path)
        acoustic = inspect(observed, path, variant)
        if args.verify_waveforms:
            try:
                previous = json.loads(evidence.read_text())
                old = previous["inspection"]
                for key in ("stream", "container", "left_rms", "right_rms", "arithmetic_mono_rms", "stereo_correlation"):
                    if old[key] != acoustic[key]:
                        raise ValueError(f"Re-encoding changed {variant}: {key}")
                old["stereo_pcm_44100_s16le_sha256"] = acoustic["stereo_pcm_44100_s16le_sha256"]
                old["left_power_fraction_2p8_to_4khz_over_50hz_to_4khz"] = acoustic["left_power_fraction_2p8_to_4khz_over_50hz_to_4khz"]
                old["reencoded_container_sha256"] = acoustic["sha256"]
                evidence.write_text(json.dumps(previous, ensure_ascii=False, indent=2) + "\n")
            finally:
                if path != original:
                    path.unlink(missing_ok=True)
            continue
        title = f"{args.piece} - {variant}"
        folder = output / title
        logfile = record / f"{variant}.log"
        try:
            if (folder / "report.json").is_file():
                status = 0
            else:
                with logfile.open("w") as stream:
                    cmd = [sys.executable, "-m", "piano_scribe.cli", str(path), "--title", title, "-o", str(output)]
                    if args.with_timing_reference:
                        cmd.extend(["--timing-reference", str(original)])
                    status = subprocess.run(cmd, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                            check=False).returncode
            error = logfile.read_text(errors="replace").splitlines()[-1:] if status else []
            evidence.write_text(json.dumps({"piece": args.piece, "variant": variant, "label": args.label, "sha_source": sha(original),
                                          "ffmpeg_args": enc, "inspection": acoustic, "status": status, "error": error,
                                          "output": str(folder.relative_to(ROOT))}, ensure_ascii=False, indent=2) + "\n")
            print(args.piece, variant, status, flush=True)
        finally:
            if path != original:
                path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
