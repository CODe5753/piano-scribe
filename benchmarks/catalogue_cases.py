# /// script
# requires-python = ">=3.11,<3.12"
# dependencies = ["remotezip==0.12.3"]
# ///
"""Fetch the preregistered full acoustic test set and independent editions by checksum."""

import argparse
import hashlib
import json
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from zipfile import ZipFile

from remotezip import RemoteZip

BENCHMARKS = Path(__file__).resolve().parent


def valid(path, digest):
    if path.is_file():
        with path.open('rb') as stream:
            return hashlib.file_digest(stream, 'sha256').hexdigest() == digest
    return False


def store(path, data, expected):
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f'Checksum mismatch for {path.name}')
    with TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / path.name
        staged.write_bytes(data)
        staged.replace(path)


def download_gold(resource, rother_archive):
    if 'zip_member' in resource:
        with ZipFile(rother_archive) as zipped:
            return zipped.read(resource['zip_member'])

    headers = {'User-Agent': 'Piano-Scribe-Benchmark/1.0'}
    try:
        with urlopen(Request(resource['url'], headers=headers), timeout=60) as response:
            data = response.read()
    except OSError:
        if 'original_archive' not in resource:
            raise
    else:
        if 'original_archive' not in resource or hashlib.sha256(data).hexdigest() == resource['sha256']:
            return data

    # Some corpus exports are only available in a large compressed tarball.
    # Stream the original when the byte-identical, per-score mirror is unavailable.
    with (urlopen(Request(resource['original_archive'], headers=headers), timeout=180) as response,
          tarfile.open(fileobj=response, mode='r|gz') as archive):
        for entry in archive:
            if entry.isfile() and entry.name.removeprefix('./') == resource['original_member']:
                return archive.extractfile(entry).read()
    raise FileNotFoundError(resource['original_member'])


def fetch(directory, rother_archive, manifest_file):
    manifest = json.loads(manifest_file.read_text(encoding='utf-8'))
    prefix = manifest.get('file_prefix', 'w')
    directory.mkdir(parents=True, exist_ok=True)
    missing_smd = []
    for case in manifest['cases']:
        index = case['case']
        for ext, folder in [('wav', 'wav_44100_stereo'), ('mid', 'midi')]:
            path, digest = directory / f'{prefix}{index}.{ext}', case[f'{ext}_sha256']
            if not valid(path, digest):
                missing_smd.append((path, f"{folder}/{case['recording']}.{ext}", digest))
        for resource in case['gold_files']:
            path, digest = directory / resource['filename'], resource['sha256']
            if valid(path, digest):
                continue
            store(path, download_gold(resource, rother_archive), digest)
        mask = directory / f'mask-{index}.json'
        mask.write_text(json.dumps(case['catalogue_mask'], indent=2) + '\n')
    if missing_smd:
        with RemoteZip(manifest['smd_archive'], timeout=120) as archive:
            for path, member, digest in missing_smd:
                store(path, archive.read(member), digest)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--rother-archive', type=Path,
                        default=BENCHMARKS.parent / 'src/piano_scribe/data/rother-wtc.zip')
    parser.add_argument('--manifest', type=Path, default=BENCHMARKS / 'catalogue-cases.json')
    args = parser.parse_args()
    fetch(args.directory, args.rother_archive, args.manifest)
