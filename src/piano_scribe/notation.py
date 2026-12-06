"""Turn performed key events into an editable piano grand staff."""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

import numpy as np

MODEL_ID = "Wayne42/DuET"
MODEL_REVISION = "27e1ed4d66c5e36fdc656517317ffeb65e6fc58e"


def validate_hints(bpm: float | None, meter: str | None, beat_scale: float | None = None) -> None:
    if bpm is not None and (not math.isfinite(bpm) or not 1 <= bpm <= 600):
        raise ValueError("Tempo must be a finite number between 1 and 600 quarter notes per minute.")
    if meter is not None and not re.fullmatch(r"(?:[1-9]|[12][0-9]|3[0-2])/(?:1|2|4|8|16)", meter):
        raise ValueError("Use a time signature such as 4/4, 3/4 or 6/8 (1–32 beats, denominator 1/2/4/8/16).")
    if beat_scale is not None and (not math.isfinite(beat_scale) or not 1 / 16 <= beat_scale <= 16):
        raise ValueError("Beat scale must be a finite number between 1/16 and 16.")
    if bpm is not None and beat_scale not in (None, 1):
        raise ValueError("Beat scale applies to an inferred tempo. Choose --beat-scale or --bpm.")


def _audit(xml: Path) -> tuple[Counter[int], dict]:
    """Count real attacks; tied continuations and rests must never inflate retention."""
    root = ET.parse(xml).getroot()
    parts = root.findall("part")
    if len(parts) != 1 or parts[0].findtext("measure/attributes/staves") != "2":
        raise ValueError("Engraver did not produce a single two-staff piano part.")
    pitches = Counter()
    staff_notes = Counter()
    steps = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
    for event in parts[0].iter("note"):
        pitch = event.find("pitch")
        if pitch is None or event.find("tie[@type='stop']") is not None:
            continue
        midi_key = (1 + int(pitch.findtext("octave"))) * 12
        midi_key += steps[pitch.findtext("step")] + int(pitch.findtext("alter", "0"))
        pitches[midi_key] += 1
        staff_notes[event.findtext("staff", "1")] += 1
    return pitches, {
        "score_notes": pitches.total(),
        "staff_notes": {"upper": staff_notes["1"], "lower": staff_notes["2"]},
        "measures": len(parts[0].findall("measure")),
    }


def _load_model():
    from duet import DuET
    from httpx import TransportError
    from huggingface_hub import hf_hub_download
    from huggingface_hub.errors import (
        HfHubHTTPError,
        LocalEntryNotFoundError,
        OfflineModeIsEnabled,
    )

    kwargs = {"device": "cpu", "revision": MODEL_REVISION}
    try:
        return DuET.from_pretrained(MODEL_ID, local_files_only=True, **kwargs)
    except (FileNotFoundError, LocalEntryNotFoundError):
        # A snapshot directory may already exist with only its config after an
        # interrupted first run. Fetch the two pinned files individually.
        try:
            for filename in ("config.json", "model.safetensors"):
                weight = hf_hub_download(MODEL_ID, filename, revision=MODEL_REVISION)
        except (
            ConnectionError, TimeoutError, TransportError, OfflineModeIsEnabled, LocalEntryNotFoundError
        ) as exc:
            raise ModelDownloadUnavailable from exc
        except HfHubHTTPError as exc:
            status = exc.response.status_code
            if status in {408, 429} or status >= 500:
                raise ModelDownloadUnavailable from exc
            raise
        return DuET.from_pretrained(Path(weight).parent, device="cpu")


class ModelDownloadUnavailable(Exception):
    """The pinned bundle isn't cached and the network couldn't supply it."""


