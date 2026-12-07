"""Build a release index from entire public collections, without any performance recordings."""

import argparse
import gzip
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from piano_scribe.catalogue import fingerprints
from piano_scribe.reference_multistaff import (
    VERIFIED_MULTISTAFF,
    eligible_multistaff_xml,
)

ASAP_REPO = "fosfrancesco/asap-dataset"
ASAP_REV = "afc815c75c42e83a79c03feb6da8a35e77d4c6b8"
ASAP_LICENSE = "CC BY-NC-SA 4.0"
ASAP_CREDIT = "ASAP v1.2 · F. Foscarin, A. McLeod, P. Rigaux, F. Jacquemard & M. Sakai"
NOCTAVE = "https://noctavepiano.com"
ARTFORM = "https://jamescarterpiano.com/notation/"
ARTFORM_LIST = ARTFORM + "assets/scores-Dho5cATF.js"
ROTHER_EDITION = "https://open.uct.ac.za/items/d2a6887b-7196-4fbe-8b56-a469bf557f93"


def download(url, cache):
    path = cache / sha256(url.encode()).hexdigest()
    if path.is_file():
        return path.read_bytes()
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={"User-Agent": "Piano-Scribe-Catalogue/1"}), timeout=30) as response:
                data = response.read()
            with TemporaryDirectory(dir=cache) as scratch:
                staged = Path(scratch) / "download"
                staged.write_bytes(data)
                staged.replace(path)
            return data
        except OSError:
            if attempt == 2:
                raise
            time.sleep(1 + attempt)


def published_scores(cache):
    tree = json.loads(download(f"https://api.github.com/repos/{ASAP_REPO}/git/trees/{ASAP_REV}?recursive=1", cache))
    for obj in tree["tree"]:
        path = obj["path"]
        if path.endswith("/xml_score.musicxml"):
            yield {"collection": "ASAP", "title": path.rsplit("/", 1)[0].replace("_", " "),
                   "url": f"https://raw.githubusercontent.com/{ASAP_REPO}/{ASAP_REV}/{quote(path)}",
                   "page": f"https://github.com/{ASAP_REPO}/blob/{ASAP_REV}/{quote(path)}",
                   "license": ASAP_LICENSE, "credit": ASAP_CREDIT}
    mozart = "musetrainer/library/9128876f6164d96997c877a2be843349a32bdabb"
    yield {"collection": "MuseTrainer", "title": "W. A. Mozart · 12 Variations K. 265",
           "url": f"https://raw.githubusercontent.com/{mozart}/scores/12_Variations_of_Twinkle_Twinkle_Little_Star.mxl",
           "page": "https://github.com/musetrainer/library/blob/9128876f6164d96997c877a2be843349a32bdabb/scores/12_Variations_of_Twinkle_Twinkle_Little_Star.mxl",
           "license": "Public domain", "credit": "W. A. Mozart · Solángel engraving, MuseTrainer public domain library"}
    index = json.loads(download(NOCTAVE + "/partitions/recherche.json", cache))
    for group, web, assets in (("c", "sheet-music", "partitions"), ("l", "free-library", "bibliotheque-libre")):
        for row in index[group]:
            slug = row[0]
            if not re.fullmatch(r"[a-z0-9-]+", slug):
                raise ValueError(slug)
            if group == "c":
                title = row[2] or row[1]
            else:
                title = (row[4] if len(row) > 4 else None) or row[1]
            composer = index["a"][row[3 if group == "c" else 2]][0]
            yield {"collection": "Noctave", "title": f"{composer} · {title}",
                   "page": f"{NOCTAVE}/en/{web}/{slug}/", "url": f"{NOCTAVE}/{assets}/{slug}/{slug}.mxl"}
    # The published notation library lists the source, title and MXL for
    # every work. Inspect the instrumental score collections, then check the
    # licence embedded in each individual electronic edition.
    library = download(ARTFORM_LIST, cache).decode()
    for match in re.finditer(r'file:`(scores/(?:imslp|openwtc|goldberg|mutopia|pdmx2?)/[A-Za-z0-9_./-]+\.mxl)`', library):
        file = match.group(1)
        fields = library[library.rindex("{id:`", 0, match.start()):match.start()]
        name = re.search(r'title:`([^`]+)`', fields).group(1)
        identifier = re.search(r'id:`([^`]+)`', fields).group(1)
        yield {"collection": "Artform", "title": name, "url": ARTFORM + file,
               "page": ARTFORM + "embed/?" + urlencode({"p": identifier, "f": file, "t": name})}


def xml_content(data):
    if data[:2] == b"PK":
        with ZipFile(BytesIO(data)) as archive:
            container = ET.fromstring(archive.read("META-INF/container.xml"))
            name = container.find(".//{*}rootfile").get("full-path")
            data = archive.read(name)
    return ET.fromstring(data)


