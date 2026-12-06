import numpy as np

from piano_scribe.score_blind_pulse import detect_opening_pulse


def performance(repeats):
    pitches = [60, 59, 63, 62]
    q = [0, 2, 3, 4]
    rows = [(float(pos), pitch) for pos, pitch in zip(q, pitches)]
    rows += [(float(pos), 42 + pos % 3) for pos in range(5, 66)]
    if repeats:
        for offset, shift in [(12, 5), (28, -5), (44, 3)]:
            rows.extend((float(offset + pos * 2), pitch + shift) for pos, pitch in zip(q, pitches))
    rows.sort()
    positions, keys = np.asarray(rows).T
    seconds = np.minimum(positions, 4) + np.maximum(0, positions - 4) / 2
    lengths = np.ones_like(positions)
    bars = np.r_[0, np.arange(8, 68, 4)]
    prediction = {'notes': np.column_stack((keys, positions, lengths, np.zeros(len(keys)))),
                  'meters': np.array(['4/2'] + ['2/2'] * (len(bars) - 1)), 'bar_starts': bars,
                  'bar_lengths': np.r_[8, np.full(len(bars) - 1, 4)], 'keys': np.full(len(bars), -1)}
    return {'ref_onset': seconds}, prediction


def test_repeated_subject_supports_opening_tempo_correction_and_following_barlines():
    data, pred = performance(True)
    pulse = detect_opening_pulse(data, pred)
    assert pulse is not None and pulse.boundary == 4 and pulse.factor == 2
    np.testing.assert_equal(pulse.quarters([0, 2, 3, 4, 8, 19.5]), [0, 4, 6, 8, 12, 23.5])
    mapped = pulse.bars(pred)
    np.testing.assert_equal(mapped['bar_starts'][:6], np.arange(0, 24, 4))
    assert set(mapped['meters']) == {'2/2'}
    assert len(mapped['bar_starts']) == len(mapped['keys'])


def test_genuine_slow_opening_without_supporting_reprises_is_kept():
    data, pred = performance(False)
    assert detect_opening_pulse(data, pred) is None
