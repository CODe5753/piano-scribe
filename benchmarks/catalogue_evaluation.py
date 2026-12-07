# /// script
# requires-python = ">=3.11,<3.12"
# dependencies = ["mido==1.3.3", "mir-eval==0.8.2", "music21==9.9.1", "pikepdf==10.0.2", "pretty-midi==0.2.11.post0", "remotezip==0.12.3", "verovio==6.4.1"]
# ///
"""Independently grade full PDF-producing CLI runs against separately supplied editions."""

import argparse
import csv
import hashlib
import json
from collections import defaultdict, deque
from fractions import Fraction
from pathlib import Path

import pikepdf
from engraved_events import engraved_events
from music21.repeat import ExpanderException
from smd import (
    Event,
    metric_counts,
    performance_events,
    pitch_ceiling,
    pitchwise_matching,
    score_prefix,
    written_events,
)


def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def dcml_playback_offsets(measures_path):
    with measures_path.open() as stream:
        measures = list(csv.DictReader(stream, delimiter='\t'))
    # DCML's ordered successors specify the next bar on each visit. The final
    # successor persists on later visits, including at first/second endings.
    successors = {int(row['mc']): deque(map(int, row['next'].split(','))) for row in measures}
    lengths = {int(row['mc']): 4 * Fraction(row['act_dur']) for row in measures}
    offsets = defaultdict(list)
    bar = int(measures[0]['mc'])
    offset = Fraction()
    visited = set()
    while bar != -1:
        if bar not in successors or bar in visited:
            raise ValueError(f'Invalid or nonterminating DCML repeat traversal at measure {bar}.')
        visited.add(bar)
        offsets[bar].append(offset)
        offset += lengths[bar]
        choices = successors[bar]
        if len(choices) > 1:
            bar = choices.popleft()
            visited.clear()
        else:
            bar = choices[0]
    return offsets


def gold_events(path, playback=False, native_humdrum=False):
    if native_humdrum and path.suffix == '.krn':
        return engraved_events(path, playback)
    if path.suffix == '.tsv':
        starts = dcml_playback_offsets(path.with_suffix('.measures.tsv')) if playback else None
        notes = []
        with path.open() as stream:
            for row in csv.DictReader(stream, delimiter='\t'):
                if row.get('gracenote') or row.get('tied') in {'-1', '0'}:
                    continue
                if starts is None:
                    onsets = [Fraction(row['quarterbeats_all_endings'])]
                else:
                    local = 4 * Fraction(row['mc_onset'])
                    onsets = [start + local for start in starts[int(row['mc'])]]
                for position in onsets:
                    onset = float(position)
                    notes.append(Event(onset, onset + float(row['duration_qb']), int(row['midi']),
                                       int(row['staff']), row['scalar'] == '2/3', row.get('tied') == '1'))
        first = min(note.onset for note in notes)
        return sorted(note._replace(onset=note.onset - first, end=note.end - first) for note in notes)
    try:
        return written_events(path, full_edition=True, playback_order=playback)[0]
    except AttributeError as exc:
        if path.suffix != '.krn' or 'humdrumPosition' not in str(exc):
            raise
    # Splitting spines after dropping markings also drops notated voices in music21.
    # Parse the source in its native Humdrum engraver and retain every written head.
    return engraved_events(path, playback)


def verify_pdf(path):
    with pikepdf.Pdf.open(path) as document:
        for page in document.pages:
            # Resolve cross-references and decompress every page's content stream.
            if not list(pikepdf.parse_content_stream(page)):
                raise ValueError(f'Empty PDF page in {path}')
        if not document.pages:
            raise ValueError(f'No PDF pages in {path}')
        return len(document.pages)


def check_output_pdf(path, expected_pages):
    try:
        pages = verify_pdf(path)
    except (OSError, pikepdf.PdfError, ValueError) as exc:
        return 0, f'Invalid {path.name}: {exc}'
    if pages != expected_pages:
        return 0, f'{path.name} has {pages} pages, CLI reported {expected_pages}.'
    return pages, None


def grade(gold, output, sensor=None, playback=False, native_humdrum=False):
    xml = output / 'score.musicxml'
    midi = output / 'performance.mid'
    pdf = output / 'score.pdf'
    run = json.loads((output / 'report.json').read_text())
    reference = gold_events(gold, native_humdrum=native_humdrum)
    pages, error = check_output_pdf(pdf, run['pdf_pages'])
    if error is not None:
        return failure_metrics(gold, reference, error, sensor, midi if midi.is_file() else None)
    estimate, _ = written_events(xml, full_edition=True)
    notation = run['notation']
    lookup = notation.get('catalogue', {})
    audited = {
        'output': str(output), 'gold_sha256': sha256(gold), 'performance_midi_sha256': sha256(midi),
        'mode': notation['mode'], 'audio_seconds': run.get('audio_seconds'), 'pdf_pages': pages,
        'edition': lookup.get('source'), 'lookup_candidates': lookup.get('candidates'),
        'lookup_error': lookup.get('unavailable'), 'measures': notation.get('measures'),
        'as_written': score_prefix(reference, estimate, None),
    }
    practice = output / 'practice.pdf'
    if practice.is_file():
        audited['practice_pdf_pages'] = verify_pdf(practice)
    if sensor is not None:
        played = performance_events(sensor, None)
        detected = performance_events(midi, None)
        matches = pitchwise_matching(played, detected, 0.050)
        audited['sensor_midi_sha256'] = sha256(sensor)
        audited['acoustic'] = metric_counts(len(played), len(detected), len(matches))
        audited['sensor_pitch_ceiling'] = pitch_ceiling(reference, played)
        audited['detected_pitch_ceiling'] = pitch_ceiling(reference, detected)
        if playback:
            try:
                reference_playback = gold_events(gold, playback=True, native_humdrum=native_humdrum)
                estimate_playback, _ = written_events(xml, full_edition=True, playback_order=True)
            except ExpanderException as exc:
                audited['playback_parser_fallback'] = str(exc)
                reference_playback = engraved_events(gold, playback=True)
                estimate_playback = engraved_events(xml, playback=True)
            audited['playback_order'] = score_prefix(reference_playback, estimate_playback, None)
            audited['playback_sensor_pitch_ceiling'] = pitch_ceiling(reference_playback, played)
    elif playback:
        raise ValueError('The playback diagnostic requires the independent sensor MIDI.')
    return audited


