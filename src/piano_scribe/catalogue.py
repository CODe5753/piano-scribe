"""Identify likely published scores locally from short sequences of piano keys."""

import gzip
import json
import zlib
from hashlib import blake2s, sha256
from http.client import HTTPException
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

DEFAULT_CACHE = Path.home() / "Library" / "Caches" / "Piano Scribe" / "scores"
MAX_SCORE_BYTES = 24 * 1024 * 1024


def fingerprints(pitches):
    """Distinct hashes of five successive keys; independent of tempo and recording."""
    keys = bytes(map(int, pitches))
    return {int.from_bytes(blake2s(keys[i:i + 5], digest_size=4).digest(), "big")
            for i in range(len(keys) - 4)}


def catalogue_entries():
    data = files("piano_scribe").joinpath("data")
    editions = json.loads(gzip.decompress(data.joinpath("score-catalogue.json.gz").read_bytes()))["editions"]
    try:
        additional = json.loads(gzip.decompress(data.joinpath("public-score-index.json.gz").read_bytes()))
        editions.extend(additional["editions"])
    except (OSError, EOFError, KeyError, ValueError):
        pass
    return editions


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
    suffix = entry.get("suffix", ".mxl" if member else Path(entry["url"]).suffix)
    local = directory / (digest + suffix)
    if local.is_file() and sha256(local.read_bytes()).hexdigest() == digest:
        return local
    if member:
        name = entry.get("archive", "rother-wtc.zip")
        with files("piano_scribe").joinpath("data", name).open("rb") as source, ZipFile(source) as archive:
            data = archive.read(member)
    elif "zip_range" in entry:
        start, size, compression = entry["zip_range"]
        if not 0 < size <= MAX_SCORE_BYTES or compression not in {0, 8}:
            raise ValueError("지원하지 않는 압축 악보입니다.")
        end = start + size - 1
        # The query also distinguishes byte ranges in intermediary HTTP caches.
        request = Request(f'{entry["url"]}?part={start}', headers={"Range": f"bytes={start}-{end}",
                                                                   "User-Agent": "Piano-Scribe"})
        with urlopen(request, timeout=15) as response:
            if response.status != 206 or not response.headers.get("Content-Range", "").startswith(f"bytes {start}-{end}/"):
                raise ValueError("서버에서 요청한 악보 범위를 받지 못했습니다.")
            data = response.read(size + 1)
        if len(data) != size:
            raise ValueError("압축된 악보를 끝까지 읽지 못했습니다.")
        if compression == 8:
            stream = zlib.decompressobj(-zlib.MAX_WBITS)
            try:
                data = stream.decompress(data, MAX_SCORE_BYTES + 1)
            except zlib.error as exc:
                raise ValueError("압축된 악보를 열 수 없습니다.") from exc
            if not stream.eof or stream.unused_data:
                raise ValueError("압축된 악보의 범위가 올바르지 않습니다.")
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


def _try_candidates(midi, xml, title, directory, candidates, cache, audit):
    from .reference import reference_score

    directory.mkdir()
    sources = {}
    for overlap, edition in candidates:
        try:
            local = _cached_score(edition, DEFAULT_CACHE if cache is None else cache)
        except (OSError, HTTPException, ValueError, BadZipFile, KeyError) as exc:
            audit["unavailable"].append({"edition": edition["page"], "reason": str(exc)})
            continue
        if local.name not in sources:
            (directory / local.name).symlink_to(local.resolve())
            sources[local.name] = (edition, overlap)
    if not sources:
        return None
    details, match = reference_score(midi, directory, xml, title)
    audit.update(match)
    if details is not None:
        selected, overlap = sources[Path(match["file"]).name]
        source = {k: selected[k] for k in ("collection", "title", "page", "url", "sha256", "license", "credit")}
        source.update({k: selected[k] for k in ("original_source", "source_member") if k in selected})
        audit.update(source=source, fingerprint_overlap=round(overlap, 4))
        _credit_score(xml, selected)
    return details


def catalogue_score(midi, xml, title, workspace, *, entries=None, cache=None):
    from duet.midi import read_performance_midi

    data = read_performance_midi(midi)
    editions = catalogue_entries() if entries is None else entries
    audit = {"editions": len(editions), "candidates": 0, "unavailable": [], "accepted": False, "shortlist": []}
    # Keep a verified match in the original collection. Otherwise compare the
    # additional editions, including cases where the first edition was rejected.
    groups = ([], [])
    for entry in editions:
        groups[bool(entry.get("catalogue_extension"))].append(entry)
    for index, group in enumerate(groups):
        if not group:
            continue
        candidates = performance_candidates(data, group)
        if not candidates:
            continue
        audit["candidates"] += len(candidates)
        audit["shortlist"].extend({"page": e["page"], "sha256": e["sha256"], "overlap": round(s, 4)}
                                 for s, e in candidates)
        name = "catalogue-candidates" if index == 0 else "additional-candidates"
        details = _try_candidates(midi, xml, title, workspace / name, candidates, cache, audit)
        if details is not None:
            return details, audit
    return None, audit
