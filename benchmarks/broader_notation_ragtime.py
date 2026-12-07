"""Post-hoc repeat/register experiment. Generate without access to a grading edition."""
import argparse
import json
from collections import Counter
from dataclasses import replace
from hashlib import sha256
from itertools import groupby, product
from pathlib import Path

import numpy as np
from duet.midi import read_performance_midi
from music21 import repeat

from piano_scribe import reference
from piano_scribe.catalogue import (
    DEFAULT_CACHE,
    _cached_score,
    _credit_score,
    catalogue_entries,
    performance_candidates,
)
from piano_scribe.practice import write_first_visits
from piano_scribe.reference_chords import _chord_clock, _chords
from piano_scribe.render import write_generated_pdf


def repeated_bar_ranges(route):
    seen = set()
    revisits = []
    for position, original in enumerate(route):
        if original in seen:
            revisits.append(position)
        seen.add(original)
    for _, group in groupby(enumerate(revisits), key=lambda item: item[1] - item[0]):
        yield [i for _, i in group]


def clocks(pitches, seconds, guide):
    times, written = _chords(guide.pitches % 12, guide.onsets, 0)
    anchors = []
    for span in (0.025, 0.045, 0.065):
        t, played = _chords(pitches % 12, seconds, span)
        alignment = _chord_clock(t, played, times, written)
        if alignment is None:
            raise ValueError('Insufficient shared pitch classes')
        anchors.append(alignment)
    projected = np.stack([reference._warp(seconds, pair) for pair in anchors])
    return anchors[1], np.median(projected, axis=0), np.ptp(projected, axis=0)


def hand_octaves(pitches, played_positions, guide, heads):
    # Test each hand as a unit. Expose the best losing option as well.
    rank = []
    local = replace(guide, onsets=guide.onsets[heads])
    for shifts in product((-24, -12, 0, 12, 24), repeat=2):
        changed = guide.pitches[heads] + np.asarray(shifts)[guide.staves[heads]]
        if np.any((changed < 21) | (changed > 108)):
            continue
        hits = reference._nearby(pitches, played_positions, replace(local, pitches=changed))
        rank.append((len(hits), shifts))
    rank.sort(key=lambda item: (-item[0], sum(map(abs, item[1]))))
    return rank[:2]


def octave_note_values(pitches, estimated, disagreement, guide, exact, accepted_sections):
    """Pair leftover attacks only where a printed register change cannot alter staff or note value."""
    matched = {}
    occupied = set(exact.values())
    for start, stop in accepted_sections:
        begin = guide.bars[start - 1].start / guide.ticks
        last = guide.bars[stop - 1]
        end = (last.start + last.length) / guide.ticks
        heard = np.array([i for i in range(len(pitches)) if i not in exact and begin - .10 <= estimated[i] < end - .10])
        unused = np.array([i for i in range(len(guide.pitches)) if i not in occupied and begin <= guide.onsets[i] < end])
        if not len(heard) or not len(unused):
            continue
        local = replace(guide, pitches=guide.pitches[unused] % 12, onsets=guide.onsets[unused])
        pairs = reference._nearby(pitches[heard] % 12, estimated[heard], local)
        for finger, column in pairs.items():
            i, head = int(heard[finger]), int(unused[column])
            if abs(estimated[i] - guide.onsets[head]) > 1 / 8 or disagreement[i] > 1 / 8:
                continue
            if not 0 < abs(pitches[i] - guide.pitches[head]) <= 24:
                continue
            candidates = unused[(guide.onsets[unused] == guide.onsets[head])
                                & (guide.pitches[unused] % 12 == pitches[i] % 12)]
            if len({(guide.ends[j], guide.staves[j]) for j in candidates}) == 1:
                matched[i] = head
    return matched


