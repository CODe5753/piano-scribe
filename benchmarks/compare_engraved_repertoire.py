"""Regrade the same 28 performances against fixed editions through music21 and the PDF engraver."""

import argparse
import hashlib
import json
import warnings
from collections import defaultdict
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path
from statistics import mean

from broader_notation import cases as historical_smd
from catalogue_evaluation import gold_events, sha256, verify_pdf
from engraved_events import engraved_events
from expanded_audio_grade import printed_notes
from field_inputs import LOCK, historical_cases
from smd import metric_counts, pitchwise_matching, written_events

HERE = Path("benchmarks")
OUT = Path("outputs/accuracy-v051/engraving")
CACHE = Path(".benchmark-cache/engraved-repertoire")
SOURCES = ("historical", "independent", "ragtime", "field")
COUNTS = ("matched", "reference", "predicted")
READERS = ("music21", "verovio")
RELEASES = ("0.4.1", "0.5.1")


def read(path):
    return json.loads(Path(path).read_bytes())


def scores(reference, prediction):
    return metric_counts(len(reference), len(prediction), len(pitchwise_matching(reference, prediction, 1 / 16)))


def f1(s):
    return 2 * s["matched"] / (s["reference"] + s["predicted"])


def counts(s):
    return {k: s[k] for k in COUNTS}


def source_hashes(record):
    return (record["midi_sha256"], record.get("xml_sha256") or record["score_xml_sha256"],
            record.get("pdf_sha256") or record["score_pdf_sha256"])


@dataclass
class Case:
    name: str
    work: str
    old: Path
    new: Path
    edition: Path
    notes: list
    published: tuple[dict, dict]
    edition_sha: str
    original_files: tuple[tuple, tuple]


def inventory(group):
    if group == "historical":
        logged = read(HERE / "broader_notation_results.json")["runs"]
        frozen = {r["key"]: (r, c) for r, c in zip(logged["old_default"], logged["new_default"], strict=True)
                  if r["key"] == c["key"]}
        regression = {r["baseline_performance_midi_sha256"]: r for r in
                      read(".benchmark-cache/expanded-audio-lockbox/historical-midi-results.json")["cases"]}
        locations = {}
        for receipt in (OUT / group).rglob("score.audit.json"):
            midi = Path(read(receipt)["source"]).with_name("performance.mid")
            digest = sha256(midi)
            if digest in locations:
                raise ValueError(f"Duplicate historical performance {midi}")
            locations[digest] = receipt.parent
        for key, folder, edition, native, _ in historical_smd():
            old, new = frozen[key]
            assert old["gold_sha256"] == new["gold_sha256"] and old["midi_sha256"] == new["midi_sha256"] == sha256(folder / "performance.mid")
            prior = regression[old["midi_sha256"]]
            original_files = tuple(tuple(prior[prefix + suffix] for suffix in ("_performance_midi_sha256", "_xml_sha256", "_pdf_sha256"))
                                   for prefix in ("baseline", "candidate"))
            yield Case(key, key, folder, locations[old["midi_sha256"]], edition,
                       gold_events(edition, native_humdrum=native), (old, new), old["gold_sha256"], original_files)
    elif group == "independent":
        for row in read(HERE / "expanded-audio-results.json")["cases"]:
            name = f"Case {row['case']}"
            assets = Path(f".benchmark-cache/expanded-audio-lockbox/c{row['case']}")
            edition, = [p for p in [assets / "score.krn", assets / "score.tsv", assets / "score.musicxml"] if p.is_file()]
            old, new = [row["versions"][v]["default"] for v in ("v041", "v050")]
            assert old["gold_sha256"] == new["gold_sha256"]
            yield Case(name, row["work"], Path(old["output"]), OUT / group / name, edition,
                       printed_notes(edition, native_humdrum=edition.suffix == ".krn"),
                       (old["printed_score"], new["printed_score"]), old["gold_sha256"], (source_hashes(old), source_hashes(new)))
    elif group == "ragtime":
        pair = [{r["title"]: r for r in read(HERE / f"field-ragtime-{v}.json")["recordings"]} for v in ("baseline", "results")]
        for work in LOCK["works"]:
            name = work["title"]
            old, new = (v[name] for v in pair)
            edition = Path(".benchmark-cache/input-study") / Path(work["score"]).name
            assert old["edition_sha256"] == new["edition_sha256"] == work["score_sha256"]
            yield Case(name, name, Path(old["output"]), OUT / group / name, edition, gold_events(edition, native_humdrum=True),
                       (old["score"], new["score"]), old["edition_sha256"], (source_hashes(old), source_hashes(new)))
    else:
        release = read(HERE / "release-041-results.json")
        baseline = {Path(r["output"]).name: r for r in [*[j["current"] for j in release["ravel_youtube_recordings"]],
                                                         *release["other_youtube_performances"]]}
        current = {r["title"]: r for r in read(HERE / "field-historical-results.json")["recordings"]}
        for name, _, edition, notes in historical_cases(Path(".benchmark-cache/input-study"),
                                                       Path(".benchmark-cache/independent-editions/ravel-ondine-pdmx.musicxml")):
            old, new = baseline[name], current[name]
            gold_sha = old.get("reference_sha256", release["independent_ondine_edition_sha256"])
            assert new["edition_sha256"] == gold_sha
            yield Case(name, "Ravel - Ondine" if name.endswith(" - Ravel Ondine") else name,
                       Path(old["output"]), OUT / group / name, edition, notes, (old["score"], new["score"]), gold_sha,
                       (source_hashes(old), source_hashes(new)))


