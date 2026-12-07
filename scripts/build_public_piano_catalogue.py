"""Index the ATEPP 1.1 score collection and PDMX's rated classical solo-keyboard subset."""

import argparse
import csv
import gzip
import json
import re
import struct
import tarfile
from hashlib import file_digest, sha1, sha256
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZIP_STORED, ZipFile, ZipInfo

from build_score_catalogue import index_entry, xml_content

from piano_scribe.catalogue import fingerprints
from piano_scribe.reference import read_edition, read_guide

ATEPP = "https://zenodo.org/records/7182820"
ATEPP_ZIP = "https://zenodo.org/api/records/7182820/files/ATEPP-1.1.zip/content"
PDMX = "https://zenodo.org/records/15571083"
PDMX_ZIP = "https://zenodo.org/api/records/15571083/files/mxl.tar.gz/content"
HAYDN_REPO = "craigsapp/haydn-piano-sonatas"
HAYDN_REVISION = "299abc8f11eed4982f9fcddf2fc519b7b50b6214"
CHECKSUMS = {"ATEPP-1.1.zip": "4a670fea0d2a456cc58226493a0778f4",
             "PDMX.csv": "30392ccf38bb63ce70e7afae70f9c88c",
             "mxl.tar.gz": "49ffd75ecf5489c0be6d41182eb11ff7",
             "metadata.tar.gz": "5bc79445090dd2fe5e96cffa77a3461c"}


def checked(directory, name):
    path = directory / name
    with path.open("rb") as source:
        if file_digest(source, "md5").hexdigest() != CHECKSUMS[name]:
            raise ValueError(f"Checksum differs from the Zenodo release for {name}")
    return path


def atepp_editions(path):
    with path.open("rb") as source, ZipFile(path) as archive:
        for member in sorted(archive.infolist(), key=lambda item: item.filename):
            suffix = Path(member.filename).suffix.lower()
            if suffix not in {".musicxml", ".xml", ".mxl"}:
                continue
            data = archive.read(member)
            root = xml_content(data)
            original = root.findtext("identification/source") or ""
            rights = " ".join(el.text or "" for el in root.findall("identification/rights"))
            if any(mark in rights.lower() for mark in ("all rights reserved", "no derivatives", "by-nd", "by-nc-nd")):
                continue
            source.seek(member.header_offset + 26)
            name_size, extra_size = struct.unpack("<HH", source.read(4))
            offset = member.header_offset + 30 + name_size + extra_size
            entry = {"collection": "ATEPP", "title": " · ".join(member.filename.split("/")[:-1]).replace("_", " "),
                     "url": ATEPP_ZIP, "page": ATEPP, "license": "ATEPP v1.1 · CC BY 4.0",
                     "credit": "H. Zhang, J. Tang, S. R. M. Rafee, S. Dixon, G. Fazekas & G. Wiggins · ATEPP. "
                               + " ".join(filter(None, (rights, original))),
                     "source_member": member.filename, "original_source": original,
                     "zip_range": [offset, member.compress_size, member.compress_type], "suffix": suffix}
            row = index_entry(entry, data)
            if row:
                yield row


def pdmx_rows(index):
    with index.open(encoding="utf-8", newline="") as source:
        return [row for row in csv.DictReader(source)
                if row["tracks"] in {"0", "0-0"} and row["subset:all_valid"] == "True"
                and row["subset:rated_deduplicated"] == "True" and row["subset:no_license_conflict"] == "True"
                and row["license"] in {"cc-zero", "publicdomain"} and int(row["n_notes"]) >= 150
                and "classical" in row["genres"].split("-")]


def extract_members(archive, directory, names):
    directory.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "r|gz", bufsize=256 * 1024) as stream:
        for item in stream:
            name = Path(item.name).name
            if name in names and item.isfile():
                (directory / name).write_bytes(stream.extractfile(item).read())


def pdmx_editions(rows, extracted):
    for row in sorted(rows, key=lambda r: r["metadata"]):
        meta = json.loads((extracted / "metadata" / Path(row["metadata"]).name).read_bytes())["data"]["score"]
        if meta["license"] != row["license"] or str(meta["id"]) != Path(row["metadata"]).stem:
            raise ValueError(f"File/edition grant disagrees for {row['metadata']}")
        data = (extracted / "mxl" / Path(row["mxl"]).name).read_bytes()
        grant = "CC0 1.0" if meta["license"] == "cc-zero" else "Public domain"
        digest = sha256(data).hexdigest()
        entry = {"collection": "PDMX", "title": meta["title"], "url": PDMX_ZIP, "page": meta["url"], "license": grant,
                 "credit": f"{meta['user']['name']} · PDMX, P. Long, Z. Novack, T. Berg-Kirkpatrick & J. McAuley",
                 "archive": "pdmx-classical.zip", "member": f"{digest}.mxl", "source_member": row["mxl"],
                 "original_source": meta["url"]}
        result = index_entry(entry, data)
        if result:
            yield result, data


