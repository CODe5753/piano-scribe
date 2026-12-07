from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree

import numpy as np
from test_reference import make_piece

from piano_scribe import performance_clock, reference
from piano_scribe.performance_clock import (
    ClockTemplate,
    align_via_performances,
    identity,
)

ONDINE_EDITION = "b5d4c208aa1824dceeea9e223d36a27a7dac347c1eeef338d31c9fe13b3fe143"


def test_an_input_and_duplicate_templates_do_not_supply_extra_votes():
    pitches = np.arange(48, 80)
    times = np.arange(len(pitches)) / 4
    data = {"ref_pitch": pitches, "ref_onset": times}
    source = SimpleNamespace(onsets=times)
    same = ClockTemplate("file A", identity(pitches, times), pitches, times)
    other = ClockTemplate("file B", identity(pitches, times * 2), pitches, times)
    duplicate = ClockTemplate("renamed file B", other.identity, pitches, times)
    alignment, audit = align_via_performances(data, source, [same, other, duplicate])
    assert alignment is None and audit["eligible"] == 1


def test_deferred_consensus_has_source_credit_and_keeps_independent_played_notes(tmp_path, monkeypatch):
    from piano_scribe import performance_templates

    midi, score, _, _ = make_piece(tmp_path)
    monkeypatch.setattr(reference, "_match_route", lambda data, original, part: (original, None))
    monkeypatch.setattr(performance_templates, "load_performance_templates", lambda digest: ["A", "B", "C"])

    def supported(data, guide, templates):
        return reference.align(data, guide), {"accepted": True, "bridges": templates}

    monkeypatch.setattr(performance_clock, "align_via_performances", supported)
    target = tmp_path / "guided.musicxml"
    details, audit = reference.reference_score(midi, score, target, "Example")
    assert audit["performance_clock"]["bridges"] == ["A", "B", "C"]
    assert audit["performance_only"] == 1 and details["shared_key_heads"] == 1
    rights = [e.text for e in ElementTree.parse(target).findall("identification/rights")]
    assert "Test edition" in rights
    assert any("ASAP" in s and "A, B, C" in s for s in rights)


def test_any_direct_edition_takes_precedence_over_a_deferred_performance_clock(tmp_path, monkeypatch):
    from piano_scribe import performance_templates

    midi, score, _, _ = make_piece(tmp_path)
    score.with_name("000.musicxml").write_bytes(score.read_bytes())
    tried = []
    normal_route = reference._match_route

    def route(data, guide, part):
        tried.append(guide)
        return (guide, None) if len(tried) == 1 else normal_route(data, guide, part)

    monkeypatch.setattr(reference, "_match_route", route)
    monkeypatch.setattr(performance_templates, "load_performance_templates", lambda digest: ["A", "B", "C"])

    def unexpected(*args):
        raise AssertionError("A verified edition is already available.")

    monkeypatch.setattr(performance_clock, "align_via_performances", unexpected)
    _, audit = reference.reference_score(midi, score.parent, tmp_path / "out.musicxml", "Example")
    assert audit["accepted"] and Path(audit["file"]) == score
    assert "performance_clock_attempts" not in audit


def test_packaged_clocks_are_scoped_to_the_supported_edition():
    from piano_scribe.performance_templates import load_performance_templates

    assert not load_performance_templates("0" * 64)
    templates = load_performance_templates(ONDINE_EDITION)
    assert len({t.identity for t in templates}) == 7
    assert all(len(t.pitches) == len(t.quarters) > 4_000 for t in templates)
