"""Build the score-specific ASAP clock pack from its registered public sources."""

import argparse
import json
import sys
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote
from urllib.request import urlopen
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "benchmarks/performance_transfer_manifest.json"
MANIFEST_SHA256 = "5654537293db434ae8e90f069d899565570e5bee1d259407ff8e2516e78802e5"
PACK_DIRECTORY = ROOT / "src/piano_scribe/data/performance-templates"


def stage_sources(manifest, directory, source_root):
    score_digest = None
    names = []
    repository = manifest["repository"].removeprefix("https://github.com/")
    for entry in manifest["files"]:
        path = Path(entry["path"])
        if source_root is None:
            url = f"https://raw.githubusercontent.com/{repository}/{manifest['commit']}/{quote(path.as_posix())}"
            with urlopen(url, timeout=30) as remote:
                content = remote.read()
        else:
            content = (source_root / path).read_bytes()
        if len(content) != entry["bytes"] or sha256(content).hexdigest() != entry["sha256"]:
            raise ValueError(f"Source differs from the pinned edition: {path}")
        (directory / path.name).write_bytes(content)
        if path.name == "xml_score.musicxml":
            score_digest = entry["sha256"]
        elif path.suffix == ".mid" and path.name != "midi_score.mid":
            names.append(path.stem)
    return score_digest, sorted(names)


def compact(templates, edition):
    pitches = np.concatenate([t.pitches for t in templates])
    ticks = np.rint(np.concatenate([t.quarters for t in templates]) * 48)
    if np.any((pitches < 0) | (pitches > 127)) or not np.all(np.isfinite(ticks)):
        raise ValueError("Invalid pitch or beat in published templates")
    limit = np.iinfo(np.int16)
    if ticks.min() < limit.min or ticks.max() > limit.max:
        raise ValueError("Written quarter ticks exceed the storage range")
    return {
        "edition": np.asarray(edition.encode("ascii")),
        "names": np.asarray([t.name.encode("ascii") for t in templates]),
        "identities": np.asarray([t.identity.encode("ascii") for t in templates]),
        "offsets": np.cumsum([0, *(len(t.pitches) for t in templates)], dtype="<u4"),
        "pitches": pitches.astype("u1"),
        "ticks": ticks.astype("<i2"),
    }


def build(output_dir, source_root=None):
    manifest_data = MANIFEST.read_bytes()
    if sha256(manifest_data).hexdigest() != MANIFEST_SHA256:
        raise ValueError("The registered source manifest has changed")
    manifest = json.loads(manifest_data)
    # prepare() sees only verified manifest entries, even when the source checkout contains other recordings.
    sys.path.insert(0, str(ROOT / "benchmarks"))
    from performance_transfer import prepare

    output_dir.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=output_dir) as work:
        folder = Path(work)
        edition, expected = stage_sources(manifest, folder, source_root)
        _, templates = prepare(folder)
        if [t.name for t in templates] != expected or len({t.identity for t in templates}) != len(expected):
            raise ValueError("Missing, mislabeled or duplicated registered pianist")
        if edition is None or len(templates) < 3:
            raise ValueError("Need a registered edition and at least three independent performances")
        staged = folder / "pack.npz"
        with ZipFile(staged, "w") as archive:
            for name, values in compact(templates, edition).items():
                stream = BytesIO()
                np.lib.format.write_array(stream, values, version=(1, 0), allow_pickle=False)
                info = ZipInfo(f"{name}.npy", date_time=(1980, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                archive.writestr(info, stream.getvalue(), compress_type=ZIP_DEFLATED, compresslevel=9)
        output = output_dir / f"{edition}.npz"
        staged.replace(output)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, help="local ASAP checkout, otherwise fetch only the registered files")
    parser.add_argument("--output-dir", type=Path, default=PACK_DIRECTORY)
    options = parser.parse_args()
    result = build(options.output_dir, options.source_root)
    print(f"{result}  {result.stat().st_size} bytes  sha256={sha256(result.read_bytes()).hexdigest()}")