def haydn_editions(cache):
    cache.mkdir(parents=True, exist_ok=True)
    tree = cache / "tree.json"
    if not tree.exists():
        url = f"https://api.github.com/repos/{HAYDN_REPO}/git/trees/{HAYDN_REVISION}?recursive=1"
        with urlopen(Request(url, headers={"User-Agent": "Piano-Scribe"}), timeout=30) as stream:
            tree.write_bytes(stream.read())
    for item in sorted(json.loads(tree.read_bytes())["tree"], key=lambda row: row["path"]):
        member = item["path"]
        if not member.startswith("kern/") or not member.endswith(".krn"):
            continue
        url = f"https://raw.githubusercontent.com/{HAYDN_REPO}/{HAYDN_REVISION}/{member}"
        path = cache / Path(member).name
        if not path.exists():
            with urlopen(Request(url, headers={"User-Agent": "Piano-Scribe"}), timeout=30) as stream:
                path.write_bytes(stream.read())
        data = path.read_bytes()
        if sha1(f"blob {len(data)}\0".encode() + data).hexdigest() != item["sha"]:
            raise ValueError(f"Git blob differs for {member}")
        metadata = dict(line[3:].split(": ", 1) for line in data.decode().splitlines()
                        if line.startswith("!!!") and ": " in line)
        if "CC BY-NC-SA 4.0" not in metadata.get("YEM", ""):
            continue
        guide = read_guide(read_edition(path))
        yield {"collection": "Sapp Haydn", "title": f"Joseph Haydn · {metadata['OTL']} · {metadata.get('OMV', '')}",
               "url": url, "page": f"https://github.com/{HAYDN_REPO}/blob/{HAYDN_REVISION}/{member}",
               "license": "CC BY-NC-SA 4.0", "credit": "Craig Stuart Sapp · Joseph Haydn, Universal Edition (1901).",
               "sha256": sha256(data).hexdigest(), "attacks": len(guide.pitches),
               "sketch": sorted(fingerprints(guide.pitches))[:128]}


def write_release(directory, rows, extracted, atepp, haydn):
    directory.mkdir(parents=True, exist_ok=True)
    entries = list(haydn_editions(haydn))
    pdmx_ids = set()
    printed = set()
    with ZipFile(directory / "pdmx-classical.zip", "w") as archive:
        for entry, data in pdmx_editions(rows, extracted):
            if entry["sha256"] in printed:
                continue
            printed.add(entry["sha256"])
            info = ZipInfo(entry["member"], date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_STORED
            info.external_attr = 0o644 << 16
            archive.writestr(info, data)
            entries.append(entry)
            pdmx_ids.add(entry["page"].rstrip("/").split("/")[-1])
    for entry in atepp_editions(atepp):
        author = re.search(r"musescore\.com/(?:.*/)?scores?/(\d+)", entry["original_source"], re.IGNORECASE)
        # A MuseScore re-export in two research collections is one edition. Prefer
        # the individually licensed, locally available file if both point to it.
        if not author or author.group(1) not in pdmx_ids:
            entries.append(entry)
    raw = json.dumps({"version": 1, "editions": [dict(entry, catalogue_extension=True) for entry in entries]},
                     ensure_ascii=False, separators=(",", ":")).encode()
    (directory / "public-score-index.json.gz").write_bytes(gzip.compress(raw, mtime=0))
    print(f"Indexed {len(entries)} editions, including {len(printed)} public-domain PDMX scores.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_archives", type=Path, help="The four named files from the two pinned Zenodo records.")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = pdmx_rows(checked(args.source_archives, "PDMX.csv"))
    extracted = args.source_archives / "selected"
    for kind in ("metadata", "mxl"):
        extract_members(checked(args.source_archives, f"{kind}.tar.gz"), extracted / kind,
                        {Path(row[kind]).name for row in rows})
    write_release(args.output, rows, extracted, checked(args.source_archives, "ATEPP-1.1.zip"),
                  args.source_archives / "sapp-haydn")


if __name__ == "__main__":
    main()