def sorted_keys(root):
    """Merge staves/voices by measure and written onset for retrieval only."""
    events = []
    steps = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
    for part in root.findall("part"):
        unit = 1
        for bar_index, measure in enumerate(part.findall("measure")):
            cursor = previous = Fraction()
            for el in measure:
                if el.tag == "attributes":
                    unit = int(el.findtext("divisions", str(unit)))
                    continue
                if el.tag not in {"backup", "forward", "note"}:
                    continue
                duration = Fraction(int(el.findtext("duration", "0")), unit)
                if el.tag != "note":
                    cursor += duration if el.tag == "forward" else -duration
                    continue
                if el.find("grace") is not None:
                    continue
                if el.find("chord") is None:
                    previous = cursor
                    cursor += duration
                pitch = el.find("pitch")
                if pitch is not None and el.find("tie[@type='stop']") is None and el.find("notations/tied[@type='stop']") is None:
                    midi = 12 * (int(pitch.findtext("octave")) + 1) + steps[pitch.findtext("step")] + int(float(pitch.findtext("alter", "0")))
                    if 0 <= midi <= 127:
                        events.append((bar_index, previous, midi))
    return [pitch for _, _, pitch in sorted(events)]


def index_entry(entry, data):
    root = xml_content(data)
    digest = sha256(data).hexdigest()
    parts = root.findall("part")
    staff_count = sum(max((int(el.text) for el in part.findall("measure/attributes/staves")), default=1)
                      for part in parts)
    if staff_count != 2:
        certified = entry["collection"] == "ASAP" and digest in VERIFIED_MULTISTAFF
        declared = entry["collection"] in {"ATEPP", "PDMX"}
        if not (certified or declared) or not eligible_multistaff_xml(root, certified_solo_piano=certified):
            return None
        entry = dict(entry, verified_solo_piano=True, source_staves=staff_count)
    if entry["collection"] in {"Noctave", "Artform"}:
        rights = [" ".join(el.itertext()).strip() for el in root.findall("identification/rights")]
        credit = next((line for line in rights if "Noctave" in line), " ".join(rights))
        # Match the electronic edition's grant before any separate reference
        # to the public-domain historical composition.
        terms = re.split(r"\bComposition\s*:", credit, flags=re.IGNORECASE)[0]
        license_match = re.search(r"CC[ -]?0(?: 1\.0)?|CC[ -]BY(?:[ -](?:NC|SA|ND))*(?: [1-4]\.\d)?|"
                                  r"(?:public domain|domaine public)(?! composition)", terms, re.IGNORECASE)
        if not license_match:
            return None
        grant = license_match.group()
        if "ND" in grant.upper():
            return None
        entry.update(credit=credit, license=grant)
    keys = sorted_keys(root)
    sketch = sorted(fingerprints(keys))[:128]
    if len(sketch) < 8:
        return None
    return dict(entry, sha256=digest, attacks=len(keys), sketch=sketch)


def rother_editions(path):
    # The archive is derived from both complete UCT source books by
    # benchmarks/rother_corpus.py. Its measured pitch and written-onset pairs
    # have been checked against the output of the original LilyPond sources.
    with ZipFile(path) as archive:
        for member in sorted(archive.namelist()):
            bwv = int(re.fullmatch(r"bwv(\d+)\.mxl", member).group(1))
            book_id = ("2e57f26c-ff7b-4900-a360-b3974ce7a134" if bwv < 870
                       else "30a7b504-7756-4cc9-b10f-ef4a5b2f4409")
            info = {"collection": "UCT", "title": f"J. S. Bach · Fugue BWV {bwv}", "page": ROTHER_EDITION,
                    "url": f"https://open.uct.ac.za/server/api/core/bitstreams/{book_id}/content", "member": member,
                    "credit": "Kyle Rother (2015), University of Cape Town. Two-staff adaptation of the LilyPond voices.",
                    "license": "CC BY 4.0"}
            yield index_entry(info, archive.read(member))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    collection = list(published_scores(args.cache))
    def build(entry):
        try:
            return index_entry(entry, download(entry["url"], args.cache))
        except Exception as exc:
            print(f'{entry["url"]}: {exc}', flush=True)
            raise
    with ThreadPoolExecutor(max_workers=6) as pool:
        editions = [row for row in pool.map(build, collection) if row]
    editions.extend(rother_editions(Path(__file__).resolve().parents[1] / "src/piano_scribe/data/rother-wtc.zip"))
    content = json.dumps({"version": 1, "editions": editions}, ensure_ascii=False, separators=(",", ":")).encode()
    args.output.write_bytes(gzip.compress(content, mtime=0))
    print(f"Indexed {len(editions)} editions", flush=True)


if __name__ == "__main__":
    main()