def _review_items(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    items = json.loads(path.read_text(encoding="utf-8"))["items"]
    return [{k: item[k] for k in ("kind", "bars", "priority", "question")} for item in items]


def write_score(
    midi_path: Path, xml_path: Path, *, title: str, bpm: float | None = None, meter: str | None = None,
    beat_scale: float | None = None,
) -> dict:
    """Score a MIDI performance and report what actually made it into the XML.

    A tempo hint means a *fixed quarter-note pulse* measured from the first
    attack. A meter alone re-bars DuET's inferred quarter-note positions.
    A beat scale multiplies the accepted score's positions and tempo together.
    Providing both hints also works offline without the notation checkpoint.
    """
    from duet.midi import read_performance_midi

    validate_hints(bpm, meter, beat_scale)
    scaled = beat_scale not in (None, 1)
    target_meter = meter
    if scaled:
        meter = None  # Rebar the accepted score only after its original pulse is established.
    data = read_performance_midi(midi_path)
    expected = Counter(map(int, data["ref_pitch"]))
    xml_path = Path(xml_path)
    xml_path.parent.mkdir(parents=True, exist_ok=True)
    warnings = []
    report = {}
    with TemporaryDirectory(prefix=".notation-", dir=xml_path.parent) as tmp:
        work = Path(tmp)
        score_dir = work / "duet"
        candidate = score_dir / "score.musicxml"
        if bpm is None or meter is None:
            try:
                model = _load_model()
            except ModelDownloadUnavailable:
                warnings.append(
                    "DuET weights could not be downloaded. Using a rhythm grid for this run. "
                    "Reconnect, then run piano-scribe performance.mid in the result directory."
                )
                model = None
        else:
            model = None
        if model is not None:
            try:
                report = model.transcribe(
                    midi_path, score_dir, title=title,
                    engraving_config={"auto_gliss": False, "min_note_dur": 0.125, "compound_snap": False},
                )
            except (ValueError, ArithmeticError, IndexError, NotImplementedError) as exc:
                # E.g. the model predicted inconsistent bar lengths or a window contains
                # more notes than it supports. The performed notes remain valid inputs.
                warnings.append(f"DuET could not engrave this performance ({exc}).")
            finally:
                del model
        summary = report.get("engraving", {}).get("summary", {})
        warnings.extend(summary.get("warnings", []))
        diagnostics = {
            "input_notes": expected.total(),
            "warnings": warnings,
            "midi_input_cleanup": data["midi_input_cleanup"],
        }
        needs_grid = bpm is not None or meter is not None or not summary
        if not needs_grid:
            observed, details = _audit(candidate)
            if observed == expected:
                diagnostics.update(
                    details, engine="DuET", bpm=summary["tempo"], meter=summary["meter"],
                    meters=summary["meters"], key_signatures=summary["keys"],
                    review=_review_items(score_dir / "review.json"), model_revision=MODEL_REVISION,
                )
            else:
                needs_grid = True
                warnings.append(
                    f"DuET engraving had {(expected - observed).total()} missing and "
                    f"{(observed - expected).total()} extra pitched attacks. Rebuilt from note events."
                )
        if needs_grid:
            from .score_grid import write_grid_score

            raw_path = score_dir / "score.npz"
            prediction = None
            if raw_path.is_file():
                with np.load(raw_path, allow_pickle=False) as saved:
                    fields = ("notes", "meters", "keys", "bar_starts", "bar_lengths")
                    prediction = {key: saved[key] for key in fields}
            candidate = work / "grid.musicxml"
            result = write_grid_score(
                data, prediction, candidate, title=title, bpm=bpm, meter=meter, summary=summary,
                frames_path=score_dir / "frames.csv",
                readable_path=score_dir / "score.musicxml" if summary else None,
                infer_opening=not scaled,
            )
            observed, details = _audit(candidate)
            if observed != expected:
                raise ValueError("MusicXML lost or duplicated pitched attacks during score export.")
            warnings.extend(result.pop("warnings"))
            diagnostics.update(result, **details)
        if scaled:
            from .score_scale import rescale_score

            rewritten = work / "rescaled.musicxml"
            diagnostics = rescale_score(candidate, rewritten, title=title, beat_scale=beat_scale,
                                        target_meter=target_meter, diagnostics=diagnostics)
            candidate = rewritten
        candidate.replace(xml_path)
    return diagnostics
