"""Write a second, independently inferred piano score from the waveform using Rubato."""

import hashlib
import os
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen

WEIGHTS_URL = "https://github.com/nctamer/rubato-transcription/releases/download/v1/rubato.ckpt"
WEIGHTS_SHA256 = "131649ff95b80713bd327b63d37b2771e1175b3c1c9aa4242a783c67bf27b1fc"


def _weights(directory):
    directory.mkdir(parents=True, exist_ok=True)
    saved = directory / "rubato-v1.ckpt"
    if saved.is_file():
        with saved.open("rb") as stored:
            if hashlib.file_digest(stored, "sha256").hexdigest() == WEIGHTS_SHA256:
                return saved
    print("Rubato 모델(816 MB)을 받습니다.", file=sys.stderr, flush=True)
    temporary = None
    try:
        request = Request(WEIGHTS_URL, headers={"User-Agent": "Piano-Scribe"})
        with urlopen(request, timeout=45) as source, NamedTemporaryFile(dir=directory, delete=False) as dest:
            temporary = Path(dest.name)
            digest = hashlib.sha256()
            while chunk := source.read(1024 * 1024):
                dest.write(chunk)
                digest.update(chunk)
        if digest.hexdigest() != WEIGHTS_SHA256:
            raise ValueError("Rubato 모델의 SHA-256이 공식 배포본과 다릅니다.")
        os.replace(temporary, saved)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return saved


def write_audio_score(wav, xml, title):
    import torch
    from rubato import Rubato
    from rubato.convert import read_score, score_to_musicxml

    from .notation import _audit

    weights = _weights(Path.home() / "Library" / "Caches" / "Piano Scribe" / "models")
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    model = Rubato.load(weights, device=device)
    text = model.transcribe_file(wav, mode="score", slots=5, enc_batch=2)
    score = read_score(text)
    if not score.bars:
        raise ValueError("Rubato가 이 구간에서 마디를 찾지 못했습니다.")
    xml.write_text(score_to_musicxml(score, title=title, tempo="bars"), encoding="utf-8")
    _, detail = _audit(xml)
    if not detail["score_notes"]:
        raise ValueError("Rubato의 출력에 음표가 없습니다.")
    return dict(detail, engine="Rubato", device=device, weights_sha256=WEIGHTS_SHA256)
