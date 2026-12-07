"""Command-line entry point for interactive and scripted transcription."""

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from fractions import Fraction
from importlib.metadata import version
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory
from time import perf_counter

from .paths import MUSIC
from .source import acquire, decode_audio

DEFAULT_OUTPUT = MUSIC / "Piano Scribe"
DEFAULT_REFERENCES = MUSIC / "Piano Scribe References"


def _seconds(value: str) -> float:
    try:
        parts = value.split(":")
        if not 1 <= len(parts) <= 3:
            raise ValueError
        units = [int(part) for part in parts[:-1]] + [float(parts[-1])]
        if any(not math.isfinite(n) or n < 0 for n in units) or any(n >= 60 for n in units[1:]):
            raise ValueError
        return sum(n * 60 ** i for i, n in enumerate(reversed(units)))
    except ValueError:
        raise argparse.ArgumentTypeError("초 또는 분:초 형식으로 입력하세요.") from None


def _beat_scale(value: str) -> float:
    try:
        scale = float(Fraction(value))
        if not math.isfinite(scale) or scale <= 0:
            raise ValueError
        return scale
    except (ValueError, ZeroDivisionError, OverflowError):
        raise argparse.ArgumentTypeError("박 단위 배율은 2, 1/2, 2/3과 같은 양수로 입력하세요.") from None


def _publish(staging: Path, parent: Path, title: str) -> Path:
    # Leave headroom for the suffix on filesystems with a 255-byte name limit.
    name = re.sub(r'[/\\:\x00-\x1f\x7f]', " ", title)
    if sys.platform == "win32":
        name = re.sub(r'[<>"|?*]', " ", name)
    name = " ".join(name.split())
    name = unicodedata.normalize("NFC", name).encode()[:160].decode(errors="ignore").strip(" .") or "Piano"
    if sys.platform == "win32" and PureWindowsPath(name).is_reserved():
        name = "_" + name
    index = 1
    while True:
        dest = parent / (name if index == 1 else f"{name} ({index})")
        try:
            # Windows rename fails atomically if another run already owns this name.
            # POSIX rename may replace an empty directory, so reserve the name first.
            if sys.platform == "win32":
                staging.rename(dest)
                return dest
            dest.mkdir()
            break
        except FileExistsError:
            index += 1
    try:
        staging.replace(dest)
    except OSError:
        dest.rmdir()
        raise
    return dest


def _open_pdf(pdf: Path) -> bool:
    try:
        if sys.platform == "win32":
            os.startfile(pdf)
            return True
        opener = "/usr/bin/open" if sys.platform == "darwin" else "xdg-open"
        return subprocess.run([opener, str(pdf)], check=False).returncode == 0
    except OSError:
        return False


