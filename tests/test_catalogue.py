from hashlib import sha256
from io import BytesIO
from xml.etree import ElementTree

import numpy as np
import pikepdf
import pretty_midi

from piano_scribe import catalogue
from piano_scribe.render import write_pdf
from piano_scribe.score_grid import _grand_staff, _Measure


def test_unknown_melody_does_not_fetch_scores():
    keys = [48, 55, 59, 62, 66, 62, 59, 55, 52, 59, 62, 66, 71, 66, 62, 59]
    entry = {"attacks": len(keys), "sketch": sorted(catalogue.fingerprints(keys))}
    assert catalogue.shortlist(keys, [entry]) == [(1, entry)]
    assert catalogue.shortlist([p + 7 for p in keys], [entry]) == []
    assert catalogue.shortlist(keys[:4], [entry]) == []


def test_verified_download_credits_offline_reuse_and_damaged_cache(tmp_path, monkeypatch):
    pitches = np.array([56 + (i * 5 + i // 3) % 19 for i in range(64)])
    bars = [_Measure(192 * i, 192, "4/4", 0) for i in range(4)]
    starts = np.arange(len(pitches)) * 12
    score = tmp_path / "edition.musicxml"
    _grand_staff(score, "Edition", 108, bars, starts, starts + 12, pitches, pitches < 60, [])
    midi = pretty_midi.PrettyMIDI()
    instrument = pretty_midi.Instrument(0)
    instrument.notes = [pretty_midi.Note(77, int(p), i * 0.14, i * 0.14 + 0.1) for i, p in enumerate(pitches)]
    midi.instruments.append(instrument)
    recording = tmp_path / "unknown.mid"
    midi.write(str(recording))
    data = score.read_bytes()
    entry = {"collection": "Fictional", "title": "Independent engraving", "page": "https://example.org/score",
             "url": "https://example.org/edition.musicxml", "credit": "Test typesetter", "license": "CC BY 4.0",
             "sha256": sha256(data).hexdigest(), "attacks": len(pitches), "sketch": sorted(catalogue.fingerprints(pitches))}
    requested = []

    def serve(request, timeout):
        assert request.get_header("User-agent").startswith("Piano-Scribe/")
        requested.append(request.full_url)
        return BytesIO(data)

    monkeypatch.setattr(catalogue, "urlopen", serve)
    cache = tmp_path / "cache"
    for i in range(2):
        work = tmp_path / str(i)
        work.mkdir()
        xml = work / "out.musicxml"
        _, match = catalogue.catalogue_score(recording, xml, "Untitled", work, entries=[entry], cache=cache)
        assert match["accepted"] and match["source"]["sha256"] == entry["sha256"]
        assert ElementTree.parse(xml).findtext("identification/source") == entry["page"]
    assert requested == [entry["url"]]
    pdf = work / "out.pdf"
    assert write_pdf(xml, pdf, title="Untitled") == 1
    with pikepdf.open(pdf) as doc:
        assert "Test typesetter" in str(doc.docinfo["/Subject"])
        assert entry["page"] in str(doc.docinfo["/Subject"])

    next(cache.iterdir()).write_bytes(b"damaged download")
    monkeypatch.setattr(catalogue, "urlopen", lambda *args, **kwargs: BytesIO(b"unexpected revision"))
    fallback = tmp_path / "missing"
    fallback.mkdir()
    details, match = catalogue.catalogue_score(recording, fallback / "out.musicxml", "Untitled",
                                               fallback, entries=[entry], cache=cache)
    assert details is None and not match["accepted"] and len(match["unavailable"]) == 1
    assert not (fallback / "out.musicxml").exists()
