import numpy as np

from piano_scribe.reference import Guide, align
from piano_scribe.reference_chords import align_chords
from piano_scribe.score_grid import _Measure


def thinned_chords():
    rng = np.random.default_rng(634)
    pitches, written, performed, seconds = [], [], [], []
    for step in range(160):
        keys = [rng.integers(lo, lo + 10) for lo in (38, 51, 63, 76)]
        for finger, pitch in enumerate(keys):
            pitches.append(pitch)
            written.append(step / 2)
            if step % 3 != 2 and finger == 1:
                continue
            performed.append(pitch)
            seconds.append(step * 0.26 + 0.08 * np.sin(step / 23) + 0.004 * finger)
    beats = np.asarray(written)
    guide = Guide(np.asarray(pitches), beats, beats + 0.5, np.zeros(len(beats)),
                  [_Measure(i * 192, 192, "4/4", 0) for i in range(20)])
    return guide, {"ref_pitch": np.asarray(performed), "ref_onset": np.asarray(seconds)}


def test_omitted_inner_chord_tones_keep_the_clock_and_only_measured_hits():
    guide, data = thinned_chords()
    assert align(data, guide) is None
    aligned, evidence = align_chords(data, guide)
    assert aligned and evidence["accepted"]
    assert len(aligned[0]) == len(data["ref_pitch"])
    assert 0.8 < evidence["printed_coverage"] < 0.9
    assert evidence["performed_coverage"] == 1.0


def test_rejects_a_whole_missing_bar_and_permuted_music_with_the_same_keys():
    guide, data = thinned_chords()
    times = data["ref_onset"]
    keep = (times < 12) | (times > 14)
    omitted = {field: values[keep] for field, values in data.items()}
    assert not align_chords(omitted, guide)[1]["accepted"]
    rearranged = dict(data, ref_pitch=np.roll(data["ref_pitch"], len(times) // 3))
    assert not align_chords(rearranged, guide)[1]["accepted"]