def grade_rubato(gold, output, native_humdrum=False):
    run = json.loads((output / 'report.json').read_text())
    comparison = run['rubato_comparison']
    reference = gold_events(gold, native_humdrum=native_humdrum)
    result = {'output': str(output), 'gold_sha256': sha256(gold), 'engine': 'Rubato',
              'elapsed_seconds': run['elapsed_seconds']['rubato_comparison']}
    pdf, xml = output / 'rubato.pdf', output / 'rubato.musicxml'
    if 'error' in comparison:
        pages, error = 0, comparison['error']
    else:
        pages, error = check_output_pdf(pdf, comparison['pdf_pages'])
    if error is not None:
        result.update(error=error, pdf_pages=0)
        result['as_written'] = {'pitch_and_written_onset': metric_counts(len(reference), 0, 0)}
        return result
    predicted, _ = written_events(xml, full_edition=True)
    result.update(pdf_pages=pages, device=comparison['device'], weights_sha256=comparison['weights_sha256'],
                  score_musicxml_sha256=sha256(xml), score_pdf_sha256=sha256(pdf),
                  as_written=score_prefix(reference, predicted, None))
    return result


def failure_metrics(gold, events, error, sensor, detected):
    result = {'mode': 'failed', 'error': error, 'pdf_pages': 0, 'gold_sha256': sha256(gold),
              'as_written': {'pitch_and_written_onset': metric_counts(len(events), 0, 0)}}
    if sensor is not None and detected is not None:
        reference = performance_events(sensor, None)
        estimate = performance_events(detected, None)
        result['acoustic'] = metric_counts(len(reference), len(estimate),
                                          len(pitchwise_matching(reference, estimate, 0.050)))
        result['sensor_pitch_ceiling'] = pitch_ceiling(events, reference)
        result['detected_pitch_ceiling'] = pitch_ceiling(events, estimate)
        result['performance_midi_sha256'] = sha256(detected)
    return result


def failed_run(gold, log, sensor=None, detected=None, native_humdrum=False):
    events = gold_events(gold, native_humdrum=native_humdrum)
    lines = [line for line in log.read_text().splitlines() if line.strip()]
    if not lines:
        raise ValueError('A failure record requires the actual CLI log.')
    return failure_metrics(gold, events, lines[-1], sensor, detected)


def aggregate(paths, kind):
    rows = [json.loads(path.read_text()) for path in paths]
    if len({row['gold_sha256'] for row in rows}) != len(rows):
        raise ValueError('Provide exactly one run for each independent composition.')
    notes = [row[kind]['pitch_and_written_onset'] for row in rows]
    scores = [2 * item['matched'] / (item['reference'] + item['predicted']) for item in notes]
    pooled = metric_counts(*(sum(item[key] for item in notes) for key in ('reference', 'predicted', 'matched')))
    return {'pieces': len(rows), 'macro_f1': sum(scores) / len(scores), 'micro': pooled,
            'works_at_or_above_99_percent': sum(f1 >= 0.99 for f1 in scores)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest='command')
    single = commands.add_parser('score')
    single.add_argument('gold', type=Path)
    single.add_argument('output', type=Path)
    single.add_argument('--sensor', type=Path)
    single.add_argument('--playback', action='store_true')
    single.add_argument('--native-humdrum', action='store_true',
                        help='read all note spines in Humdrum via Verovio, preserving measured tremolo attacks')
    rubato = commands.add_parser('rubato', help='grade the optional Rubato PDF from a full-audio CLI run')
    rubato.add_argument('gold', type=Path)
    rubato.add_argument('output', type=Path)
    rubato.add_argument('--native-humdrum', action='store_true')
    failed = commands.add_parser('failed', help='assign zero matches to an actual run that produced no PDF')
    failed.add_argument('gold', type=Path)
    failed.add_argument('log', type=Path)
    failed.add_argument('--native-humdrum', action='store_true')
    failed.add_argument('--sensor', type=Path)
    failed.add_argument('--performance-midi', type=Path)
    many = commands.add_parser('aggregate')
    many.add_argument('reports', nargs='+', type=Path)
    many.add_argument('--order', choices=('as_written', 'playback_order'), default='as_written')
    parser.add_argument('--save', type=Path)
    args = parser.parse_args()
    if args.command == 'score':
        result = grade(args.gold, args.output, args.sensor, args.playback, args.native_humdrum)
    elif args.command == 'rubato':
        result = grade_rubato(args.gold, args.output, args.native_humdrum)
    elif args.command == 'failed':
        result = failed_run(args.gold, args.log, args.sensor, args.performance_midi, args.native_humdrum)
    else:
        result = aggregate(args.reports, args.order)
    data = json.dumps(result, ensure_ascii=False, indent=2) + '\n'
    if args.save is not None:
        args.save.write_text(data, encoding='utf-8')
    else:
        print(data, end='')


if __name__ == '__main__':
    main()
