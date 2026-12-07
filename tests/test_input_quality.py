import subprocess
import wave
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import numpy as np
import pytest

from piano_scribe.recording_clock import compare_recordings
from piano_scribe.source import acquire, decode_audio


def write_audio(path, samples, rate):
    with wave.open(str(path), "wb") as stream:
        channels = samples.shape[1] if samples.ndim == 2 else 1
        stream.setparams((channels, 2, rate, 0, "NONE", ""))
        stream.writeframes(samples.astype("<i2").tobytes())


@pytest.mark.parametrize("polarity,expected", [(1., "standard"), (-1., "left"), (-0.98, "left")])
def test_destructive_downmix_keeps_the_actual_waveform(tmp_path, polarity, expected):
    t = np.arange(44100) / 44100
    left = (4000 * np.sin(2 * np.pi * 440 * t)).astype("<i2")
    source = tmp_path / "recording.wav"
    write_audio(source, np.column_stack((left, polarity * left)), 44100)
    out = tmp_path / "model.wav"
    report = {}
    decode_audio(source, out, 0, None, quality=report)
    assert report["stereo"]["mode"] == expected
    assert report["presentation_clock"]["status"] == "continuous"
    with wave.open(str(out)) as stream:
        mono = np.frombuffer(stream.readframes(stream.getnframes()), dtype="<i2")
    np.testing.assert_allclose(mono, left, atol=1)


def test_known_packet_gap_preserves_elapsed_time_in_whole_file_and_excerpt(tmp_path):
    source = tmp_path / "missing-packets.mka"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=400:duration=4",
                    "-af", r"asetnsamples=n=441,aselect=not(between(t\,1\,1.49))",
                    "-c:a", "pcm_s16le", str(source)], check=True)
    out = tmp_path / "model.wav"
    for start, length in [(0, None), (1.1, 0.2), (2, 0.5)]:
        report = {}
        assert decode_audio(source, out, start, length, quality=report) == pytest.approx(length or 4, abs=0.001)
        clock = report["presentation_clock"]
        if start >= 2:
            assert clock["status"] == "continuous"
        else:
            assert clock["gap_count"] == 1
            assert clock["positive_gap_seconds"] == pytest.approx(0.5)
            assert clock["decode_policy"] == "fill_timestamp_gaps"
        if start == 1.1:
            assert report["levels"]["peak_dbfs"] is None


def test_rate_error_in_frame_timestamps_is_distinct_from_a_missing_packet(tmp_path):
    source = tmp_path / "slow-clock.mka"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=400:duration=20",
                    "-af", "asetnsamples=n=441,asetpts=PTS*1.005", "-c:a", "pcm_s16le", str(source)], check=True)
    report = {}
    assert decode_audio(source, tmp_path / "model.wav", 0, None, quality=report) == pytest.approx(20, abs=0.002)
    clock = report["presentation_clock"]
    assert clock["status"] == "clock_divergence" and clock["gap_count"] == 0
    assert clock["cumulative_pts_minus_samples_seconds"] == pytest.approx(0.1, abs=0.002)
    assert clock["decode_policy"] == "sample_clock"


def test_audio_that_starts_after_the_video_keeps_its_timeline(tmp_path):
    source = tmp_path / "late-track.mkv"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=size=16x16:duration=5:rate=10",
                    "-itsoffset", "1.4", "-f", "lavfi", "-i", "sine=frequency=499:duration=3",
                    "-c:v", "ffv1", "-c:a", "pcm_s16le", str(source)], check=True)
    out = tmp_path / "model.wav"
    for start, duration, expected_lead in [(0, None, 1.4), (0.7, 1.5, 0.7), (2., 1., 0)]:
        report = {}
        assert decode_audio(source, out, start, duration, quality=report) == pytest.approx(duration or 4.4, abs=0.002)
        clock = report["presentation_clock"]
        assert clock["leading_audio_offset_seconds"] == pytest.approx(expected_lead)
        assert clock["decoded_zero_source_seconds"] == start
        with wave.open(str(out)) as stream:
            pcm = np.frombuffer(stream.readframes(stream.getnframes()), dtype="<i2")
        first_sound = np.flatnonzero(abs(pcm) > 300)[0] / 44100
        assert first_sound == pytest.approx(expected_lead, abs=0.002)


def test_channel_polarity_can_change_during_a_dual_mono_edit(tmp_path):
    t = np.arange(88200) / 22050
    left = (4000 * np.sin(2 * np.pi * 440 * t)).astype("<i2")
    right = left.copy()
    right[44100:] *= -1
    source = tmp_path / "switch.wav"
    write_audio(source, np.column_stack((left, right)), 22050)
    report = {}
    decode_audio(source, tmp_path / "model.wav", 0, None, quality=report)
    assert report["stereo"]["mode"] in ("left", "right")
    assert report["levels"]["rms_dbfs"] == pytest.approx(-21.28, abs=0.1)


