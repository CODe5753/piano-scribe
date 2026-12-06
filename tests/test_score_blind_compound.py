import numpy as np

from piano_scribe.score_blind_compound import recover_compound_pulse


def _performance(missing):
    # Two hands in triplets surround a quarter-note bass ostinato. Within
    # that ostinato the model can lose a full bar across eight physical steps.
    outer = np.arange(60) / 3
    beat = np.r_[outer, 20 + np.arange(64), 84 + outer]
    pattern = np.array([0, 5, 2, 7])
    bass = 42 + pattern[np.arange(len(beat)) % 4]
    pitches = np.column_stack([bass, bass + 24]).ravel()
    times = np.repeat(beat * 0.5, 2) + np.tile([0.0, 0.01], len(beat))
    grid = np.arange(0, 164) / 3
    duration = np.full(len(times), 0.5)
    lost = missing * np.clip((beat - 40) / 8, 0, 1)
    original = 1.5 * np.repeat(beat - lost, 2)
    pedaled = np.array([1.0, 2.0, 45.0, 46.0])
    predicted = {
        "notes": np.column_stack([pitches, original, duration, np.tile([1, 0], len(beat))]),
        "meters": np.array(["12/8"] * 27),
        "bar_starts": np.arange(27) * 6,
        "bar_lengths": np.full(27, 6.0),
        "keys": np.array([-2] * 8 + [1] * 19),
    }
    data = {"ref_onset": times, "ref_pitch": pitches, "pedal_time": pedaled}
    return data, predicted, original, original + duration, np.interp(pedaled, times, original), grid


def test_recover_counted_beats_only_when_repeated_bass_agrees():
    args = _performance(missing=4)
    data, prediction, onsets, _, _, _ = args
    repair = recover_compound_pulse(*args)
    assert repair is not None
    assert repair.evidence["recovered_gaps"][0]["quarters_added"] == 4
    np.testing.assert_allclose(repair.onsets[::2], data["ref_onset"][::2] * 2)
    np.testing.assert_allclose(repair.ends - repair.onsets, 1 / 3)
    np.testing.assert_array_equal(repair.prediction["notes"][:, 0], data["ref_pitch"])
    assert len(repair.onsets) == len(onsets)
    assert set(repair.prediction["keys"]) == set(prediction["keys"])
    assert repair.meter == "4/4"
    assert (np.diff(repair.pedal_quarters) > 0).all()


def test_leave_consistent_compound_and_simple_meters_untouched():
    args = _performance(missing=0)
    assert recover_compound_pulse(*args) is None
    with_loss = _performance(missing=4)
    with_loss[1]["meters"][:] = "4/4"
    assert recover_compound_pulse(*with_loss) is None
