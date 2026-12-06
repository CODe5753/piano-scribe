import numpy as np

from piano_scribe.score_patterns import align_repeated_figures


def repeated_piano_figure(*, bass_division=3, ambiguous_chord=False):
    contour = [70, 72, 77, 73, 80, 79, 82, 76, 81, 78, 74, 75]
    rows = []
    for bar in range(3):
        for j, pitch in enumerate(contour):
            position = 4 * bar + j / 4
            # The pianist delays a repetition with the upper hand. The first
            # notation pass quantizes this displacement as a sixteenth rest.
            late = bar == 1
            rows.append((position + 0.19 * late, position + 0.25 * late, position, pitch + bar, 0, 0.25))
    for i in range(12 * bass_division):
        quarter = i / bass_division
        rows.append((quarter, quarter, quarter, 44 + i % 3, 1, 1 / bass_division))
    if ambiguous_chord:
        # Two very close attacks with distinct written positions may belong to
        # different voices. Their physical proximity must not make them a chord.
        rows.extend([(13, 13, 13, 74, 0, 0.5), (13.02, 13.25, 13.25, 80, 0, 0.25)])
    time, written, correct, pitch, staff, duration = np.asarray(sorted(rows)).T
    return time, written, correct, pitch.astype(int), staff.astype(int), duration


def test_repeated_transposed_figures_recover_one_staff_under_polyrhythm():
    time, written, correct, pitch, staff, duration = repeated_piano_figure(ambiguous_chord=True)
    ends = written + duration
    moved = align_repeated_figures(written, ends, time, pitch, staff, 4)
    assert moved == 12
    np.testing.assert_allclose(written, correct)
    np.testing.assert_allclose(ends - written, duration)


def test_same_subdivision_and_missing_second_staff_keep_original_positions():
    time, written, _, pitch, staff, duration = repeated_piano_figure(bass_division=4)
    for selection in (np.ones(len(staff), dtype=bool), staff == 0):
        original = written[selection]
        candidate = original.copy()
        assert align_repeated_figures(candidate, original + duration[selection], time[selection],
                                      pitch[selection], staff[selection], 4) == 0
        np.testing.assert_array_equal(candidate, original)


def test_distant_delayed_reprises_cannot_overrule_a_locally_supported_phrase():
    time, written, correct, pitch, staff, duration = repeated_piano_figure()
    opening = np.column_stack((time, written, correct, pitch, staff, duration))
    first_phrase = opening[time < 3]
    upper = first_phrase[:, 4] == 0
    excerpts = [opening]
    for repeat in range(4):
        distant = first_phrase.copy()
        distant[:, :3] += 64 + 4 * repeat
        distant[upper, 0] += 0.19
        distant[upper, 1] += 0.25
        distant[upper, 3] += repeat
        excerpts.append(distant)
    notes = np.vstack(excerpts)
    time, written, correct, pitch, staff, duration = notes[np.argsort(notes[:, 0], kind="stable")].T
    align_repeated_figures(written, written + duration, time, pitch.astype(int), staff.astype(int), 4)
    np.testing.assert_allclose(written[time < 12], correct[time < 12])
