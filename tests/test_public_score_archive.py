import zlib
from hashlib import sha256
from io import BytesIO

import pytest

from piano_scribe import catalogue


def test_fetches_only_the_indexed_zip_member_and_checks_the_range(tmp_path, monkeypatch):
    raw = b"<score-partwise/>"
    encoder = zlib.compressobj(wbits=-zlib.MAX_WBITS)
    packed = encoder.compress(raw) + encoder.flush()
    start = 972
    end = start + len(packed) - 1
    entry = {"url": "https://example.org/pinned.zip", "suffix": ".musicxml", "sha256": sha256(raw).hexdigest(),
             "zip_range": [start, len(packed), 8]}
    calls = []

    def serve(request, timeout):
        calls.append(request.get_header("Range"))
        response = BytesIO(packed)
        response.status = 206
        response.headers = {"Content-Range": f"bytes {start}-{end}/1208"}
        return response

    monkeypatch.setattr(catalogue, "urlopen", serve)
    for _ in range(2):
        assert catalogue._cached_score(entry, tmp_path).read_bytes() == raw
    assert calls == [f"bytes={start}-{end}"]

    def ignored(request, timeout):
        response = BytesIO(packed)
        response.status = 200
        return response

    monkeypatch.setattr(catalogue, "urlopen", ignored)
    with pytest.raises(ValueError, match="범위"):
        catalogue._cached_score(entry, tmp_path / "cold")
