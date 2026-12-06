"""Change the written unit of an already inferred piano score, including its playback tempo."""

from __future__ import annotations

from bisect import bisect_right
from collections import Counter
from fractions import Fraction
from math import lcm
from xml.etree import ElementTree as ET

import numpy as np

from .score_grid import _grand_staff, _Measure
from .score_markings import Markings, copy_directions


def _bar_quarters(signature):
    beats, unit = map(int, signature.split('/'))
    return Fraction(4 * beats, unit)


def _events(source, initial_meter):
    """Read the accepted XML's score clock, independent voices, and ties at exact rational offsets."""
    notes, measures, free_marks, pedal_events = [], [], [], []
    active = {}
    divisions, signature, fifths = 1, initial_meter, 0
    base = Fraction(0)
    steps = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
    for measure in ET.parse(source).findall('part/measure'):
        cursor = extent = last = Fraction(0)
        for el in measure:
            if el.tag == 'attributes':
                divisions = int(el.findtext('divisions', str(divisions)))
                time = el.find('time')
                if time is not None:
                    signature = f"{time.findtext('beats')}/{time.findtext('beat-type')}"
                fifths = int(el.findtext('key/fifths', str(fifths)))
            elif el.tag in ('backup', 'forward'):
                delta = Fraction(int(el.findtext('duration')), divisions)
                cursor += delta if el.tag == 'forward' else -delta
            elif el.tag == 'direction':
                position = base + cursor + Fraction(int(el.findtext('offset', '0')), divisions)
                for ped in el.findall('direction-type/pedal'):
                    pedal_events.append((position, ped.get('type'), ped.get('number', '1')))
                types = [item.tag for item in el.findall('direction-type/*')]
                if types and all(t in {'metronome', 'words', 'dynamics'} for t in types):
                    free_marks.append((position, el))
            elif el.tag == 'note':
                duration = Fraction(int(el.findtext('duration', '0')), divisions)
                chord = el.find('chord') is not None
                onset = last if chord else cursor
                if not chord:
                    last = onset
                pitch = el.find('pitch')
                if pitch is not None:
                    key = 12 * (int(pitch.findtext('octave')) + 1) + steps[pitch.findtext('step')]
                    key += int(pitch.findtext('alter', '0'))
                    staff = int(el.findtext('staff', '1')) - 1
                    voice = (staff, el.findtext('voice', '1'), key)
                    ties = {t.get('type') for t in el.findall('tie')}
                    if 'stop' in ties:
                        previous = active.pop(voice, None)
                        if previous is None:
                            candidates = [v for v, index in active.items() if v[-1] == key
                                          and notes[index][1] == base + onset]
                            if len(candidates) == 1:
                                previous = active.pop(candidates[0])
                        if previous is not None:
                            notes[previous][1] = max(notes[previous][1], base + onset + duration)
                    else:
                        previous = len(notes)
                        notes.append([base + onset, base + onset + duration, key, staff])
                    if previous is not None and 'start' in ties:
                        active[voice] = previous
                if not chord and el.find('grace') is None:
                    cursor += duration
                extent = max(extent, onset + duration)
            extent = max(extent, cursor)
        if extent > 0:
            measures.append((base, extent, signature, fifths))
            base += extent
    if not measures or not notes:
        raise ValueError('No pitched piano measures to rescale.')
    return notes, measures, free_marks, pedal_events


def _scaled_measures(measures, first_attack, last_tick, factor, resolution, target):
    contexts = [(0, target or measures[0][2], measures[0][3])]
    for start, _, signature, fifths in measures[1:]:
        current = (target or signature, fifths)
        if current != contexts[-1][1:]:
            contexts.append((round(start * factor * resolution), *current))
    first_start, first_length, original_meter, _ = measures[0]
    pickup = first_length < _bar_quarters(original_meter) or (first_start < first_attack < first_start + first_length)
    pickup_ticks = round(first_length * factor * resolution) if pickup else 0
    result, position, context = [], 0, 0
    while position < last_tick:
        while context + 1 < len(contexts) and contexts[context + 1][0] <= position:
            context += 1
        _, signature, fifths = contexts[context]
        nominal = int(_bar_quarters(signature) * resolution)
        length = (pickup_ticks % nominal or nominal) if position == 0 else nominal
        if context + 1 < len(contexts):
            length = min(length, contexts[context + 1][0] - position)
        if length <= 0:
            raise ValueError('The scaled meter produced a nonpositive measure.')
        result.append(_Measure(position, length, signature, fifths, resolution))
        position += length
    return result