def read_output(xml, edition_key, reference, implementation):
    inputs = {"xml_sha256": sha256(xml), "edition_and_events_sha256": edition_key, "reader_build": implementation}
    key = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    path = CACHE / f"{key}.json"
    if path.is_file():
        return read(path)
    written = written_events(xml, full_edition=True)[0]
    rendered = engraved_events(xml, False)
    result = {**inputs, "music21": scores(reference, written), "verovio": scores(reference, rendered),
              "readers_against_each_other": scores(written, rendered),
              "last_onset_quarters": {"music21": written[-1].onset, "verovio": rendered[-1].onset}}
    path.write_text(json.dumps(result) + "\n")
    return result


def evaluate(case, group, implementation):
    edition_sha = sha256(case.edition)
    if edition_sha != case.edition_sha:
        raise ValueError(f"Independent edition changed for {case.name}")
    event_hash = hashlib.sha256(json.dumps([(q.onset, q.pitch) for q in case.notes], separators=(",", ":")).encode()).hexdigest()
    edition_key = hashlib.sha256((edition_sha + event_hash).encode()).hexdigest()
    receipt = read(case.new / "score.audit.json")
    earlier = Path(receipt["source"])
    if sha256(earlier) != receipt["original_xml_sha256"]:
        raise ValueError(f"The XML submitted to the final renderer has changed for {case.name}")
    result = {"group": group, "name": case.name, "work": case.work, "edition": str(case.edition), "edition_sha256": edition_sha,
              "reference_events_sha256": event_hash, "eligible_reference_events": len(case.notes)}
    side = case.edition.with_suffix(".measures.tsv")
    if case.edition.suffix == ".tsv" and side.is_file():
        result["reference_measures_sha256"] = sha256(side)
    for release, folder, bundle, published, original_files in zip(
        RELEASES, (case.old, case.new), (case.old, earlier.parent), case.published, case.original_files, strict=True
    ):
        report = read(bundle / "report.json")
        observed = tuple(sha256(bundle / name) for name in ("performance.mid", "score.musicxml", "score.pdf"))
        if observed != original_files:
            raise ValueError(f"Frozen performance, XML or PDF differs from its earlier run for {case.name}/{release}")
        xml, pdf = folder / "score.musicxml", folder / "score.pdf"
        value = read_output(xml, edition_key, case.notes, implementation)
        pages, pdf_digest = verify_pdf(pdf), sha256(pdf)
        if release == "0.5.1":
            if value["xml_sha256"] != receipt["xml_sha256"] or pdf_digest != receipt["pdf_sha256"] or pages != receipt["pages"]:
                raise ValueError(f"Corrected PDF or score differs from its renderer receipt for {case.name}")
        elif pages != report["pdf_pages"]:
            raise ValueError(f"Page count differs from the production report for {case.name}")
        if counts(published) != counts(value["music21"]):
            raise ValueError(f"Published primary mismatch {case.name}/{release}: {counts(published)} vs {counts(value['music21'])}")
        if report["versions"]["piano-scribe"] != ("0.4.1" if release == "0.4.1" else "0.5.0"):
            raise ValueError(f"Unexpected source release for {folder}")
        result[release] = {k: v for k, v in value.items() if k not in ("edition_and_events_sha256", "reader_build")}
        result[release].update(xml=str(xml), pdf=str(pdf), pdf_sha256=pdf_digest, pdf_verified_pages=pages,
                               detected_midi=str(bundle / "performance.mid"), midi_sha256=observed[0],
                               original_source_pdf_sha256=observed[2], original_source_files_verified=True,
                               mode=report["notation"]["mode"], published_music21_counts=counts(published))
    result["fixed_source"] = {"receipt": str(case.new / "score.audit.json"), "engraver_sha256": receipt["engraver_sha256"],
                              "original_050_xml": str(earlier), "original_050_xml_sha256": receipt["original_xml_sha256"],
                              "tuplet_groups_completed": receipt["groups"]}
    direct = Path("outputs/accuracy-v051/youtube") / case.name
    if group == "ragtime" and (direct / "report.json").is_file():
        xml = direct / "score.musicxml"
        data = read_output(xml, edition_key, case.notes, implementation)
        same_counts = all(counts(data[k]) == counts(result["0.5.1"][k]) for k in READERS)
        official = next(row for row in read(HERE / "field-ragtime-051-results.json")["recordings"] if row["title"] == case.name)
        if (counts(official["score"]) != counts(data["music21"]) or official["xml_sha256"] != data["xml_sha256"]
                or official["midi_sha256"] != sha256(direct / "performance.mid") or official["pdf_sha256"] != sha256(direct / "score.pdf")):
            raise ValueError(f"Fresh 0.5.1 URL artifact differs from its registered result for {case.name}")
        result["actual_051_audio_cli_control"] = {"folder": str(direct), "xml_sha256": sha256(xml),
             "pdf_sha256": sha256(direct / "score.pdf"), "pdf_verified_pages": verify_pdf(direct / "score.pdf"),
             "midi_sha256": sha256(direct / "performance.mid"), "counts_equal_to_reengraving_for_both_readers": same_counts,
             **{k: data[k] for k in READERS}}
    return result