def fit_repeated_variants(data, guide, route, *, use_note_values=False):
    pitches, seconds = data['ref_pitch'], data['ref_onset']
    anchors, estimated, disagreement = clocks(pitches, seconds, guide)
    classes = reference._nearby(pitches % 12, estimated, replace(guide, pitches=guide.pitches % 12))
    exact = reference._nearby(pitches, estimated, guide)
    # Only heads with independent onset support can transfer the exact written duration.
    supported = {p: g for p, g in exact.items() if abs(estimated[p] - guide.onsets[g]) <= 1 / 8}
    boundaries = np.array([bar.start / guide.ticks for bar in guide.bars])
    head_bars = np.searchsorted(boundaries, guide.onsets, side='right') - 1
    # Rolled chords may start immediately before the written downbeat.
    played_bars = np.maximum(np.searchsorted(boundaries, estimated + 0.10, side='right') - 1, 0)
    visits = list(repeated_bar_ranges(route))
    entries = []
    changed_bars = set()
    for bars in visits:
        played = np.flatnonzero(np.isin(played_bars, bars))
        heads = np.flatnonzero(np.isin(head_bars, bars))
        if not len(played) or not len(heads):
            entries.append({'played_bars': [bars[0] + 1, bars[-1] + 1],
                            'heard': len(played), 'printed': len(heads), 'repeat_clock_accepted': False})
            continue
        originals = [route.index(route[b]) for b in bars]
        original_hits = np.flatnonzero(np.isin(played_bars, originals))
        first_coverage = sum(int(p) in supported for p in original_hits) / max(1, len(original_hits))
        scale = max(len(heads), len(played), 1)
        direct = len(exact.keys() & set(played))
        pitch_classes = sum(1 for i in played if int(i) in classes
                            and abs(estimated[i] - guide.onsets[classes[i]]) <= 1 / 8)
        delta = Counter(int(pitches[p] - guide.pitches[classes[p]]) for p in played if p in classes)
        registration = hand_octaves(pitches[played], estimated[played], guide, heads)
        best_count, shifts = registration[0]
        local_disagreement = float(np.quantile(disagreement[played], .95))
        changed = (direct / scale < .90 and pitch_classes / scale >= .90 and first_coverage >= .90
                   and local_disagreement <= 1 / 8 and len(played) >= 32)
        if changed:
            changed_bars.update(bars)
        entries.append({
            'played_bars': [bars[0] + 1, bars[-1] + 1],
            'source_bars': [route[bars[0]] + 1, route[bars[-1]] + 1],
            'heard': len(played), 'printed': len(heads), 'exact': direct, 'strong_pitch_class': pitch_classes,
            'first_visit_exact_fraction': first_coverage, 'clock_disagreement_q95': local_disagreement,
            'pitch_differences_semitones': dict(sorted(delta.items())), 'best_hand_octaves': list(shifts),
            'best_hand_hits': best_count, 'single_register_accepted': (best_count / scale >= .90
               and best_count - direct >= max(24, .15 * scale) and local_disagreement <= 1 / 8),
            'repeat_clock_accepted': changed,
        })
    outside = np.flatnonzero(~np.isin(played_bars, list(changed_bars)))
    other_fraction = len(supported.keys() & set(outside)) / max(1, len(outside))
    positive = (bool(changed_bars) and other_fraction >= .94
                and np.quantile(disagreement, .95) <= 1 / 8)
    audit = {
        'input_attacks': len(pitches), 'edition_attacks_in_play_order': len(guide.pitches),
        'observed_guide_exact_matches': len(exact), 'exact_within_eighth_quarter': len(supported),
        'pitch_class_matches': len(classes), 'outside_variant_exact_fraction': other_fraction,
        'clock_disagreement_quarters': {
            str(q): float(np.quantile(disagreement, q)) for q in (.5, .9, .95, .99)
        }, 'repeat_sections': entries, 'accepted': bool(positive),
    }
    if not positive:
        return None, audit
    # Original MIDI keys go to the writer unchanged. Pitch classes only estimate the
    # written clock; unmatched keys are quantized at their measured performance times.
    decorations = reference._decorated_attacks(pitches, seconds, guide, supported, anchors)
    if use_note_values:
        sections = [row['played_bars'] for row in entries if row['repeat_clock_accepted']]
        additions = octave_note_values(pitches, estimated, disagreement, guide, supported, sections)
        audit['variant_attacks_with_unique_written_duration_and_staff'] = len(additions)
        supported.update(additions)
    return (supported, anchors, decorations), audit


