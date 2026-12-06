import numpy as np
import pytest
from music21 import bar, repeat, stream

from piano_scribe.reference import Guide, _match_route
from piano_scribe.reference_return import infer_printed_return
from piano_scribe.score_grid import _Measure


def _piece():
    rng = np.random.default_rng(31)
    n = 9
    part = stream.Part()
    bars = []
    for i in range(n):
        measure = stream.Measure(number=i + 1)
        part.insert(i * 4, measure)
        bars.append(measure)
    onset = np.arange(8 * n) / 2
    guide = Guide(rng.integers(42, 86, len(onset)), onset, onset + 0.5, np.zeros(len(onset), dtype=int),
                  [_Measure(i * 192, 192, "4/4", 0) for i in range(n)])
    return guide, part, bars


def _play(guide, route):
    pitches = np.concatenate([guide.pitches[8 * i:8 * (i + 1)] for i in route])
    return {"ref_pitch": pitches, "ref_onset": np.arange(len(pitches)) * 0.14}


def test_da_capo_al_fine_with_independently_taken_printed_repeat():
    guide, part, measures = _piece()
    measures[1].leftBarline = bar.Repeat(direction="start")
    measures[3].rightBarline = bar.Repeat(direction="end")
    measures[5].insert(4, repeat.Fine())
    measures[-1].insert(4, repeat.DaCapoAlFine())
    first = (0, 1, 2, 3, 1, 2, 3, 4, 5, 6, 7, 8)
    route = first + tuple(range(6))
    assert infer_printed_return(_play(guide, route), guide, part) == route
    assert infer_printed_return(_play(guide, first), guide, part) is None


def test_dal_segno_without_repeat_barlines_through_normal_matcher():
    guide, part, measures = _piece()
    measures[2].insert(0, repeat.Segno())
    measures[6].insert(4, repeat.Fine())
    measures[-1].insert(4, repeat.DalSegnoAlFine())
    route = tuple(range(9)) + tuple(range(2, 7))
    score, matched = _match_route(_play(guide, route), guide, part)
    assert score.measure_map == route
    assert len(matched[0]) == len(route) * 8
    # A complete straight-through performance keeps the original score even
    # when the edition includes a printed instruction to return.
    score, matched = _match_route(_play(guide, range(9)), guide, part)
    assert score is guide and matched is not None


@pytest.mark.parametrize("problem", ["two_fines", "off_beat", "no_segno", "two_segnos", "midbar_segno", "coda"])
def test_ambiguous_and_incomplete_return_instructions_are_declined(problem):
    guide, part, measures = _piece()
    measures[4].insert(1 if problem == "off_beat" else 4, repeat.Fine())
    if problem == "two_fines":
        measures[5].insert(4, repeat.Fine())
    if problem != "no_segno":
        measures[1].insert(1 if problem == "midbar_segno" else 0, repeat.Segno())
    if problem == "two_segnos":
        measures[2].insert(0, repeat.Segno())
    if problem == "coda":
        measures[7].insert(0, repeat.Coda())
    measures[-1].insert(4, repeat.DalSegnoAlFine())
    assert infer_printed_return(_play(guide, (*range(9), *range(1, 5))), guide, part) is None
