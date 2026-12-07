"""Replay frozen MusicXML through the production engraver and audit the two score readers."""

import argparse
import json
import shutil
from collections import Counter
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path

from catalogue_evaluation import sha256 as file_hash
from catalogue_evaluation import verify_pdf
from engraved_events import engraved_events
from lxml import etree
from smd import metric_counts, pitchwise_matching, written_events

from piano_scribe import render, score_tuplets


def score_content(path):
    # Preserve the location, attributes and contents of every original bracket.
    # Hash all remaining XML, including divisions, note durations, rests, voices,
    # staves, measures, repeats, credits, line layout and playback directions.
    parser = etree.XMLParser(remove_blank_text=True, resolve_entities=False, no_network=True)
    tree = etree.parse(str(path), parser)
    markers = Counter()
    for index, note in enumerate(tree.iterfind(".//{*}note")):
        for notations in note.findall("{*}notations"):
            for boundary in notations.findall("{*}tuplet"):
                encoded = etree.tostring(boundary, method="c14n", with_comments=True)
                markers[index, encoded] += 1
                notations.remove(boundary)
            if not len(notations) and not notations.attrib and not (notations.text or "").strip():
                note.remove(notations)
    return sha256(etree.tostring(tree, method="c14n", with_comments=True)).hexdigest(), markers


def clock_agreement(written, xml):
    native = engraved_events(xml, playback=False)
    matched = len(pitchwise_matching(written, native, 1 / 16))
    return dict(metric_counts(len(written), len(native), matched),
                last_written_quarter=written[-1].onset, last_engraved_quarter=native[-1].onset)


def audit(source, directory, title, build_digest):
    directory.mkdir(parents=True, exist_ok=True)
    xml = directory / source.name
    pdf = xml.with_suffix(".pdf")
    receipt = xml.with_suffix(".audit.json")
    original_hash = file_hash(source)
    if receipt.is_file() and pdf.is_file() and xml.is_file():
        old = json.loads(receipt.read_text())
        if (old["original_xml_sha256"] == original_hash and old["engraver_sha256"] == build_digest
                and old["pdf_sha256"] == file_hash(pdf) and old["xml_sha256"] == file_hash(xml)):
            return old
    shutil.copyfile(source, xml)
    original_pages = verify_pdf(source.with_suffix(".pdf"))
    groups = score_tuplets.complete_tuplet_boundaries(xml)
    pages = render.write_pdf(xml, pdf, title=title)
    if verify_pdf(pdf) != pages:
        raise ValueError(f"PDF page verification failed for {pdf}")
    original_data, original_markers = score_content(source)
    new_data, new_markers = score_content(xml)
    extra = new_markers - original_markers
    if (original_data != new_data or original_markers - new_markers or extra.total() != 2 * groups
            or (not groups and file_hash(xml) != original_hash)):
        raise ValueError(f"Unexpected change to the score content of {source}")
    result = {"source": str(source), "groups": groups, "old_pages": original_pages, "pages": pages,
              "original_xml_sha256": original_hash, "xml_sha256": file_hash(xml), "pdf_sha256": file_hash(pdf),
              "content_sha256": new_data, "engraver_sha256": build_digest}
    if groups:
        old_written = written_events(source, full_edition=True)[0]
        new_written = written_events(xml, full_edition=True)[0]
        # A newly drawn bracket may change the reader's descriptive tuplet flag.
        musical_keys = lambda rows: [(n.onset, n.end, n.pitch, n.staff, n.tied) for n in rows]
        if musical_keys(old_written) != musical_keys(new_written):
            raise ValueError(f"Printed note data changed in {xml}")
        result.update(clock_before=clock_agreement(old_written, source), clock_after=clock_agreement(new_written, xml))
    receipt.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", action="append", nargs=3, metavar=("NAME", "DIRECTORY", "COUNT"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--json", type=Path, required=True)
    args = parser.parse_args()
    build_digest = sha256((file_hash(Path(score_tuplets.__file__)) + file_hash(Path(render.__file__))
                           + file_hash(Path(__file__)) + version("verovio")).encode()).hexdigest()
    rows = []
    for name, location, expected in args.group:
        root = Path(location)
        reports = [p for p in sorted(root.rglob("report.json")) if
                   not any(part.startswith(".") for part in p.relative_to(root).parts)]
        if len(reports) != int(expected):
            parser.error(f"{name} expected {expected} complete input bundles, found {len(reports)}")
        for path in reports:
            original = json.loads(path.read_text())
            if original["versions"]["piano-scribe"] != "0.5.0":
                raise ValueError(f"Expected frozen 0.5.0 score in {path}")
            for stem in ("score", "practice"):
                source = path.parent / f"{stem}.musicxml"
                if stem == "practice" and not source.exists():
                    continue
                target = args.output / name / path.parent.relative_to(root)
                row = audit(source, target, original["title"], build_digest)
                rows.append(dict(row, group=name, variant=stem))
            print(name, path.parent.name, flush=True)
    result = {"version": version("piano-scribe"), "scores": len(rows), "pages": sum(r["pages"] for r in rows),
              "changed_scores": sum(bool(r["groups"]) for r in rows), "groups": sum(r["groups"] for r in rows),
              "records": rows}
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print({k: v for k, v in result.items() if k != "records"})


if __name__ == "__main__":
    main()
