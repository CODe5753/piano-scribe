import json
import wave
from pathlib import Path

import mido
import pytest
from pypdf import PdfReader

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
        report = json.loads((pdf.parent / "report.json").read_text())
        assert report["notation"]["score_notes"] == 4
    assert folders[0] != folders[1]
    assert main([str(source), "--duration", "1", "-o", str(destination)]) == 1
    assert set(destination.iterdir()) == set(folders)
