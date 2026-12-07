"""Re-run the fixed YouTube, lossless and timing comparisons against a new installed build."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import quote
from urllib.request import Request, urlopen

import pikepdf
from catalogue_evaluation import gold_events, sha256, verify_pdf
from engraved_events import engraved_events
from goldberg import MIDI_SHA256, gold
from reference_audit import extract_first_movement
from smd import EDITIONS, PIECES, metric_counts, pitchwise_matching, written_events

from piano_scribe.recording_clock import compare_recordings

HERE = Path(__file__).resolve().parent
LOCK = json.loads((HERE / "field-input-lockbox.json").read_text())
MASTER_NAME = "Kimiko Ishizaka - J.S. Bach- -Open- Goldberg Variations, BWV 988 (Piano) - 02 Variatio 1 a 1 Clav..flac"
MASTER_URL = "https://archive.org/download/OpenGoldbergVariations/" + quote(MASTER_NAME)
MUTOPIA_URL = "https://www.mutopiaproject.org/ftp/BachJS/BWV988/bwv-988-v01/bwv-988-v01.mid"


def artifact(cache, url, digest, name):
    path = cache / name
    if path.is_file() and sha256(path) == digest:
        return path
    with NamedTemporaryFile(dir=cache, delete=False) as target:
        scratch = Path(target.name)
        try:
            request = Request(url, headers={"User-Agent": "Piano-Scribe/0.5 (+https://github.com/CODe5753/piano-scribe)"})
            with urlopen(request, timeout=40) as stream:
                while block := stream.read(262144):
                    target.write(block)
            target.flush()
            if sha256(scratch) != digest:
                raise ValueError(f"Published digest differs for {url}")
            os.replace(scratch, path)
        finally:
            scratch.unlink(missing_ok=True)
    return path


def run_case(root, name, source, notes, edition, *, score_only, timing_reference=None, no_reference=False):
    folder = root / name
    row = {"title": name, "source": source, "edition_sha256": sha256(edition)}
    try:
        if not score_only:
            command = [sys.executable, str(HERE / "public_cli.py"), source, "--title", name, "-o", str(root)]
            if timing_reference:
                command.extend(["--timing-reference", str(timing_reference)])
            if no_reference:
                command.append("--no-reference")
            run = subprocess.run(command, check=True, text=True, stdout=subprocess.PIPE)
            folder = Path(run.stdout.strip().splitlines()[-1]).parent
        report = json.loads((folder / "report.json").read_text())
        if report["source"] != source:
            raise ValueError(f"CLI report has a different input ({report['source']})")
        pages = verify_pdf(folder / "score.pdf")
        if pages != report["pdf_pages"]:
            raise ValueError("Report and rendered page count differ")
        written = written_events(folder / "score.musicxml", full_edition=True)[0]
        count = len(pitchwise_matching(notes, written, 1/16))
        row.update(score=metric_counts(len(notes), len(written), count), pages=pages, audio_seconds=report["audio_seconds"],
                   measures=report["notation"]["measures"], mode=report["notation"]["mode"],
                   version=report["versions"]["piano-scribe"], output=str(folder),
                   catalogue_source=(report["notation"].get("catalogue") or {}).get("source"),
                   input_quality=report.get("input_quality"), pdf_sha256=sha256(folder / "score.pdf"),
                   xml_sha256=sha256(folder / "score.musicxml"), midi_sha256=sha256(folder / "performance.mid"))
        if "practice_score" in report["notation"]:
            try:
                practice_xml = folder / "practice.musicxml"
                practice = written_events(practice_xml, full_edition=True)[0]
                row["first_visit_practice"] = {
                    "score": metric_counts(len(notes), len(practice), len(pitchwise_matching(notes, practice, 1 / 16))),
                    "measures": report["notation"]["practice_score"]["measures"], "pages": verify_pdf(folder / "practice.pdf"),
                    "xml_sha256": sha256(practice_xml), "pdf_sha256": sha256(folder / "practice.pdf"),
                }
            except (OSError, ValueError, pikepdf.PdfError) as exc:
                row["practice_error"] = str(exc)
        if edition.suffix == ".krn":
            # The primary score above counts written bars. A secondary view lets
            # readers distinguish unfolded repeats from pitch or beat mistakes.
            try:
                ref_playback = engraved_events(edition, True)
                out_playback = engraved_events(folder / "score.musicxml", True)
                matched = len(pitchwise_matching(ref_playback, out_playback, 1 / 16))
                row["playback_order"] = metric_counts(len(ref_playback), len(out_playback), matched)
            except (ValueError, KeyError, IndexError, RuntimeError) as exc:
                row["playback_error"] = str(exc)
    except (OSError, ValueError, KeyError, IndexError, pikepdf.PdfError, subprocess.CalledProcessError) as exc:
        row.update(score=metric_counts(len(notes), 0, 0), pages=0, error=str(exc))
    return row


def time_controls(master, cache):
    filters = {
        "start_1.37s": "adelay=1370:all=1",
        "clock_rate_44320_over_44100": "aresample=44100,asetrate=44320,aresample=44100",
        "tempo_only_1.005": "atempo=1.005",
        "insert_1s_at_55": ("asplit[a][b];[a]atrim=end=55,asetpts=PTS-STARTPTS[l];"
                             "[b]atrim=start=55,asetpts=PTS-STARTPTS,adelay=1000:all=1[r];"
                             "[l][r]concat=n=2:v=0:a=1"),
        "cut_54_to_56": r"aselect=not(between(t\,54\,56)),asetpts=N/SR/TB",
    }
    results = {}
    for name, effect in filters.items():
        with NamedTemporaryFile(dir=cache, suffix=".flac") as variant:
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(master),
                            "-af", effect, "-ar", "44100", variant.name], check=True)
            results[name] = compare_recordings(Path(variant.name), master)
    return results


def historical_cases(cache, ondine):
    previous = json.loads((HERE / "release-041-results.json").read_text())
    if not ondine.is_file():
        book = artifact(cache, "https://scorebase.org/scores/209605/file/mxl?download=true",
                        "4553590fe01cfd00ca950ec778c773dceccdab81e6ac20400e72030f919c6e79", "gaspard.mxl")
        ondine = cache / "ondine-first-movement.musicxml"
        extract_first_movement(book, ondine)
    if sha256(ondine) != previous["independent_ondine_edition_sha256"]:
        raise ValueError("The Ondine edition differs from the release-041 evaluation")
    for case in previous["ravel_youtube_recordings"]:
        yield Path(case["current"]["output"]).name, case["source_url"], ondine, gold_events(ondine)
    for case in previous["other_youtube_performances"]:
        digest = case["reference_sha256"]
        if digest == MIDI_SHA256:
            edition = artifact(cache, MUTOPIA_URL, digest, "goldberg-mutopia.mid")
            notes = gold(edition)
        else:
            piece = next(p for p in PIECES.values() if p.edition_hash == digest)
            edition = artifact(cache, EDITIONS + piece.edition, digest, piece.edition)
            notes = gold_events(edition)
        yield Path(case["output"]).name, case["source_url"], edition, notes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=["ragtime", "timing", "historical"])
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--score-only", action="store_true", help="audit already rendered folders of the fixed titles")
    parser.add_argument("--cache", type=Path, default=Path(".benchmark-cache/input-study"))
    parser.add_argument("--ondine", type=Path, default=Path(".benchmark-cache/independent-editions/ravel-ondine-pdmx.musicxml"))
    args = parser.parse_args()
    args.cache.mkdir(exist_ok=True, parents=True)
    args.output.mkdir(exist_ok=True, parents=True)
    rows = []
    data = {"register_sha256": sha256(HERE / "field-input-lockbox.json"), "recordings": rows}
    if args.group == "historical":
        data["historical_results_sha256"] = sha256(HERE / "release-041-results.json")
        for name, media, edition, notes in historical_cases(args.cache, args.ondine):
            rows.append(run_case(args.output, name, media, notes, edition, score_only=args.score_only))
    elif args.group == "ragtime":
        for work in LOCK["works"]:
            url = f"https://raw.githubusercontent.com/craigsapp/joplin/{LOCK['scores_commit']}/{work['score']}"
            edition = artifact(args.cache, url, work["score_sha256"], Path(work["score"]).name)
            notes = gold_events(edition, native_humdrum=True)
            rows.append(run_case(args.output, work["title"], "https://www.youtube.com/watch?v=" + work["video"],
                                 notes, edition, score_only=args.score_only))
    else:
        controls = LOCK["timing_controls"]
        master = artifact(args.cache, MASTER_URL, controls["master_sha256"], "goldberg-master.flac").resolve()
        edition = artifact(args.cache, MUTOPIA_URL, MIDI_SHA256, "goldberg-mutopia.mid")
        notes = gold(edition)
        for title, media in [("Goldberg - studio FLAC", str(master)),
                             ("Goldberg - studio YouTube", "https://www.youtube.com/watch?v=" + controls["probable_same_take"]),
                             ("Goldberg - earlier YouTube", "https://www.youtube.com/watch?v=" + controls["known_different_take"])]:
            rows.append(run_case(args.output, title, media, notes, edition, score_only=args.score_only,
                                 timing_reference=master if media.startswith("https:") else None))
        data["known_transforms"] = time_controls(master, args.cache)
    scores = [row["score"] for row in rows]
    data["macro_f1"] = sum(2 * s["matched"] / max(1, s["reference"] + s["predicted"]) for s in scores) / len(rows)
    data["pooled"] = metric_counts(*(sum(s[k] for s in scores) for k in ("reference", "predicted", "matched")))
    args.json.parent.mkdir(exist_ok=True, parents=True)
    args.json.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    if any("error" in row for row in rows):
        sys.exit(1)


if __name__ == "__main__":
    main()