def test_recording_clock_requires_same_waveform_and_keeps_excerpt_origin(tmp_path):
    rate = 8000
    rng = np.random.default_rng(427)
    # Varying tone, level and attack envelope give each passage a distinct identity.
    def passage():
        t = np.arange(4000) / rate
        return np.concatenate([6000 * np.sin(2 * np.pi * rng.uniform(80, 1200) * t)
                               * np.exp(-rng.uniform(3, 10) * t) for _ in range(52)])
    master, delayed, other = (tmp_path / f"{name}.wav" for name in ("master", "delayed", "other"))
    notes = passage()
    write_audio(master, notes, rate)
    write_audio(delayed, notes[4*rate:20*rate], rate)
    write_audio(other, passage(), rate)
    verified = compare_recordings(delayed, master, input_start=5.5)
    assert verified["status"] == "constant_offset"
    assert verified["offset_seconds"] == pytest.approx(1.5, abs=0.012)
    assert compare_recordings(other, master)["status"] == "unverified"


def test_clock_search_ignores_silent_reference_windows_and_keeps_a_real_offset(tmp_path):
    rate = 8000
    rng = np.random.default_rng(2763)
    t = np.arange(rate // 3) / rate
    notes = np.concatenate([np.sin(2 * np.pi * rng.uniform(110, 1550) * t) * np.exp(-9*t)
                            for _ in range(90)]) * 6800
    clip = np.concatenate([notes, np.zeros(5 * rate)])
    master, delayed = tmp_path / "master.wav", tmp_path / "delayed.wav"
    write_audio(master, clip, rate)
    write_audio(delayed, np.concatenate([np.zeros(rate // 2), clip]), rate)
    result = compare_recordings(delayed, master)
    assert result["status"] == "constant_offset"
    assert result["offset_seconds"] == pytest.approx(.5, abs=.004)
    assert len(result["anchors"]) >= .8 * result["eligible_windows"]
    assert all(a["spectral_correlation"] <= 1 for a in result["anchors"])


def test_clock_verifies_a_repeating_waveform_at_the_same_times_and_rejects_silence(tmp_path):
    rate = 8000
    t = np.arange(rate) / rate
    repeated = np.tile(4000 * np.sin(2 * np.pi * 360 * t) * np.exp(-8 * t), 16)
    a, b = tmp_path / "a.wav", tmp_path / "b.wav"
    write_audio(a, repeated, rate)
    write_audio(b, repeated * 0.82, rate)
    assert compare_recordings(a, b)["status"] == "consistent"
    write_audio(b, np.zeros_like(repeated), rate)
    assert compare_recordings(b, b)["status"] == "unverified"


@pytest.mark.parametrize("message", ["fragment 4 not found", "HTTP Error 404: File not found. Giving up after 3 retries"])
def test_missing_youtube_fragments_retry_with_clean_direct_output(tmp_path, monkeypatch, message):
    from yt_dlp.utils import DownloadError

    attempts = []
    class FakeDownloader:
        def __init__(self, options):
            self.options = dict(options)
            attempts.append(self.options)

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def extract_info(self, url, download):
            assert self.options["skip_unavailable_fragments"] is False
            if len(attempts) == 1:
                raise DownloadError(message)
            return {"id": "8c8Bn0T4RFo", "format_id": "251"}

        def prepare_filename(self, info):
            media = tmp_path / "direct.webm"
            media.touch()
            return str(media)

    monkeypatch.setattr("yt_dlp.YoutubeDL", FakeDownloader)
    retrieved = acquire("https://youtu.be/8c8Bn0T4RFo", tmp_path)
    assert attempts[0]["outtmpl"] != attempts[1]["outtmpl"]
    assert "[protocol=https]" in attempts[1]["format"]
    assert retrieved.delivery["retried_as_direct_file"] is True


def test_native_downloader_recovers_an_intact_alternative_after_a_missing_middle_fragment(tmp_path, monkeypatch):
    from yt_dlp import YoutubeDL

    public = tmp_path / "public"
    public.mkdir()
    media = public / "whole.m4a"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=4", "-c:a", "aac", str(media)],
                   check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(media), "-c:a", "copy", "-hls_time", "1",
                    "-hls_playlist_type", "vod", str(public / "stream.m3u8")], check=True)
    (public / "stream1.ts").unlink()
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=public))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}/"

    class LocalFormats(YoutubeDL):
        # Only the host's format listing is supplied. The downloader, retry,
        # HTTP responses and file publication use the installed yt-dlp.
        def extract_info(self, url, download=True, **kwargs):
            shared = {"vcodec": "none", "acodec": "aac", "ext": "m4a"}
            return self.process_ie_result({"id": "fixture", "title": "Fixture", "extractor": "generic",
                                           "extractor_key": "Generic", "formats": [
                dict(shared, url=base + "whole.m4a", protocol="https", format_id="whole", preference=0),
                dict(shared, url=base + "stream.m3u8", protocol="m3u8_native", format_id="hls", preference=10),
            ]}, download=download)

    monkeypatch.setattr("yt_dlp.YoutubeDL", LocalFormats)
    try:
        result = acquire("https://youtu.be/8c8Bn0T4RFo", tmp_path)
        assert result.delivery["retried_as_direct_file"] and result.delivery["format_id"] == "whole"
        assert result.path.read_bytes() == media.read_bytes()
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