def run(midi, output, *, use_note_values=False):
    data = read_performance_midi(midi)
    choices = performance_candidates(data, catalogue_entries())
    fingerprint, entry = choices[0]
    edition = reference.read_edition(_cached_score(entry, DEFAULT_CACHE))
    base = reference.read_guide(edition)
    route = repeat.Expander(edition.parts[0]).measureMap()
    guide = reference._unfold(base, route)
    aligned, audit = fit_repeated_variants(data, guide, route, use_note_values=use_note_values)
    audit.update(midi_sha256=sha256(midi.read_bytes()).hexdigest(), candidate={
        k: entry[k] for k in ('sha256', 'title', 'credit', 'license', 'page')
    }, fingerprint_fraction=fingerprint, edition_written_bars=len(base.bars), performed_bars=len(route))
    output.mkdir(parents=True, exist_ok=True)
    if aligned:
        if use_note_values:
            heard = guide.pitches.copy()
            for i, head in aligned[0].items():
                heard[head] = data['ref_pitch'][i]
            guide = replace(guide, pitches=heard)
        primary = output / 'score.musicxml'
        title = entry['title'] + ' (performed repeats)'
        details = reference._write(data, guide, aligned, primary, title)
        _credit_score(primary, entry)
        audit['primary'] = {'engraving': details, 'pages': write_generated_pdf(primary, output / 'score.pdf', title=title)}
        practice = output / 'practice.musicxml'
        practice_title = entry['title'] + ' (first visits)'
        first_visits = write_first_visits(primary, practice, route, practice_title)
        if first_visits:
            audit['practice'] = dict(first_visits, pages=write_generated_pdf(
                practice, output / 'practice.pdf', title=practice_title))
    (output / 'experiment.json').write_text(json.dumps(audit, indent=2, ensure_ascii=False) + '\n')
    return audit


def controls(midi, wrong_midi, output):
    data = read_performance_midi(midi)
    wrong = read_performance_midi(wrong_midi)
    _, entry = performance_candidates(data, catalogue_entries())[0]
    edition = reference.read_edition(_cached_score(entry, DEFAULT_CACHE))
    route = repeat.Expander(edition.parts[0]).measureMap()
    guide = reference._unfold(reference.read_guide(edition), route)
    n = len(data['ref_pitch'])
    lo, hi = 3 * n // 8, 5 * n // 8
    keep = np.r_[np.arange(lo), np.arange(hi, n)]
    deleted = {name: values[keep] if name in ('ref_pitch', 'ref_onset', 'ref_offset') else values
               for name, values in data.items()}
    reversed_notes = data['ref_pitch'].copy()
    reversed_notes[lo:hi] = reversed_notes[lo:hi][::-1]
    examples = {
        'different_actual_work': wrong,
        'remove_middle_quarter': deleted,
        'reverse_middle_quarter_pitch_order': dict(data, ref_pitch=reversed_notes),
    }
    result = {'source_sha256': entry['sha256'], 'midi_sha256': sha256(midi.read_bytes()).hexdigest(),
              'wrong_midi_sha256': sha256(wrong_midi.read_bytes()).hexdigest(), 'controls': {}}
    for name, example in examples.items():
        candidates = performance_candidates(example, catalogue_entries())
        audit, evidence = fit_repeated_variants(example, guide, route)
        result['controls'][name] = {
            'real_retrieval_top': candidates[0][1]['title'] if candidates else None,
            'accepted_with_original_candidate_fixed': audit is not None, 'details': evidence,
        }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('midi', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--wrong-midi', type=Path,
                        help='Run wrong-work, middle-deletion and pitch-reversal controls; write JSON only')
    parser.add_argument('--repeat-note-values', action='store_true',
                        help='Test unique written note values on verified octave variants')
    args = parser.parse_args()
    if args.wrong_midi:
        controls(args.midi, args.wrong_midi, args.output)
    else:
        print(json.dumps(run(args.midi, args.output, use_note_values=args.repeat_note_values), ensure_ascii=False))