def _scaled_pedals(events, tick, end):
    spans, active = [], {}
    for position, kind, number in sorted(events, key=lambda x: x[0]):
        point = min(end, max(0, tick(position)))
        if kind in ('stop', 'discontinue', 'change') and number in active:
            start = active.pop(number)
            if point > start:
                spans.append((start, point))
        if kind in ('start', 'resume', 'change'):
            active.setdefault(number, point)
    return sorted(spans + [(start, end) for start in active.values() if start < end])


def rescale_score(source, output, *, title, beat_scale, target_meter, diagnostics):
    from .notation import _audit

    factor = Fraction(beat_scale).limit_denominator(10080)
    if factor <= 0:
        raise ValueError('Beat scale is too small to represent in MusicXML.')
    notes, measures, free_marks, pedal_events = _events(source, diagnostics['meter'])
    # Rational source coordinates prevent a second quantization. Music21's
    # MusicXML writer emits at most 10080 divisions per quarter.
    resolution = 16
    for onset, end, _, _ in notes:
        resolution = lcm(resolution, (onset * factor).denominator, (end * factor).denominator)
    resolution = min(10080, lcm(resolution, 48))

    def tick(position):
        return round(position * factor * resolution)

    starts = np.array([tick(n[0]) for n in notes])
    stops = np.array([start if onset == offset else max(start + 1, tick(offset))
                      for start, (onset, offset, _, _) in zip(starts, notes)])
    pitches = np.array([n[2] for n in notes])
    staves = np.array([n[3] for n in notes])
    end = max(int(stops.max()), int(starts.max()) + 1)
    bars = _scaled_measures(measures, min(n[0] for n in notes), end, factor, resolution, target_meter)
    pedals = _scaled_pedals(pedal_events, tick, end)
    bpm = float(diagnostics['bpm'] * factor)
    _grand_staff(output, title, bpm, bars, starts, stops, pitches, staves, pedals, preserve_rests=True)
    boundaries = [b.start for b in bars]
    markings = [Markings(b.fifths, []) for b in bars]
    opening_tempo = float((diagnostics.get('opening_bpm') or diagnostics['bpm']) * factor)
    for position, direction in free_marks:
        scaled = position * factor
        if scaled < 0 or scaled * resolution > bars[-1].start + bars[-1].length:
            continue
        i = bisect_right(boundaries, scaled * resolution) - 1
        for mark in direction.findall('direction-type/metronome/per-minute'):
            if mark.text:
                try:
                    mark.text = f'{float(mark.text) * float(factor):.8g}'
                except ValueError:
                    pass  # A free-text metronome range remains an editorial marking.
        for sound in direction.findall('sound[@tempo]'):
            sound.set('tempo', f"{float(sound.get('tempo')) * float(factor):.8g}")
            if position == 0:
                opening_tempo = float(sound.get('tempo'))
        markings[i].directions.append((scaled - Fraction(bars[i].start, resolution), direction))
    copy_directions(output, markings)
    expected, _ = _audit(source)
    observed, details = _audit(output)
    if expected != observed:
        raise ValueError('Changing the beat unit lost or duplicated pitched attacks.')
    meters = Counter(b.signature for b in bars)
    result = {
        **diagnostics, **details, 'beat_scale': float(factor), 'bpm': bpm,
        'opening_bpm': opening_tempo, 'beat_scale_source': 'user',
        'meter': meters.most_common(1)[0][0], 'meters': dict(meters),
        'meter_source': 'user' if target_meter else diagnostics.get('meter_source', 'DuET'),
        'key_signatures': dict(Counter(b.fifths for b in bars)), 'sustain_spans': len(pedals),
    }
    if 'review' in result:
        result['review_before_beat_scale'] = result.pop('review')
    return result
