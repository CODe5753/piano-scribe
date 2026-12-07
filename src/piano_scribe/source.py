"""Acquire one performance and decode it to the acoustic model's input format."""

import math
import re
import shutil
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .input_quality import presentation_clock, stereo_mix, stream_info, waveform_levels

SAMPLE_RATE = 44_100
YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}


@dataclass(frozen=True)
class Source:
    path: Path
    title: str
    origin: str
    is_midi: bool = False
    delivery: dict | None = None


def youtube_url(value: str) -> str | None:
    """Return a canonical single-video URL, or None for a local file path."""
    if value.split("/", 1)[0].lower() in YOUTUBE_HOSTS | {"youtu.be", "www.youtu.be"}:
        value = "https://" + value
    if "://" not in value:
        return None
    url = urlsplit(value)
    if url.scheme not in {"https", "http"}:
        raise ValueError("YouTube의 https 영상 링크 또는 로컬 파일 경로를 입력하세요.")
    path = url.path.strip("/").split("/")
    video_id = ""
    if url.hostname in {"youtu.be", "www.youtu.be"} and len(path) == 1:
        video_id = path[0]
    elif url.hostname in YOUTUBE_HOSTS:
        if path == ["watch"]:
            video_id = parse_qs(url.query).get("v", [""])[0]
        elif len(path) == 2 and path[0] in {"shorts", "embed", "live"}:
            video_id = path[1]
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise ValueError("YouTube에서 연주 영상 하나를 열고 그 링크를 복사하세요.")
    return "https://www.youtube.com/watch?v=" + video_id


def _exclude_live(info: dict, *, incomplete: bool) -> str | None:
    if info.get("live_status") in {"is_live", "is_upcoming", "post_live"}:
        raise ValueError("종료 후 다시 볼 수 있는 녹화 영상을 선택하세요.")
    return None


def acquire(value: str, directory: Path) -> Source:
    url = youtube_url(value)
    if url is None:
        path = Path(value).expanduser().resolve()
        if not path.is_file():
            raise ValueError(f"입력 파일을 찾을 수 없습니다. {path}")
        return Source(path, path.stem, str(path), path.suffix.lower() in {".mid", ".midi"})

    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadError

    options = {
        "format": "bestaudio/best",
        "noplaylist": True,
        "paths": {"home": str(directory)},
        "outtmpl": "media.%(ext)s",
        "match_filter": _exclude_live,
        "quiet": True,
        "noprogress": True,
        "socket_timeout": 30,
        "retries": 3,
        "fragment_retries": 3,
        "skip_unavailable_fragments": False,
        "logtostderr": True,
    }
    first_failure = ""
    for direct in (False, True):
        if direct:
            # A different format must never resume the failed format's .part file.
            options.update(format="bestaudio[protocol=https]/best[protocol=https]", outtmpl="direct.%(ext)s")
        try:
            with YoutubeDL(options) as client:
                info = client.extract_info(url, download=True)
                if not info:
                    raise ValueError("YouTube에서 다운로드할 오디오를 찾지 못했습니다.")
                path = Path(client.prepare_filename(info))
            break
        except DownloadError as exc:
            if direct:
                raise ValueError(f"YouTube 오디오를 받지 못했습니다. 첫 다운로드 오류 · {first_failure}\n단일 파일 오류 · {exc}") from exc
            # Native HLS can raise a plain HTTP error when a fragment is missing.
            first_failure = str(exc)
    if not path.is_file():
        raise ValueError("YouTube 다운로드가 완료되지 않았습니다.")
    delivery = {key: info.get(key) for key in
                ("id", "format_id", "format_note", "acodec", "asr", "audio_channels", "abr",
                 "language", "protocol", "duration")}
    delivery["retried_as_direct_file"] = direct
    return Source(path, str(info.get("title") or info["id"]), url, delivery=delivery)


