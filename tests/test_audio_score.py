import hashlib
import io
import json
from pathlib import Path

import pytest

from piano_scribe import audio_score
from piano_scribe.cli import main


def test_checked_model_cache_recovers_after_an_interrupted_download(tmp_path, monkeypatch):
    expected = b"valid checkpoint"
    monkeypatch.setattr(audio_score, "WEIGHTS_SHA256", hashlib.sha256(expected).hexdigest())
    saved = tmp_path / "rubato-v1.ckpt"
    saved.write_bytes(b"old corrupt cache")
    calls = []

    def download(request, timeout):
        calls.append(request.full_url)
        return io.BytesIO(b"partial" if len(calls) == 1 else expected)

    monkeypatch.setattr(audio_score, "urlopen", download)
    with pytest.raises(ValueError, match="SHA-256"):
        audio_score._weights(tmp_path)
    assert list(tmp_path.iterdir()) == [saved]
    assert audio_score._weights(tmp_path).read_bytes() == expected
    assert audio_score._weights(tmp_path) == saved
    assert calls == [audio_score.WEIGHTS_URL] * 2


def test_rubato_midi_input_has_no_waveform(tmp_path, capsys):
    midi = tmp_path / "song.mid"
    midi.write_bytes(b"MThd")
    assert main([str(midi), "--compare-rubato", "-o", str(tmp_path / "scores")]) == 1
    assert "피아노 오디오" in capsys.readouterr().err
    assert not list((tmp_path / "scores").iterdir())


@pytest.mark.parametrize("has_error", [False, True])
def test_comparison_publishes_primary_pdf_if_optional_inference_fails(tmp_path, monkeypatch, capsys, has_error):
    import shutil
    import wave

    import mido

    from piano_scribe import transcription

    source = tmp_path / "test.wav"
    with wave.open(str(source), "wb") as wav:
        wav.setparams((1, 2, 44100, 0, "NONE", ""))
        wav.writeframes(bytes(44100 * 2))
    midi = mido.MidiFile()
    track = midi.add_track()
    track.append(mido.Message("note_on", note=60, velocity=80, time=0))
    track.append(mido.Message("note_off", note=60, time=240))
    monkeypatch.setattr(transcription, "transcribe", lambda wav, dest: midi.save(dest))

    def compare(wav, xml, title):
        if has_error:
            raise OSError("download interrupted")
        shutil.copyfile(xml.with_name("score.musicxml"), xml)
        return {"engine": "Rubato"}

    monkeypatch.setattr(audio_score, "write_audio_score", compare)
    assert main([str(source), "-o", str(tmp_path / "output"), "--bpm", "120", "--meter", "4/4",
                 "--compare-rubato"]) == 0
    pdf = Path(capsys.readouterr().out.strip().splitlines()[-1])
    assert pdf.read_bytes().startswith(b"%PDF-")
    report = json.loads(pdf.with_name("report.json").read_text())
    if has_error:
        assert report["rubato_comparison"]["error"] == "download interrupted"
        assert not pdf.with_name("rubato.pdf").exists()
    else:
        assert report["rubato_comparison"]["pdf_pages"] == 1
        assert pdf.with_name("rubato.pdf").read_bytes().startswith(b"%PDF-")
