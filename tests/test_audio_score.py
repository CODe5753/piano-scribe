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
    report = json.loads(pdf.with_name("report.json").read_bytes())
    if has_error:
        assert report["rubato_comparison"]["error"] == "download interrupted"
        assert not pdf.with_name("rubato.pdf").exists()
    else:
        assert report["rubato_comparison"]["pdf_pages"] == 1
        assert pdf.with_name("rubato.pdf").read_bytes().startswith(b"%PDF-")


@pytest.mark.parametrize("platform", ["darwin", "linux", "win32"])
def test_external_tools_keep_pickup_tempo_title_and_locked_inference_options(tmp_path, monkeypatch, platform):
    from types import SimpleNamespace
    from xml.etree import ElementTree as ET

    monkeypatch.setattr(audio_score, "sys", SimpleNamespace(platform=platform))
    wav = tmp_path / "피아노 연주.wav"
    wav.touch()
    weights = tmp_path / "weights"
    monkeypatch.setattr(audio_score, "_weights", lambda _: weights)
    monkeypatch.setattr(audio_score.shutil, "which", lambda _: "uv")
    calls = []

    def external(prefix, command, *args):
        calls.append((prefix, command, args))
        if command == "rubato":
            assert args[:2] == (weights, wav)
            assert ("--slots", "5", "--enc-batch", "2") == args[6:10]
            (args[-1] / f"{wav.stem}.score.txt").write_text("PL: C3<|1.0|> 1 c3<|7.6|>")
        elif args[2].suffix == ".csv":
            args[2].write_text("time,is_downbeat,source\n1.0,1,stamp\n1.5,1,stamp\n3.6,1,stamp\n")
        else:
            assert args[-1] == "--no-tempo"
            doc = ET.Element("score-partwise")
            part = ET.SubElement(doc, "part", id="P1")
            for number, ticks in enumerate([1, 4, 4], 1):
                measure = ET.SubElement(part, "measure", number=str(number))
                if number == 1:
                    attr = ET.SubElement(measure, "attributes")
                    ET.SubElement(attr, "divisions").text = "1"
                    ET.SubElement(attr, "staves").text = "2"
                for staff in ("1", "2"):
                    if staff == "2":
                        ET.SubElement(ET.SubElement(measure, "backup"), "duration").text = str(ticks)
                    note = ET.SubElement(measure, "note")
                    pitch = ET.SubElement(note, "pitch")
                    ET.SubElement(pitch, "step").text = "C"
                    ET.SubElement(pitch, "octave").text = "4"
                    ET.SubElement(note, "duration").text = str(ticks)
                    ET.SubElement(note, "staff").text = staff
            ET.ElementTree(doc).write(args[2], encoding="utf-8")

    monkeypatch.setattr(audio_score, "_run_tool", external)
    xml = tmp_path / "rubato.musicxml"
    details = audio_score.write_audio_score(wav, xml, "Aria & étude")
    assert details["score_notes"] == 6
    assert details["version"] == audio_score.RUBATO_VERSION
    assert [c[1] for c in calls] == ["rubato", "rubato-convert", "rubato-convert"]
    assert all("--isolated" in c[0] and audio_score.RUBATO_PACKAGE in c[0] for c in calls)
    for prefix, _, _ in calls:
        if platform == "darwin":
            assert "--torch-backend" not in prefix
        else:
            assert prefix[prefix.index("--torch-backend") + 1] == "cpu"
    doc = ET.parse(xml)
    assert doc.findtext("work/work-title") == "Aria & étude"
    assert [m.text for m in doc.findall(".//metronome/per-minute")] == ["120", "60"]
    assert not list(tmp_path.glob(".rubato-*"))


def test_unstamped_bar_keeps_previous_inference_time():
    transcript = "|4/4k0 PR: C4<|1.0|> 1/2 D4<|2.0|> 1/2 | E4 1 F4<|4.0|> | F4<|4.0|> 1 f4<|6.0|>"
    assert audio_score._bar_boundaries(transcript, [1., 4.], 3) == [1., 2., 4., 6.]
