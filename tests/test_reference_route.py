from itertools import pairwise, product

import numpy as np
from music21 import bar, spanner, stream
from rapidfuzz.distance import Levenshtein

from piano_scribe.reference import Guide
from piano_scribe.reference_route import _decision_costs, infer_repeat_route
from piano_scribe.score_grid import _Measure


def _score(n, seed=32):
    rng = np.random.default_rng(seed)
    part = stream.Part()
    bars = []
    for i in range(n):
        m = stream.Measure(number=i + 1)
        part.insert(i * 4, m)
        bars.append(m)
    pitches = rng.integers(48, 83, n * 8)
    times = np.arange(len(pitches)) / 2
    lengths = [_Measure(i * 192, 192, "4/4", 0) for i in range(n)]
    return part, bars, Guide(pitches, times, times + 0.5, np.zeros(len(pitches)), lengths)


def _play(guide, route, vary=False):
    pitches = np.concatenate([guide.pitches[index * 8:(index + 1) * 8] for index in route])
    if vary:
        pitches = np.insert(np.delete(pitches, [20, 27]), [35, 42], [61, 72])
    return {"ref_pitch": pitches, "ref_onset": np.arange(len(pitches)) * 0.14}


def test_mixed_adjacent_repeats_and_second_ending_tolerate_performance_edits():
    part, bars, guide = _score(9)
    for first, last in [(0, 1), (2, 4), (6, 7)]:
        bars[first].leftBarline = bar.Repeat(direction="start")
        bars[last].rightBarline = bar.Repeat(direction="end")
    part.insert(0, spanner.RepeatBracket(bars[4], number=1))
    part.insert(0, spanner.RepeatBracket(bars[5], number=2))
    full = (0, 1, 0, 1, 2, 3, 4, 2, 3, 5, 6, 7, 6, 7, 8)
    selected = (0, 1, 0, 1, 2, 3, 5, 6, 7, 8)
    data = _play(guide, selected, vary=True)
    assert infer_repeat_route(data, guide, part, full) == selected
    assert infer_repeat_route(data, guide, part, None) == selected
    assert infer_repeat_route(_play(guide, full), guide, part, full) is None


def test_ambiguous_repeats_unrelated_recordings_and_already_tried_routes_are_declined():
    part, bars, guide = _score(4)
    for first, last in [(0, 1), (2, 3)]:
        bars[first].leftBarline = bar.Repeat(direction="start")
        bars[last].rightBarline = bar.Repeat(direction="end")
    direct = (0, 1, 2, 3)
    full = (0, 1, 0, 1, 2, 3, 2, 3)
    assert infer_repeat_route(_play(guide, direct), guide, part, full) is None
    assert infer_repeat_route(_play(guide, full), guide, part, full) is None
    unrelated = _play(guide, (0, 1, 0, 1, 2, 3))
    unrelated["ref_pitch"][:] = 100
    assert infer_repeat_route(unrelated, guide, part, full) is None
    guide.pitches[16:] = guide.pitches[:16]
    assert infer_repeat_route(_play(guide, (0, 1, 0, 1, 2, 3)), guide, part, full) is None


def test_graph_costs_equal_complete_enumeration_on_small_ambiguous_scores():
    rng = np.random.default_rng(1729)
    choices = [True, False, True, False, True]
    for _ in range(8):
        phrases = [rng.integers(40, 46, 6) for _ in choices]
        played = rng.integers(40, 46, 27)
        costs = _decision_costs(phrases, choices, played)
        expected = {i: [100, 100] for i, optional in enumerate(choices) if optional}
        for taken in product([False, True], repeat=len(expected)):
            walk = dict(zip(expected, taken))
            words = [pitch for i, block in enumerate(phrases) if walk.get(i, True) for pitch in block]
            distance = Levenshtein.distance(words, played)
            for branch, visit in walk.items():
                expected[branch][visit] = min(expected[branch][visit], distance)
        assert costs == {i: tuple(v) for i, v in expected.items()}


def test_score_writer_preserves_two_tied_attacks_of_one_key_in_a_triplet(tmp_path):
    from collections import Counter
    from xml.etree import ElementTree

    from music21.duration import Duration

    from piano_scribe.notation import _audit
    from piano_scribe.reference import _write

    thirds = 1 / 3
    rows = [(q / 2, (q + 1) / 2, 72 + q % 4, 0) for q in range(16)]
    rows.extend([(0, thirds, 55, 1), (thirds, 1, 58, 1), (1, 6, 58, 1)])
    rows.sort()
    starts, ends, keys, staves = np.array(rows).T
    keys, staves = keys.astype(int), staves.astype(int)
    rhythms = {}
    for i in np.flatnonzero(keys == 58):
        breaks = [thirds, 2 * thirds, 1] if starts[i] < 1 else [1, 4 * thirds, 5 * thirds, 2, 4, 6]
        rhythms[i] = [(a, b, Duration(b - a)) for a, b in pairwise(breaks)]
    bars = [_Measure(192 * i, 192, "4/4", 0) for i in range(2)]
    guide = Guide(keys, starts, ends, staves, bars, rhythms=rhythms)
    data = {"ref_onset": starts / 2, "ref_offset": ends / 2, "ref_pitch": keys, "ref_vel": keys,
            "pedal_time": np.array([0.1, 3.0]), "pedal_value": [1, 0], "midi_input_cleanup": {}}
    beats = np.unique(starts)
    alignment = ({i: i for i in range(len(keys))}, (beats / 2, beats), {})
    path = tmp_path / "tied-rearticulation.musicxml"
    _write(data, guide, alignment, path, "Piano")
    observed, metadata = _audit(path)
    assert observed == Counter(keys) and observed[58] == 2
    assert metadata["staff_notes"] == {"upper": 16, "lower": 3}
    score = ElementTree.parse(path)
    assert score.find(".//tie[@type='stop']") is not None
    assert score.find(".//beam") is not None
    assert score.find(".//pedal[@type='start']") is not None
