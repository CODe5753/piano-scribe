import json
import os
import subprocess
import sys
import wave
from pathlib import Path
from types import SimpleNamespace

import mido
import pytest
from pypdf import PdfReader

from piano_scribe import cli
from piano_scribe.cli import main
from piano_scribe.source import decode_audio, youtube_url


def test_single_video_urls():
    canonical = "https://www.youtube.com/watch?v=8c8Bn0T4RFo"
    for link in [canonical + "&list=PL123", "youtu.be/8c8Bn0T4RFo?t=15",
                 "https://m.youtube.com/shorts/8c8Bn0T4RFo"]:
        assert youtube_url(link) == canonical
    for link in ["https://youtube.com/playlist?list=PL123", "https://youtube.com.example/8c8Bn0T4RFo"]:
        with pytest.raises(ValueError):
            youtube_url(link)
    assert youtube_url("녹음/연주.wav") is None


def test_ffmpeg_seeks_and_resamples_a_local_recording(tmp_path):
    raw = tmp_path / "stereo.wav"
    with wave.open(str(raw), "wb") as recording:
        recording.setparams((2, 2, 22050, 0, "NONE", ""))
        recording.writeframes(bytes(22050 * 4))
    decoded = tmp_path / "mono.wav"
    assert decode_audio(raw, decoded, start=0.5, duration=0.25) == pytest.approx(0.25, abs=0.001)
    with wave.open(str(decoded), "rb") as audio:
        assert (audio.getnchannels(), audio.getframerate(), audio.getsampwidth()) == (1, 44100, 2)
    with pytest.raises(ValueError, match="구간"):
        decode_audio(raw, decoded, start=2, duration=None)


def test_cli_creates_a_readable_bundle_and_keeps_both_runs(tmp_path, capsys):
    source = tmp_path / "input.mid"
    midi = mido.MidiFile()
    track = midi.add_track()
    for pitch in (48, 76, 74, 72):
        track.append(mido.Message("note_on", note=pitch, velocity=90, time=0))
        track.append(mido.Message("note_off", note=pitch, time=120))
    midi.save(source)
    destination = tmp_path / "scores"
    title = "슈베르트 / Étude"
    args = [str(source), "-o", str(destination), "--title", title, "--meter", "4/4", "--bpm", "120"]
    folders = []
    for _ in range(2):
        assert main(args) == 0
        pdf = Path(capsys.readouterr().out.strip().splitlines()[-1])
        folders.append(pdf.parent)
        reader = PdfReader(pdf)
        assert len(reader.pages) == 1
        assert reader.metadata.title == title
        assert reader.pages[0].mediabox.width == pytest.approx(595.28, abs=0.1)
        assert (pdf.parent / "performance.mid").read_bytes() == source.read_bytes()
        assert (pdf.parent / "score.musicxml").is_file()
        report = json.loads((pdf.parent / "report.json").read_bytes())
        assert report["notation"]["score_notes"] == 4
    assert folders[0] != folders[1]
    assert main([str(source), "--duration", "1", "-o", str(destination)]) == 1
    assert set(destination.iterdir()) == set(folders)


@pytest.mark.parametrize(("title", "folder_name"), [("CON.txt", "_CON.txt"), ('봄: <>|?*"연주', "봄 연주")])
def test_windows_publication_uses_allowed_names(monkeypatch, tmp_path, title, folder_name):
    monkeypatch.setattr(cli, "sys", SimpleNamespace(platform="win32"))
    staged = tmp_path / "staged"
    staged.mkdir()
    (staged / "score.pdf").write_bytes(b"published")
    result = cli._publish(staged, tmp_path, title)
    assert result.name == folder_name
    assert (result / "score.pdf").read_bytes() == b"published"
    assert not staged.exists()


def test_publishing_keeps_preexisting_empty_folder(tmp_path):
    occupied = tmp_path / "Variation"
    occupied.mkdir()
    staging = tmp_path / "staging"
    staging.mkdir()
    (staging / "score.pdf").write_bytes(b"published")
    published = cli._publish(staging, tmp_path, "Variation")
    assert published.name == "Variation (2)"
    assert (published / "score.pdf").read_bytes() == b"published"
    assert not list(occupied.iterdir())


def test_desktop_directories_follow_the_current_platform(tmp_path):
    music = tmp_path / "my music"
    cache = tmp_path / "my cache"
    config = tmp_path / "config"
    config.mkdir()
    (config / "user-dirs.dirs").write_text(f'XDG_MUSIC_DIR="{music}"\n', encoding="utf-8")
    env = dict(os.environ, XDG_MUSIC_DIR=str(music), XDG_CACHE_HOME=str(cache), XDG_CONFIG_HOME=str(config))
    code = "import json; from piano_scribe.paths import CACHE, MUSIC; print(json.dumps([str(CACHE), str(MUSIC)]))"
    actual_cache, actual_music = map(Path, json.loads(subprocess.check_output([sys.executable, "-c", code], env=env)))
    if sys.platform == "darwin":
        assert (actual_cache, actual_music) == (Path.home() / "Library/Caches/Piano Scribe", Path.home() / "Music")
    elif sys.platform == "win32":
        from platformdirs import user_cache_path, user_music_path
        assert (actual_cache, actual_music) == (user_cache_path("Piano Scribe", appauthor=False), user_music_path())
    else:
        assert (actual_cache, actual_music) == (cache / "Piano Scribe", music)


@pytest.mark.parametrize(("platform", "opener"), [("darwin", "/usr/bin/open"), ("linux", "xdg-open"),
                                                 ("win32", "file association")])
def test_viewer_uses_single_file_argument(monkeypatch, tmp_path, platform, opener):
    monkeypatch.setattr(cli, "sys", SimpleNamespace(platform=platform))
    pdf = tmp_path / "Étude & Allegro.pdf"
    calls = []
    def run(command, check):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0)
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(os, "startfile", lambda path: calls.append(["file association", str(path)]), raising=False)
    assert cli._open_pdf(pdf)
    assert calls == [[opener, str(pdf)]]


def test_missing_linux_viewer_keeps_successful_cli_output(monkeypatch, tmp_path, capsys):
    pdf = tmp_path / "score.pdf"
    pdf.touch()
    monkeypatch.setattr(cli.sys, "platform", "linux")
    monkeypatch.setattr(cli, "_work", lambda _: pdf)
    def missing(*args, **kwargs):
        raise FileNotFoundError("xdg-open")
    monkeypatch.setattr(subprocess, "run", missing)
    assert main(["input.mid", "--open"]) == 0
    captured = capsys.readouterr()
    assert captured.out.strip() == str(pdf)
    assert str(pdf) in captured.err
