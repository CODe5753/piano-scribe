from dataclasses import replace

import numpy as np

from piano_scribe.reference import Guide
from piano_scribe.reference_cadenza import (
    _candidate,
    _meter_witness,
    reconcile_cadenzas,
)
from piano_scribe.score_grid import _Measure


def _score(fragmented=False):
    widths = [3] * 4 + ([3] + [0.25] * 8 if fragmented else [3.25]) + [3] * 4
    bars, notes = [], []
    start = 0
    for i, width in enumerate(widths):
        bars.append(_Measure(int(start * 48), int(width * 48), "3/4", 0))
        if i == 4:
            held = 3 if fragmented else 2
            notes.extend([(start, start + held, 48, 1), (start, start + held, 64, 0)])
            if not fragmented:
                notes.extend((start + 2 + j / 8, start + 2 + (j + 1) / 8, 60 + j, 0) for j in range(8))
        elif width < 3:
            notes.append((start, start + width, 60 + i - 5, 0))
        else:
            notes.extend((start + j / 4, start + (j + 1) / 4, 60 + j, 0) for j in range(12))
        start += width
    q, e, p, s = np.array(notes).T
    return Guide(p.astype(int), q, e, s.astype(int), bars)


def test_different_ornament_encodings_converge_on_all_common_barlines():
    a, info = _candidate(_score())
    b, other = _candidate(_score(True))
    assert info == [(4, 0, "overfull", 1)]
    assert other == [(4, 0, "fragmented", 9)]
    assert a.bars == b.bars
    assert len(a.pitches) == len(b.pitches)
    performance = {"ref_pitch": a.pitches, "ref_onset": a.onsets * 0.45}
    from piano_scribe.reference import _rank, align
    choices = []
    for label, source in [("one", _score()), ("two", _score(True))]:
        alignment = align(performance, source)
        choices.append((_rank(performance, source, alignment), None, source, alignment, None, label))
    revised, reports = reconcile_cadenzas(performance, choices)
    assert len(revised) == 1 and len(reports) == 2
    assert revised[0][2].bars == a.bars
    assert reconcile_cadenzas(performance, [choices[0], choices[0]])[1] == []


def test_written_meter_change_and_sounding_overhang_keep_original(tmp_path):
    score = _score(True)
    score.bars[5] = replace(score.bars[5], signature="1/16")
    assert _candidate(score) is None
    overfull = _score()
    file = tmp_path / "audible.musicxml"
    file.write_text('<score-partwise><part>' + '<measure/>' * 4
                    + '<measure><attributes><divisions>4</divisions></attributes>'
                    + '<note><duration>13</duration><staff>2</staff></note></measure></part></score-partwise>')
    assert not _meter_witness(file, overfull, [(4, 0, "overfull", 1)])