def decode_audio(source: Path, wav_path: Path, start: float, duration: float | None, *,
                 quality: dict | None = None) -> float:
    if not math.isfinite(start) or start < 0:
        raise ValueError("시작 시각은 0초 이상이어야 합니다.")
    if duration is not None and (not math.isfinite(duration) or duration <= 0):
        raise ValueError("구간 길이는 0초보다 커야 합니다.")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg를 찾을 수 없습니다. FFmpeg를 설치하고 ffmpeg 실행 파일이 PATH에 있는지 확인하세요.")
    command = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error"]
    if start:
        command.extend(["-ss", str(start)])
    command.extend(["-i", str(source)])
    if duration is not None:
        command.extend(["-t", str(duration)])
    stream = stream_info(source)
    clock = presentation_clock(source, stream, start, duration)
    mix = stereo_mix(command) if stream.get("channels") == 2 else {"mode": "standard"}
    filters = []
    warnings = []
    if mix["mode"] in {"left", "right"}:
        channel = 0 if mix["mode"] == "left" else 1
        filters.append(f"pan=mono|c0=c{channel}")
        warnings.append("좌우 채널을 합치면 피아노 소리가 상쇄되어 한 채널의 신호로 채보했습니다.")
    elif mix.get("cancelling_windows", 0) >= 2:
        warnings.append("일부 구간에서 좌우 채널을 합칠 때 소리가 약해집니다.")
    source_onset = (stream.get("stream_start_seconds") or 0) - (stream.get("container_start_seconds") or 0)
    leading = max(0., source_onset - start)
    pad_lead = 0.050 <= leading <= 5.
    clock["leading_audio_offset_seconds"] = round(leading, 6)
    clock["decoded_zero_source_seconds"] = start if pad_lead else max(start, source_onset)
    clock["decode_policy"] = "sample_clock"
    if (clock.get("gap_count") and not clock["overlap_count"] and not clock["clock_divergence"]
            and clock["positive_gap_seconds"] <= 5):
        # Limit padding for damaged files. Soft time stretching is disabled.
        # On a seek inside a known gap, the first decoded sample may start later.
        pad_start = any(e["at_source_seconds"] <= start < e["at_source_seconds"] + e["delta_seconds"]
                        for e in clock["events"])
        first_pts = ":first_pts=0" if pad_start or pad_lead else ""
        filters.append("aresample=async=1:min_hard_comp=0.05:max_soft_comp=0" + first_pts)
        clock["decode_policy"] = "fill_timestamp_gaps"
        warnings.append(f"오디오 타임스탬프의 빈 구간 {clock['gap_count']}곳을 무음으로 두어 이후 타건 시각을 보존했습니다.")
    elif clock["status"] == "discontinuities":
        warnings.append("오디오 타임스탬프가 불연속입니다. 재생 시각과 샘플 시각을 대조할 위치를 보고서에 기록했습니다.")
    if pad_lead:
        if clock["decode_policy"] != "fill_timestamp_gaps":
            filters.append("aresample=first_pts=0")
        warnings.append(f"컨테이너에서 오디오가 늦게 시작해 앞의 {leading:.3f}초를 무음으로 보존했습니다.")
    elif leading > 5:
        warnings.append(f"디코딩한 오디오의 시작 위치는 원본 시각 {source_onset:.3f}초입니다.")
    if clock.get("clock_divergence"):
        warnings.append("연속된 프레임의 재생 시각과 샘플 수 사이에 누적 차이가 있습니다. 채보에는 샘플 시각을 사용했습니다.")
    if filters:
        command.extend(["-af", ",".join(filters)])
    command.extend(["-map", "0:a:0", "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE),
                    "-c:a", "pcm_s16le", "-y", str(wav_path)])
    result = subprocess.run(command, check=False, capture_output=True, text=True, errors="replace")
    if result.returncode:
        raise ValueError(f"오디오 디코딩에 실패했습니다. {result.stderr.strip()}")
    if result.stderr.strip():
        warnings.append("디코더가 복구 가능한 오류를 보고했습니다. 원본의 해당 구간을 확인하세요.")
    with wave.open(str(wav_path), "rb") as audio:
        seconds = audio.getnframes() / audio.getframerate()
    if seconds == 0:
        raise ValueError("선택한 구간에 오디오가 없습니다. 시작 시각과 파일 길이를 확인하세요.")
    if quality is not None:
        levels = waveform_levels(wav_path)
        rate = stream.get("sample_rate_hz")
        if rate and rate < 22_050:
            warnings.append(f"원음 표본율이 {rate:g} Hz여서 고음역 정보가 제한됩니다.")
        if levels["full_scale_sample_fraction"] > 0.001:
            warnings.append("PCM 최대 진폭에 닿은 샘플이 0.1%를 넘습니다. 강한 타건의 왜곡을 확인하세요.")
        quality.update(stream=stream, presentation_clock=clock, stereo=mix, levels=levels, warnings=warnings)
        if result.stderr.strip():
            quality["decoder_errors"] = result.stderr.strip().splitlines()[:8]
    return seconds
