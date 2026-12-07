import unittest

import numpy as np

from piano_scribe.reference import Guide, align
from piano_scribe.reference_passages import _unwritten_repeat
from piano_scribe.score_grid import _TICKS, _Measure


def performance():
    random = np.random.default_rng(8741)
    starts = np.repeat(np.arange(1024) / 8, 2)
    pitches = np.column_stack((random.integers(38, 58, 1024), random.integers(67, 88, 1024))).ravel()
    staff = np.tile([1, 0], 1024)
    bars = [_Measure(q * _TICKS, 4 * _TICKS, "4/4", 0) for q in range(0, 128, 4)]
    guide = Guide(pitches, starts, starts + 1 / 8, staff, bars)
    seconds = starts * 0.55 + np.tile([0.002, 0.006], 1024)
    return guide, pitches.copy(), seconds


def align_passages(guide, pitches, seconds):
    routes = []
    full = align({"ref_pitch": pitches, "ref_onset": seconds}, guide, partial_routes=routes)
    return bool(full), routes


class TestReferencePassages(unittest.TestCase):
    def test_one_written_phrase_has_two_performed_copies(self):
        guide, pitches, seconds = performance()
        # In a repeated passage a matcher can stretch the written clock to cover
        # both copies. Finger jitter does not change the repeated pitch sequence.
        start, stop = 50, 52
        q = guide.onsets
        order = np.r_[np.flatnonzero(q < stop), np.flatnonzero(q >= start)]
        times = seconds[order].copy()
        offset = np.count_nonzero(q < stop)
        times[offset:] += (stop - start) * 0.55
        times[offset:offset + 32] += np.linspace(0, 0.004, 32)
        anchors = (np.array([0, 50, 54, 130]) * 0.55, np.array([0, 50, 52, 128]))
        self.assertTrue(_unwritten_repeat(guide, pitches[order], times, np.arange(len(order)), anchors, 50, 52))
        self.assertFalse(_unwritten_repeat(guide, pitches, seconds, np.arange(len(pitches)),
                                           (np.array([0, 128]) * 0.55, np.array([0, 128])), 50, 52))

    def test_one_hand_variant_keeps_the_other_hands_clock(self):
        guide, pitches, seconds = performance()
        edited = (guide.onsets >= 49) & (guide.onsets < 54) & (guide.staves == 0)
        pitches[edited] = 91
        strict, routes = align_passages(guide, pitches, seconds)
        self.assertFalse(strict)
        self.assertEqual(len(routes), 1)
        selected, (matched, _, _) = routes[0]
        passage, = selected.local_passages
        self.assertGreater(passage.corroborated, 20)
        self.assertGreater(passage.inferred, 20)
        self.assertTrue(set(np.flatnonzero(edited)).isdisjoint(matched))
        self.assertTrue(all(pitches[p] == guide.pitches[g] for p, g in matched.items()))

    def test_cut_splice_repeat_and_unsupported_endpoints(self):
        guide, pitches, seconds = performance()
        # A two-quarter internal excision can leave >60% of an individual
        # 96-attack window intact. Both flanks still contain the correct piece.
        a, b = 50, 52
        removed = (guide.onsets >= a) & (guide.onsets < b)
        shifted = seconds[~removed] - (guide.onsets[~removed] >= b) * ((b - a) * 0.55)
        spliced = pitches.copy()
        spliced[removed] = np.resize([92, 93, 94, 96], np.count_nonzero(removed))
        twice = np.r_[np.flatnonzero(guide.onsets < b), np.flatnonzero(guide.onsets >= a)]
        repeated = seconds[twice].copy()
        repeated[np.count_nonzero(guide.onsets < b):] += (b - a) * 0.55
        for case, played, timing in (
            ("internal cut", pitches[~removed], shifted),
            ("foreign insert replacing two quarters", spliced, seconds),
            ("unwritten repeated bars", pitches[twice], repeated),
            ("excerpt starts late", pitches[80:], seconds[80:]),
            ("excerpt ends early", pitches[:-80], seconds[:-80]),
            ("different work", 126 - pitches, seconds),
        ):
            with self.subTest(case=case):
                strict, partial = align_passages(guide, played, timing)
                self.assertFalse(strict)
                self.assertFalse(partial)
