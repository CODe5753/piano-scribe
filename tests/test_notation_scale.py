from collections import Counter
from fractions import Fraction
from xml.etree import ElementTree as ET

import mido
import pytest
from music21 import converter, stream

from piano_scribe import notation


def attack(step, duration, tie=None):
    link = f'<tie type="{tie}"/>' if tie else ''
    return (f'<note><pitch><step>{step}</step><octave>4</octave></pitch><duration>{duration}</duration>'
            f'{link}<voice>1</voice><staff>1</staff></note>')


def tempo(value):
    return (f'<direction><direction-type><metronome><beat-unit>quarter</beat-unit><per-minute>{value}'
            f'</per-minute></metronome></direction-type><sound tempo="{value}"/></direction>')


def pedal(kind, offset):
    return (f'<direction><direction-type><pedal type="{kind}" line="yes"/></direction-type>'
            f'<offset>{offset}</offset><staff>2</staff></direction>')


def pickup_source():
    return f'''<score-partwise version="4.0"><part-list><score-part id="p"><part-name>Piano</part-name>
        </score-part></part-list><part id="p"><measure number="0" implicit="yes"><attributes>
        <divisions>12</divisions><key><fifths>0</fifths></key><time><beats>3</beats><beat-type>4</beat-type>
        </time><staves>2</staves></attributes>{tempo(120)}{pedal('start', 6)}{attack('C', 12)}</measure>
        <measure number="1">{tempo(80)}{attack('D', 18)}{attack('E', 18, 'start')}</measure>
        <measure number="2">{pedal('stop', 3)}{attack('E', 6, 'stop')}<note><rest/><duration>6</duration>
        <voice>1</voice><staff>1</staff></note>{attack('F', 12)}</measure></part></score-partwise>'''


def position_marks(xml):
    root = ET.parse(xml)
    clock, divisions = Fraction(), 1
    pedals, tempi = [], []
    for measure in root.findall('part/measure'):
        divisions = int(measure.findtext('attributes/divisions', str(divisions)))
        cursor = extent = Fraction()
        for el in measure:
            if el.tag == 'direction':
                time = clock + cursor + Fraction(int(el.findtext('offset', '0')), divisions)
                if mark := el.findall('direction-type/pedal'):
                    pedals.append((time, mark[0].get('type')))
                if sound := el.findall('sound[@tempo]'):
                    tempi.append((time, float(sound[0].get('tempo'))))
            elif el.tag == 'backup':
                cursor -= Fraction(int(el.findtext('duration')), divisions)
            elif el.tag == 'forward' or (el.tag == 'note' and el.find('chord') is None):
                cursor += Fraction(int(el.findtext('duration', '0')), divisions)
                extent = max(extent, cursor)
        clock += extent
    return pedals, tempi


@pytest.mark.parametrize('factor', [Fraction(2), Fraction(2, 3), Fraction(3, 2)])
def test_scale_real_midi_entry_retains_variable_tempo_pickup_ties_and_pedal(tmp_path, monkeypatch, factor):
    class Model:
        def transcribe(self, midi, path, **kwargs):
            path.mkdir()
            (path / 'score.musicxml').write_text(pickup_source())
            return {'engraving': {'summary': {'tempo': 100, 'meter': '3/4', 'meters': {'3/4': 3}, 'keys': {0: 3}}}}

    monkeypatch.setattr(notation, '_load_model', Model)
    path = tmp_path / 'input.mid'
    midi = mido.MidiFile(ticks_per_beat=480)
    track = midi.add_track()
    for i, (length, pitch) in enumerate([(480, 60), (720, 62), (960, 64), (480, 65)]):
        if i == 1:
            track.append(mido.MetaMessage('set_tempo', tempo=750_000))
        track.append(mido.Message('note_on', note=pitch, velocity=64, time=240 if i == 3 else 0))
        track.append(mido.Message('note_off', note=pitch, time=length))
    midi.save(path)
    output = tmp_path / 'out.musicxml'
    info = notation.write_score(path, output, title='Variable pulse', meter='4/4', beat_scale=factor)
    assert info['opening_bpm'] == pytest.approx(120 * factor)
    assert info['meter'] == '4/4' and info['score_notes'] == 4
    assert notation._audit(output)[0] == Counter([60, 62, 64, 65])
    part = converter.parse(output).parts[0]
    assert part.getElementsByClass(stream.Measure)[1].offset == factor
    pitched = part.stripTies().flatten().notes
    assert [(n.pitch.midi, n.offset, n.quarterLength) for n in pitched] == [
        (60, 0, factor), (62, factor, Fraction(3, 2) * factor),
        (64, Fraction(5, 2) * factor, 2 * factor), (65, 5 * factor, factor),
    ]
    pedals, tempi = position_marks(output)
    assert pedals == [(factor / 2, 'start'), (Fraction(17, 4) * factor, 'stop')]
    assert [v[0] for v in tempi] == [0, factor]
    assert [v[1] for v in tempi] == pytest.approx([120 * factor, 80 * factor])


@pytest.mark.parametrize('factor', [float('nan'), float('inf'), 0, -1, 1e30, 1e-30])
def test_invalid_scales_are_rejected_before_inference(factor):
    with pytest.raises(ValueError, match='Beat scale'):
        notation.validate_hints(None, '4/4', factor)
    with pytest.raises(ValueError, match='--bpm'):
        notation.validate_hints(120, '4/4', 2)


def test_rescaled_polyphonic_third_quarter_pickup_writes_complete_voices(tmp_path):
    import numpy as np

    from piano_scribe.score_grid import write_grid_score

    pitches = np.array([48, 55, 67, 72, 65])
    onsets = np.array([0, 0, 0, 0, 0.5])
    lengths = np.array([0.5, 0.25, 0.25, 0.5, 1])
    data = {'ref_pitch': pitches, 'ref_onset': onsets, 'ref_offset': onsets + lengths,
            'pedal_time': np.array([]), 'pedal_value': np.array([])}
    prediction = {'notes': np.column_stack([pitches, onsets, lengths, [1, 1, 0, 0, 0]]),
                  'meters': np.array(['12/8', '12/8']), 'keys': np.array([0, 0]),
                  'bar_starts': np.array([0.0, 0.5]), 'bar_lengths': np.array([0.5, 6])}
    output = tmp_path / 'third-quarter-pickup.musicxml'
    info = write_grid_score(data, prediction, output, title='Pickup', bpm=None, meter='4/4',
                            beat_scale=Fraction(2, 3), summary={'tempo': 120, 'opening_bpm': None},
                            frames_path=tmp_path / 'unused')
    assert info['score_notes'] == 5 and info['opening_bpm'] == 80
    assert converter.parse(output).parts[0].getElementsByClass(stream.Measure)[1].offset == Fraction(1, 3)
    assert all(int(r.findtext('duration')) > 0 for r in ET.parse(output).findall('.//note[rest]'))


@pytest.mark.parametrize('optional', [{}, {'opening_bpm': None}])
def test_missing_opening_mark_uses_scaled_summary_tempo(tmp_path, optional):
    from piano_scribe.score_scale import rescale_score

    source = tmp_path / 'source.musicxml'
    source.write_text(pickup_source().replace(tempo(120), '').replace(tempo(80), ''))
    output = tmp_path / 'scaled.musicxml'
    result = rescale_score(source, output, title='Tempo', beat_scale=2, target_meter=None,
                           diagnostics={'bpm': 110, 'meter': '3/4', **optional})
    assert result['opening_bpm'] == 220
    assert position_marks(output)[1] == [(0, 220)]
