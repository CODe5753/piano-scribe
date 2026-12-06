"""Recall of the unmodified edition shortlist on real ASAP performance MIDI recordings."""

import argparse
import csv
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote
from urllib.request import urlopen

from duet.midi import read_performance_midi

from piano_scribe.catalogue import catalogue_entries, performance_candidates

REPOSITORY = "fosfrancesco/asap-dataset"
REVISION = "afc815c75c42e83a79c03feb6da8a35e77d4c6b8"
RAW = f"https://raw.githubusercontent.com/{REPOSITORY}/{REVISION}/"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--selection", choices=("first", "last-distinct"), default="first")
    args = parser.parse_args()
    with urlopen(RAW + "metadata.csv", timeout=20) as response:
        rows = csv.DictReader(StringIO(response.read().decode()))
        performances = {}
        for row in rows:
            performances.setdefault(row["xml_score"], []).append(row["midi_performance"])
    selected = {score: paths[0] for score, paths in performances.items()}
    if args.selection == "last-distinct":
        selected = {score: paths[-1] for score, paths in performances.items() if paths[-1] != paths[0]}
    # One actual performance per distinct published score path, as ordered in
    # ASAP's pinned metadata. No tuning, manual filtering or title input.
    entries = catalogue_entries()

    def test(pair):
        expected, source = pair
        local = args.cache / source
        if not local.is_file():
            local.parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=local.parent) as tmp, urlopen(RAW + quote(source), timeout=25) as response:
                staged = Path(tmp) / "performance.mid"
                staged.write_bytes(response.read())
                staged.replace(local)
        data = read_performance_midi(local)
        ranked = performance_candidates(data, entries)
        expected_url = RAW + quote(expected)
        rank = next((i for i, (_, edition) in enumerate(ranked, 1) if edition["url"] == expected_url), None)
        return {"performance": source, "target": expected, "rank": rank, "candidates": len(ranked)}

    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(test, sorted(selected.items())))
    hits = Counter(r["rank"] for r in results)
    print(json.dumps({"revision": REVISION, "selection": args.selection, "catalogue_size": len(entries), "denominator": len(results),
                      "exact_path_top1": hits[1], "exact_path_top5": len(results) - hits[None],
                      "missed": [r for r in results if r["rank"] is None]}, indent=2))


if __name__ == "__main__":
    main()