def _work(args) -> Path:
    from .notation import validate_hints, write_score

    validate_hints(args.bpm, args.meter, args.beat_scale)
    if args.duration == 0:
        raise ValueError("구간 길이는 0초보다 커야 합니다.")
    if args.title is not None and not args.title.strip():
        raise ValueError("악보에 표시할 제목을 입력하세요.")
    reference = args.reference.expanduser() if args.reference else None
    explicit_timing = args.bpm is not None or args.meter is not None or args.beat_scale not in (None, 1)
    if reference is not None and explicit_timing:
        raise ValueError("참조 악보의 박자와 마디를 쓰려면 --bpm, --meter, --beat-scale을 생략하세요.")
    if reference is None and not args.no_reference and not explicit_timing and DEFAULT_REFERENCES.is_dir():
        reference = DEFAULT_REFERENCES
    output = args.output.expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)
    timings = {}
    with TemporaryDirectory(prefix=".piano-scribe-", dir=output) as scratch:
        workspace = Path(scratch)
        result = workspace / "result"
        result.mkdir()
        print("[1/4] 입력 연주를 가져옵니다.", file=sys.stderr, flush=True)
        started = perf_counter()
        src = acquire(args.source.strip(), workspace)
        title = " ".join((args.title or src.title).split())
        midi = result / "performance.mid"
        audio_seconds = None
        input_quality = None
        if src.is_midi:
            if args.timing_reference is not None:
                raise ValueError("--timing-reference에는 비교할 두 연주 음원이 필요합니다.")
            if args.compare_rubato:
                raise ValueError("--compare-rubato에는 피아노 오디오 또는 영상이 필요합니다.")
            if args.start or args.duration is not None:
                raise ValueError("구간 선택은 오디오와 영상에 적용됩니다. MIDI는 곡 전체를 사용하세요.")
            shutil.copyfile(src.path, midi)
            timings["input"] = perf_counter() - started
            print("[2/4] 입력 MIDI의 연주 음표를 사용합니다.", file=sys.stderr, flush=True)
        else:
            wav = workspace / "piano.wav"
            input_quality = {}
            audio_seconds = decode_audio(src.path, wav, args.start, args.duration, quality=input_quality)
            if src.delivery:
                input_quality["youtube_format"] = src.delivery
            if args.timing_reference is not None:
                from .recording_clock import compare_recordings

                other = args.timing_reference.expanduser().resolve()
                comparison_wav = workspace / "timing-reference.wav"
                try:
                    reference_quality = {}
                    decode_audio(other, comparison_wav, 0, None, quality=reference_quality)
                    clock = compare_recordings(wav, comparison_wav,
                                               input_quality["presentation_clock"]["decoded_zero_source_seconds"],
                                               reference_quality["presentation_clock"]["decoded_zero_source_seconds"])
                except (OSError, ValueError, subprocess.SubprocessError) as exc:
                    clock = {"status": "unavailable", "error": str(exc)}
                clock["reference"] = str(other)
                input_quality["recording_comparison"] = clock
                descriptions = {
                    "consistent": "같은 연주의 대응 구간에서 시간축이 일치합니다.",
                    "constant_offset": "같은 연주의 두 음원에서 고정된 시작 시각 차이가 측정됐습니다.",
                    "rate_difference": "같은 연주의 두 음원에서 시간이 흐를수록 시각 차이가 누적됩니다.",
                    "local_timing_change": "같은 파형이 있는 구간 사이에서 두 음원의 시각 차이가 달라집니다.",
                    "unverified": "두 음원에서 같은 테이크임을 확인할 파형이 충분하지 않습니다.",
                    "unavailable": "비교 음원을 읽을 수 없습니다. 상세 오류를 보고서에 기록했습니다.",
                }
                print("시간축 대조 · " + descriptions[clock["status"]], file=sys.stderr)
            for warning in input_quality["warnings"]:
                print("입력 음원 · " + warning, file=sys.stderr)
            timings["input"] = perf_counter() - started
            print(f"[2/4] {audio_seconds:.1f}초 연주의 음과 페달을 검출합니다.", file=sys.stderr, flush=True)
            started = perf_counter()
            from .transcription import transcribe
            transcribe(wav, midi)
            timings["transcription"] = perf_counter() - started

        print("[3/4] 양손과 박자를 분석하고 MusicXML을 작성합니다.", file=sys.stderr, flush=True)
        started = perf_counter()
        xml = result / "score.musicxml"
        diagnostics, match = None, None
        if reference is not None:
            from .reference import reference_score
            diagnostics, match = reference_score(midi, reference, xml, title)
        catalogue = None
        if (diagnostics is None and args.reference is None and not args.no_reference and not explicit_timing
                and not (match and match.get("ambiguous_files"))):
            from .catalogue import catalogue_score
            diagnostics, catalogue = catalogue_score(midi, xml, title, workspace)
        if diagnostics is None:
            diagnostics = write_score(midi, xml, title=title, bpm=args.bpm, meter=args.meter, beat_scale=args.beat_scale)
        diagnostics["mode"] = "hinted" if explicit_timing else "blind"
        if match and match["accepted"]:
            diagnostics["mode"] = "reference-assisted"
        if catalogue is not None:
            diagnostics["catalogue"] = catalogue
            if catalogue["accepted"]:
                diagnostics["mode"] = "catalogue-assisted"
            elif catalogue.get("ambiguous_files"):
                diagnostics["warnings"].append("공개 판본끼리 박 위치가 달라 연주에서 직접 박자를 추정했습니다.")
            elif catalogue.get("engraving_errors"):
                diagnostics["warnings"].append("일치한 공개 판본의 조판 오류로 연주에서 직접 박자를 추정했습니다.")
            elif catalogue["unavailable"]:
                diagnostics["warnings"].append("후보 공개 악보를 사용할 수 없어 연주에서 직접 박자를 추정했습니다.")
        if match is not None:
            diagnostics["reference"] = match
            if match.get("ambiguous_files"):
                diagnostics["warnings"].append("연주와 비슷하게 일치하는 악보들의 박 위치가 달라 자동 채보했습니다.")
            elif args.reference and not match["accepted"]:
                diagnostics["warnings"].append("연주 전체와 일치하는 참조 악보를 찾지 못해 자동 채보했습니다.")
        timings["notation"] = perf_counter() - started
        print("[4/4] PDF를 조판합니다.", file=sys.stderr, flush=True)
        started = perf_counter()
        from .render import write_generated_pdf
        pages = write_generated_pdf(xml, result / "score.pdf", title=title)
        repeat_layout = diagnostics.get("repeat_layout")
        if repeat_layout and not repeat_layout["folded"]:
            from .practice import write_first_visits

            practice_title = f"{title} · 각 마디 첫 연주"
            practice_xml = result / "practice.musicxml"
            try:
                practice = write_first_visits(xml, practice_xml, repeat_layout["measure_visits"], practice_title)
                if practice:
                    practice["pdf_pages"] = write_generated_pdf(practice_xml, result / "practice.pdf", title=practice_title)
                    diagnostics["practice_score"] = practice
            except (ValueError, RuntimeError) as exc:
                practice_xml.unlink(missing_ok=True)
                diagnostics["warnings"].append(f"각 마디의 첫 연주를 모은 연습보 조판에 실패했습니다. {exc}")
        timings["pdf"] = perf_counter() - started
        comparison = None
        if args.compare_rubato:
            from .audio_score import write_audio_score

            print("Rubato로 같은 음원에서 비교용 악보를 생성합니다.", file=sys.stderr, flush=True)
            started = perf_counter()
            extra_xml = result / "rubato.musicxml"
            extra_pdf = result / "rubato.pdf"
            compare_title = f"{title} · Rubato"
            try:
                comparison = write_audio_score(wav, extra_xml, compare_title)
                comparison["pdf_pages"] = write_generated_pdf(extra_xml, extra_pdf, title=compare_title)
            except Exception as exc:  # noqa: BLE001 - comparison failure must preserve the primary PDF
                extra_xml.unlink(missing_ok=True)
                extra_pdf.unlink(missing_ok=True)
                comparison = {"engine": "Rubato", "error": str(exc)}
                diagnostics["warnings"].append(f"Rubato 비교용 악보 생성에 실패했습니다. {exc}")
            timings["rubato_comparison"] = perf_counter() - started
        report = {
            "title": title, "source": src.origin, "source_title": src.title,
            "audio_seconds": audio_seconds, "start_seconds": args.start,
            "requested_duration": args.duration, "requested_bpm": args.bpm, "requested_meter": args.meter,
            "requested_beat_scale": args.beat_scale,
            "acoustic_model": None if src.is_midi else "Transkun V2 (2.0.pt)",
            "notation": diagnostics, "pdf_pages": pages,
            "elapsed_seconds": {key: round(t, 2) for key, t in timings.items()},
            "versions": {p: version(p) for p in ("piano-scribe", "transkun", "duet-score", "music21",
                                                 "rapidfuzz", "verovio", "yt-dlp")},
        }
        if comparison is not None:
            report["rubato_comparison"] = comparison
            if comparison.get("version"):
                report["versions"]["rubato-transcription"] = comparison["version"]
        if input_quality is not None:
            report["input_quality"] = input_quality
        (result / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        folder = _publish(result, output, title)
    amount = f"{diagnostics['score_notes']}음"
    if diagnostics.get("shared_key_heads"):
        amount = f"타건 {diagnostics['input_notes']}회 · 성부에 적힌 음표 {diagnostics['score_notes']}개"
    print(f"완료 · {amount} · {diagnostics['measures']}마디 · {pages}쪽", file=sys.stderr)
    if catalogue and catalogue["accepted"]:
        edition = catalogue["source"]
        print(f"대조 판본 · {edition['collection']} · {edition['title']}", file=sys.stderr)
    if comparison and "pdf_pages" in comparison:
        print(f"Rubato 비교 악보  {folder / 'rubato.pdf'}", file=sys.stderr)
    if diagnostics.get("practice_score"):
        print(f"각 마디의 첫 연주를 담은 연습보  {folder / 'practice.pdf'}", file=sys.stderr)
    for warning in diagnostics.get("warnings", []):
        print(f"채보 참고 · {warning}", file=sys.stderr)
    if diagnostics.get("warnings") or diagnostics.get("review"):
        print(f"박자·표기 검토 정보  {folder / 'report.json'}", file=sys.stderr)
    return folder / "score.pdf"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="YouTube 또는 로컬 피아노 독주를 PDF 악보로 변환합니다.")
    parser.add_argument("source", nargs="?", help="YouTube 영상 링크, 오디오·영상 또는 MIDI 파일")
    parser.add_argument("-o", "--output", type=Path, default=DEFAULT_OUTPUT, help="곡별 폴더를 만들 위치 (기본값 %(default)s)")
    parser.add_argument("--title", help="악보 제목 (기본값은 영상 제목 또는 파일 이름)")
    parser.add_argument("--bpm", type=float, help="첫 음에서 시작하는 고정 템포, 4분음표 기준 BPM")
    parser.add_argument("--meter", help="박자표 (3/4 또는 6/8 등)")
    parser.add_argument("--beat-scale", type=_beat_scale, help="추정한 악보의 박 길이 배율 (2, 1/2, 2/3 등). 루바토를 유지합니다.")
    refs = parser.add_mutually_exclusive_group()
    refs.add_argument("--reference", type=Path, help="음열을 대조할 MusicXML/MXL 또는 Humdrum KERN 파일이나 폴더")
    refs.add_argument("--no-reference", action="store_true", help="로컬 보관함과 공개 악보 검색을 끄고 연주만으로 채보")
    parser.add_argument("--start", type=_seconds, default=0.0, help="시작 시각, 초 또는 분:초")
    parser.add_argument("--duration", type=_seconds, help="변환할 구간의 길이, 초 또는 분:초")
    parser.add_argument("--timing-reference", type=Path, metavar="음원",
                        help="같은 테이크의 로컬 음원과 대조해 시작 시각·속도·구간별 차이를 보고")
    parser.add_argument("--compare-rubato", action="store_true",
                        help="같은 음원을 Rubato로도 채보해 비교용 rubato.pdf와 MusicXML 저장")
    parser.add_argument("--open", action="store_true", help="완료 후 기본 PDF 뷰어로 열기")
    parser.add_argument("--debug", action="store_true", help="오류 발생 시 전체 진단 출력")
    args = parser.parse_args(argv)
    try:
        if args.source is None:
            if not sys.stdin.isatty():
                parser.error("YouTube 링크 또는 로컬 파일 경로를 지정하세요.")
            args.source = input("YouTube 연주 링크 또는 파일 경로를 입력하세요\n> ").strip()
        if not args.source:
            raise ValueError("연주 링크 또는 파일 경로를 입력하세요.")
        pdf = _work(args)
    except (KeyboardInterrupt, EOFError):
        print("\n취소했습니다.", file=sys.stderr)
        return 130
    except Exception as exc:
        if args.debug:
            raise
        print(f"오류 · {exc}", file=sys.stderr)
        return 1
    print(pdf, flush=True)
    if args.open and not _open_pdf(pdf):
        print(f"PDF를 저장했습니다. 기본 PDF 뷰어를 열 수 없어 파일 경로를 표시합니다. {pdf}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
