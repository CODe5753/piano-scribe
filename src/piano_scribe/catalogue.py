"""Identify likely published scores locally from short sequences of piano keys."""

import gzip
import json
from hashlib import blake2s, sha256
from http.client import HTTPException
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
from zipfile import ZipFile

DEFAULT_CACHE = Path.home() / "Library" / "Caches" / "Piano Scribe" / "scores"
MAX_SCORE_BYTES = 24 * 1024 * 1024


def fingerprints(pitches):
    """Distinct hashes of five successive keys; independent of tempo and recording."""
    keys = bytes(map(int, pitches))
    return {int.from_bytes(blake2s(keys[i:i + 5], digest_size=4).digest(), "big")
            for i in range(len(keys) - 4)}


def catalogue_entries():
    with files("piano_scribe").joinpath("data", "score-catalogue.json.gz").open("rb") as source:
        return json.loads(gzip.decompress(source.read()))["editions"]


def shortlist(pitches, entries, alternate_orders=()):
    hashes = fingerprints(pitches)
    for order in alternate_orders:
        hashes.update(fingerprints(order))
    if len(hashes) < 8:
        return []
    ranked = []
    for entry in entries:
        # Repeats may double the played length. Exact coverage is checked
        # note by note on the downloaded candidate before it can affect notation.
        if not 0.25 <= len(pitches) / entry["attacks"] <= 4:
            continue
        sketch = entry["sketch"]
        overlap = sum(h in hashes for h in sketch) / len(sketch)
        if overlap >= 0.22:
            ranked.append((overlap, entry))
    ranked.sort(key=lambda pair: pair[0], reverse=True)
    if not ranked:
        return []
    return [item for item in ranked[:5] if item[0] >= 0.55 * ranked[0][0]]


def performance_candidates(data, entries):
    from .reference import _chord_order

    pitches, seconds = data["ref_pitch"], data["ref_onset"]
    # The same printed chord can arrive rolled, or very tightly voiced.
    # Multiple interpretations are used for retrieval only.
    ordered = [pitches[_chord_order(seconds, pitches, span)] for span in (0.03, 0.015, 0.075)]
    return shortlist(ordered[0], entries, ordered[1:])


def _cached_score(entry, directory):
    directory.mkdir(parents=True, exist_ok=True)
    digest = entry["sha256"]
    member = entry.get("member")
    local = directory / (digest + (".mxl" if member else Path(entry["url"]).suffix))
    if local.is_file() and sha256(local.read_bytes()).hexdigest() == digest:
        return local
    if member:
        with files("piano_scribe").joinpath("data", "rother-wtc.zip").open("rb") as source, ZipFile(source) as archive:
            data = archive.read(member)
    else:
        request = Request(entry["url"], headers={"User-Agent": "Piano-Scribe/0.3"})
        with urlopen(request, timeout=10) as response:
            data = response.read(MAX_SCORE_BYTES + 1)
    if len(data) > MAX_SCORE_BYTES or sha256(data).hexdigest() != digest:
        raise ValueError("배포 목록에 고정한 악보와 다운로드한 파일이 다릅니다.")
    with TemporaryDirectory(dir=directory) as scratch:
        staged = Path(scratch) / local.name
        staged.write_bytes(data)
        staged.replace(local)
    return local


def _credit_score(xml, edition):
    tree = ET.parse(xml)
    identification = tree.find("identification")
    credit = (f'{edition["credit"]} · {edition["license"]}. '
              "Adapted to the recorded performance by Piano Scribe.")
    rights = ET.Element("rights")
    rights.text = credit
    identification.insert(len(identification.findall("creator")), rights)
    source = ET.Element("source")
    source.text = edition["page"]
    preceding = [el for el in identification if el.tag in {"creator", "rights", "encoding"}]
    identification.insert(list(identification).index(preceding[-1]) + 1, source)
    misc = identification.find("miscellaneous")
    if misc is None:
        misc = ET.SubElement(identification, "miscellaneous")
    footer = ET.SubElement(misc, "miscellaneous-field", {"name": "edition-credit"})
    footer.text = f'{edition["collection"]} · {edition["license"]}'
    tree.write(xml, encoding="utf-8", xml_declaration=True)


def catalogue_score(midi, xml, title, workspace, *, entries=None, cache=None):
    from duet.midi import read_performance_midi

    from .reference import reference_score

    data = read_performance_midi(midi)
    editions = catalogue_entries() if entries is None else entries
    candidates = performance_candidates(data, editions)
    audit = {"editions": len(editions), "candidates": len(candidates), "unavailable": [], "accepted": False,
             "shortlist": [{"page": e["page"], "sha256": e["sha256"], "overlap": round(s, 4)} for s, e in candidates]}
    if not candidates:
        return None, audit
    directory = workspace / "catalogue-candidates"
    directory.mkdir()
    sources = {}
    for overlap, edition in candidates:
        try:
            local = _cached_score(edition, DEFAULT_CACHE if cache is None else cache)
        except (OSError, HTTPException, ValueError) as exc:
            audit["unavailable"].append({"edition": edition["page"], "reason": str(exc)})
            continue
        if local.name not in sources:
            (directory / local.name).symlink_to(local.resolve())
            sources[local.name] = (edition, overlap)
    if not sources:
        return None, audit
    details, match = reference_score(midi, directory, xml, title)
    audit.update(match)
    if details is not None:
        selected, overlap = sources[Path(match["file"]).name]
        source = {k: selected[k] for k in ("collection", "title", "page", "url", "sha256", "license", "credit")}
        audit.update(source=source, fingerprint_overlap=round(overlap, 4))
        _credit_score(xml, selected)
    return details, audit
