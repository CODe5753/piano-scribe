"""Check a score clock against several independently annotated performances of a work."""

from dataclasses import dataclass
from hashlib import sha256
from types import SimpleNamespace

import numpy as np
from rapidfuzz.distance import Levenshtein

from . import reference as ref
from .reference_passages import _unwritten_repeat


@dataclass(frozen=True)
class ClockTemplate:
    """Chord-ordered keys and continuous written quarters for one human performance."""

    name: str
    identity: str
    pitches: np.ndarray
    quarters: np.ndarray


def identity(pitches, seconds):
    """Identify duplicated performances from their actual keys and attack times."""
    keys = np.asarray(pitches, dtype="<i2").tobytes()
    times = np.round(np.asarray(seconds, dtype="<f8"), 5).tobytes()
    return sha256(keys + times).hexdigest()


def _match_performance(template, data, order):
    pitches, seconds = data["ref_pitch"], data["ref_onset"]
    count = max(len(pitches), len(template.pitches))
    if min(len(pitches), len(template.pitches)) < 0.75 * count:
        return None
    source = SimpleNamespace(pitches=template.pitches, onsets=np.round(template.quarters * 48) / 48)
    blocks = Levenshtein.opcodes(source.pitches.tolist(), pitches[order].tolist()).as_matching_blocks()
    seeds = [(order[b.b + i], b.a + i) for b in blocks if b.size >= 2 for i in range(b.size)]
    if len(seeds) < 0.50 * count:
        return None
    anchors = ref._anchors(seeds, seconds, source.onsets)
    for _ in range(2):
        if len(anchors[0]) < 4:
            return None
        matched = ref._nearby(pitches, ref._warp(seconds, anchors), source)
        if len(matched) < 0.75 * count:
            return None
        anchors = ref._anchors(matched.items(), seconds, source.onsets)
    observed = np.zeros(len(pitches), dtype=bool)
    observed[list(matched)] = True
    expected = np.zeros(len(source.pitches), dtype=bool)
    expected[list(matched.values())] = True
    return {"anchors": anchors, "position": ref._warp(seconds, anchors), "observed": observed,
            "source_q": source.onsets, "expected": expected, "name": template.name}


def _local_coverage(positions, mask, starts, widths=2):
    order = np.argsort(positions, kind="stable")
    positions, mask = positions[order], mask[order]
    i, j = np.searchsorted(positions, [starts, starts + widths])
    n = j - i
    covered = np.r_[0, np.cumsum(mask)]
    return np.divide(covered[j] - covered[i], n, out=np.ones(len(n)), where=n >= 8)


def _combine_clocks(data, guide, bridges, order, info):
    pitches, seconds = data["ref_pitch"], data["ref_onset"]
    qs = np.array([b["position"] for b in bridges])
    position = np.median(qs, axis=0)
    disagreement = np.quantile(np.median(abs(qs - position), axis=0), 0.95)
    support = np.mean([b["observed"] for b in bridges], axis=0)
    expected_q = np.array([min(guide.onsets), max(guide.onsets)])
    starts = np.arange(np.floor(expected_q[0]), np.ceil(expected_q[-1]) - 1, 0.5)
    if not len(starts):
        return None, dict(info, accepted=False, reason="insufficient duration")
    heard = _local_coverage(position, support >= 0.5, starts)
    written = np.median([_local_coverage(b["source_q"], b["expected"], starts) for b in bridges], axis=0)
    global_coverage = np.mean(support >= 0.5)
    edge = max(abs(min(position) - expected_q[0]), abs(max(position) - expected_q[1]))
    edge_support = min(np.mean(support[:24]), np.mean(support[-24:]),
                       np.median([np.mean(b["expected"][:24]) for b in bridges]),
                       np.median([np.mean(b["expected"][-24:]) for b in bridges]))
    info.update(disagreement_q95=round(float(disagreement), 4), performance_coverage=round(float(global_coverage), 4),
                minimum_target_window=round(float(min(heard)), 4), minimum_template_window=round(float(min(written)), 4),
                end_error_quarters=round(float(edge), 4), endpoint_support=round(float(edge_support), 4))
    if (disagreement > 0.22 or global_coverage < 0.85 or edge > 1
            or edge_support < 0.5 or min(heard) < 0.5 or min(written) < 0.4):
        return None, dict(info, accepted=False, reason="beat or note support")
    # Project the other pianists' clocks to the target; do not fit a second clock
    # against the written edition. Candidate pitches still need evidence in the target.
    matched = ref._nearby(pitches, position, guide)
    written_keys = len(set(zip(guide.onsets, guide.pitches)))
    if len(matched) < 0.75 * max(len(pitches), written_keys):
        return None, dict(info, accepted=False, reason="written pitches unsupported by the target")
    q = np.arange(min(expected_q), max(expected_q) + 1 / 16, 1 / 16)
    times = np.median([np.interp(q, b["anchors"][1], b["anchors"][0]) for b in bridges], axis=0)
    unique = np.r_[True, np.diff(times) > 1e-7]
    anchors = times[unique], q[unique]
    # A duplicate may squeeze two performed copies into the space of one printed
    # phrase. It can look consistent across templates when all share the same repeat.
    weak_starts = starts[(heard < 2 / 3) | (written < 0.6)]
    groups = np.split(weak_starts, np.flatnonzero(np.diff(weak_starts) > 2) + 1)
    for group in groups:
        if len(group) and _unwritten_repeat(guide, pitches, seconds, order, anchors, group[0], group[-1] + 2):
            return None, dict(info, accepted=False, reason="repeated phrase unsupported by the edition")
    decorated = ref._decorated_attacks(pitches, seconds, guide, matched, anchors)
    info.update(accepted=True, matched=len(matched), ornaments=len(decorated))
    return (matched, anchors, decorated), info


def align_via_performances(data, guide, templates):
    """Return an engraving alignment only when at least three other performances support it."""
    pitches, seconds = data["ref_pitch"], data["ref_onset"]
    seen = {identity(pitches, seconds)}
    usable = []
    for template in templates:
        if template.identity not in seen:
            usable.append(template)
            seen.add(template.identity)
    info = {"mode": "consensus", "attacks": len(pitches), "eligible": len(usable), "bridges": []}
    if len(usable) < 3 or len(pitches) < 12 or len(guide.onsets) < 12:
        return None, dict(info, accepted=False, reason="insufficient independent performances")
    order = ref._chord_order(seconds, pitches)
    bridges = [result for t in usable if (result := _match_performance(t, data, order)) is not None]
    info["bridges"] = [b["name"] for b in bridges]
    if len(bridges) < 3:
        return None, dict(info, accepted=False, reason="insufficient independent performances")
    return _combine_clocks(data, guide, bridges, order, info)
