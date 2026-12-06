"""Acquire one performance and decode it to the acoustic model's input format."""

import math
import re
import shutil
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

SAMPLE_RATE = 44_100
YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}


@dataclass(frozen=True)
class Source:
    path: Path
    title: str
    origin: str
    is_midi: bool = False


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
        "logtostderr": True,
    }
    try:
        with YoutubeDL(options) as client:
            info = client.extract_info(url, download=True)
            if not info:
                raise ValueError("YouTube에서 다운로드할 오디오를 찾지 못했습니다.")
            path = Path(client.prepare_filename(info))
    except DownloadError as exc:
        raise ValueError(f"YouTube 오디오를 받지 못했습니다. {exc}") from exc
    if not path.is_file():
        raise ValueError("YouTube 다운로드가 완료되지 않았습니다.")
    return Source(path, str(info.get("title") or info["id"]), url)


def decode_audio(source: Path, wav_path: Path, start: float, duration: float | None) -> float:
    if not math.isfinite(start) or start < 0:
        raise ValueError("시작 시각은 0초 이상이어야 합니다.")
    if duration is not None and (not math.isfinite(duration) or duration <= 0):
        raise ValueError("구간 길이는 0초보다 커야 합니다.")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg를 찾을 수 없습니다. brew install ffmpeg 로 설치하세요.")
    command = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error"]
    if start:
        command.extend(["-ss", str(start)])
    command.extend(["-i", str(source)])
    if duration is not None:
        command.extend(["-t", str(duration)])
    command.extend(["-map", "0:a:0", "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE),
                    "-c:a", "pcm_s16le", "-y", str(wav_path)])
    result = subprocess.run(command, check=False, capture_output=True, text=True, errors="replace")
    if result.returncode:
        raise ValueError(f"오디오 디코딩에 실패했습니다. {result.stderr.strip()}")
    with wave.open(str(wav_path), "rb") as audio:
        seconds = audio.getnframes() / audio.getframerate()
    if seconds == 0:
        raise ValueError("선택한 구간에 오디오가 없습니다. 시작 시각과 파일 길이를 확인하세요.")
    return seconds