def aggregate(rows):
    works = defaultdict(list)
    for r in rows:
        works[r["work"]].append(r)
    by_work = [{"work": work, "recording_count": len(records),
                **{release: {reader: mean(f1(r[release][reader]) for r in records) for reader in READERS}
                   for release in RELEASES}} for work, records in works.items()]
    out = {"work_count": len(works), "recording_count": len(rows), "by_work": by_work}
    for release in RELEASES:
        out[release] = {"verified_pdfs": len(rows), "verified_pages": sum(r[release]["pdf_verified_pages"] for r in rows)}
        for reader in READERS:
            values = [w[release][reader] for w in by_work]
            total = {key: sum(r[release][reader][key] for r in rows) for key in COUNTS}
            out[release][reader] = {"equally_weighted_work_macro_f1": mean(values), "works_at_least_99_percent": sum(n >= 0.99 for n in values),
                                    "equally_weighted_recording_macro_f1": mean(f1(row[release][reader]) for row in rows),
                                    "pooled_recordings": {**total, "f1": f1(total)}}
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--groups", choices=SOURCES, nargs="+", default=SOURCES)
    parser.add_argument("--output", type=Path, default=HERE / "release-051-results.json")
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    builds = {p: version(p) for p in ("music21", "verovio", "mir_eval", "pikepdf")}
    build = hashlib.sha256(("".join(sha256(HERE / f) for f in ("smd.py", "engraved_events.py", "catalogue_evaluation.py", "expanded_audio_grade.py"))
                            + json.dumps(builds, sort_keys=True)).encode()).hexdigest()
    rows = []
    for group in args.groups:
        for case in inventory(group):
            row = evaluate(case, group, build)
            rows.append(row)
            print(group, case.name, *(round(f1(row[v][r]) * 100, 2) for v in RELEASES for r in READERS), flush=True)
    if set(args.groups) != set(SOURCES):
        return
    sources = ("broader_notation_results.json", "expanded-audio-results.json", "field-ragtime-baseline.json",
               "field-ragtime-results.json", "field-ragtime-051-results.json", "release-041-results.json", "field-historical-results.json")
    result = {"work_weighting": "one vote per composition, first averaging the three Ondine performances with equal weight",
              "scoring": "same fixed edition event list for both outputs and both readers; pitch and written onset within 1/16 quarter, one-to-one, first regular attacks aligned; published Goldberg uses the registered expanded Mutopia MIDI",
              "scope": "primary full PDFs only, 0.4.1 compared with frozen 0.5.0 notation passed through the 0.5.1 production renderer",
              "frozen_source_commits": {"0.4.1": read(HERE / "release-041-results.json")["source_commit"],
                                        "0.5.0": "1f0d72b33093aa4330144e811a47f4b49dc04172",
                                        "0.5.1": "34808f3dfbb1b2aa9f8592b6e8b18c13e71ebdda"},
              "published_primary_inputs": {name: sha256(HERE / name) for name in sources},
              "historical_source_regression_sha256": sha256(Path(".benchmark-cache/expanded-audio-lockbox/historical-midi-results.json")),
              "comparison_script_sha256": sha256(Path(__file__)),
              "versions": builds, "reader_build": build, "summary": aggregate(rows),
              "by_group": {k: aggregate([r for r in rows if r["group"] == k]) for k in SOURCES}, "recordings": rows}
    if len(rows) != 28 or result["summary"]["work_count"] != 26:
        raise ValueError("Expected the registered 28 recordings of 26 works")
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        main()
