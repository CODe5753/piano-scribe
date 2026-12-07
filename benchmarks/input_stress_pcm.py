"""Verify the actual 44.1 kHz mono model input across two frozen versions without running Transkun."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from input_stress import CACHE, DATA, DECODE_CONTROLS, PIECES, VARIANTS, encode, sha

PROBE = """
import hashlib,json,sys,wave
from pathlib import Path
from piano_scribe.source import decode_audio
src,dst=map(Path,sys.argv[1:3])
frame_info={}
if 'quality' in __import__('inspect').signature(decode_audio).parameters:
    decode_audio(src,dst,0,None,quality=frame_info)
else:
    decode_audio(src,dst,0,None)
with wave.open(str(dst),'rb') as wavefile:
    digest=hashlib.sha256()
    while block:=wavefile.readframes(262144):
        digest.update(block)
    total=wavefile.getnframes()
result={'mono_pcm_sha256':digest.hexdigest(),'samples':total,'input_quality':frame_info}
if len(sys.argv)>3:
    from piano_scribe.recording_clock import compare_recordings
    ref=dst.with_name('clock-reference.wav')
    decode_audio(Path(sys.argv[3]),ref,0,None)
    result['recording_comparison']=compare_recordings(dst,ref)
print(json.dumps(result))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--piece", choices=PIECES, required=True)
    parser.add_argument("--variants", nargs="+", choices=VARIANTS + DECODE_CONTROLS, required=True)
    parser.add_argument("--comparison-label", default="model-pcm")
    parser.add_argument("--with-clock", action="store_true", help="Also execute the final timing comparison against the unedited recording.")
    args = parser.parse_args()
    audit = CACHE / args.comparison_label / args.piece
    audit.mkdir(exist_ok=True, parents=True)
    original = DATA / f"w{PIECES[args.piece]}.wav"
    for variant in args.variants:
        with TemporaryDirectory(dir=audit) as tmp:
            directory = Path(tmp)
            ext = {"opus": "webm", "aac": "m4a", "low": "m4a", "packet-gap": "mka", "packet-drift": "mka"}.get(variant, "wav")
            path = original
            if variant != "original":
                path = directory / f"{variant}.{ext}"
                encode(original, variant, path)
            info = {}
            for name, source in (("previous", args.before), ("final", args.after)):
                env = dict(os.environ, PYTHONPATH=str(source.resolve()))
                command = [sys.executable, "-c", PROBE, str(path), str(directory / "mono.wav")]
                if args.with_clock and name == "final":
                    command.append(str(original))
                info[name] = json.loads(subprocess.check_output(command, env=env, text=True))
                info[name]["source_py_sha256"] = sha(source / "piano_scribe/source.py")
            info["identical_mono_pcm"] = info["previous"]["mono_pcm_sha256"] == info["final"]["mono_pcm_sha256"]
            (audit / f"{variant}.json").write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n")
            print(args.piece, variant, info["identical_mono_pcm"], info["final"]["samples"], flush=True)


if __name__ == "__main__":
    main()
