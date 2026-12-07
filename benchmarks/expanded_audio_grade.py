# /// script
# requires-python = ">=3.11,<3.12"
# dependencies = ["mido==1.3.3", "mir-eval==0.8.2", "music21==9.9.1", "pikepdf==10.0.2", "pretty-midi==0.2.11.post0", "remotezip==0.12.3", "verovio==6.4.1"]
# ///
"""Grade a complete generated PDF with sensor MIDI or distinct MusicNet score-aligned labels."""

import argparse
import csv
import json
from fractions import Fraction
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from unittest.mock import patch

import catalogue_evaluation as evaluator
from smd import (
    Event,
    difficulty,
    metric_counts,
    performance_events,
    pitch_ceiling,
    pitchwise_matching,
)

ORIGINAL_READER = evaluator.gold_events


def printed_notes(path, playback=False, native_humdrum=False):
    if path.suffix != '.tsv':
        return ORIGINAL_READER(path, playback, native_humdrum)
    with path.open() as stream:
        reader = csv.DictReader(stream, delimiter='\t')
        fields = reader.fieldnames
        if 'quarterbeats_all_endings' in fields:
            return ORIGINAL_READER(path, playback, native_humdrum)
        notes = list(reader)
    measure_file = path.with_suffix('.measures.tsv')
    starts = {}
    total = Fraction()
    with measure_file.open() as stream:
        for measure in csv.DictReader(stream, delimiter='\t'):
            starts[measure['mc']] = total
            total += 4 * Fraction(measure['act_dur'])
    with TemporaryDirectory() as tmp:
        normalized = Path(tmp) / 'score.tsv'
        copyfile(measure_file, normalized.with_suffix('.measures.tsv'))
        with normalized.open('w') as output:
            writer = csv.DictWriter(output, fieldnames=[*fields, 'quarterbeats_all_endings'], delimiter='\t')
            writer.writeheader()
            for row in notes:
                row['quarterbeats_all_endings'] = str(starts[row['mc']] + 4 * Fraction(row['mc_onset']))
                writer.writerow(row)
        return ORIGINAL_READER(normalized, playback, native_humdrum)


def musicnet_labels(path):
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    if any(row['instrument'] != '1' for row in rows):
        raise ValueError('Expected a solo piano MusicNet label file')
    return sorted(Event(int(row['start_time']) / 44100, int(row['end_time']) / 44100, int(row['note']))
                  for row in rows)


def grade(case_dir, output, log, seconds):
    gold = next(p for p in [case_dir / 'score.krn', case_dir / 'score.tsv', case_dir / 'score.musicxml'] if p.is_file())
    native = gold.suffix == '.krn'
    sensor = case_dir / 'keys.mid'
    csv_labels = case_dir / 'keys.csv'
    keys = sensor if sensor.is_file() else None
    detected = output / 'performance.mid'
    with patch.object(evaluator, 'gold_events', printed_notes):
        complete = all((output / name).is_file() for name in ('report.json', 'score.musicxml', 'performance.mid'))
        if complete:
            result = evaluator.grade(gold, output, keys, native_humdrum=native)
        elif log.is_file() and log.read_text().strip():
            result = evaluator.failed_run(gold, log, keys, detected if detected.is_file() else None, native)
        else:
            reference = printed_notes(gold, native_humdrum=native)
            result = evaluator.failure_metrics(gold, reference, 'Output and nonempty CLI log missing', keys,
                                               detected if detected.is_file() else None)
    if detected.is_file() and 'performance_midi_sha256' not in result:
        result['performance_midi_sha256'] = evaluator.sha256(detected)
    result['source_wav_sha256'] = evaluator.sha256(case_dir / 'input.wav')
    result['source_duration_seconds'] = seconds
    if csv_labels.is_file():
        played = musicnet_labels(csv_labels)
        result['acoustic_reference'] = 'MusicNet DTW score-aligned audio labels; no concert sensor'
        result['acoustic_reference_sha256'] = evaluator.sha256(csv_labels)
        result['label_pitch_ceiling'] = pitch_ceiling(printed_notes(gold, native_humdrum=native), played)
        if (output / 'performance.mid').is_file():
            detected = performance_events(output / 'performance.mid', None)
            result['acoustic'] = metric_counts(len(played), len(detected), len(pitchwise_matching(played, detected, .05)))
    else:
        played = performance_events(sensor, None)
        result['acoustic_reference'] = 'Full human performance MIDI (original MAESTRO sensor or Batik replay commands)'
        result['acoustic_reference_sha256'] = evaluator.sha256(sensor)
    if 'acoustic' not in result:
        result['acoustic'] = metric_counts(len(played), 0, 0)
    result['performance_difficulty'] = difficulty(played, seconds)
    if result['pdf_pages']:
        result['score_pdf_sha256'] = evaluator.sha256(output / 'score.pdf')
        result['score_musicxml_sha256'] = evaluator.sha256(output / 'score.musicxml')
        report = json.loads((output / 'report.json').read_text())
        result['input_timings'] = report['elapsed_seconds']
        result['meters'] = report['notation'].get('meters')
        result['reported_input_quality'] = report.get('input_quality')
        result['shortlist'] = report['notation'].get('catalogue', {}).get('shortlist', [])
        result['versions'] = report['versions']
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case_dir', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('cli_log', type=Path)
    parser.add_argument('seconds', type=float)
    parser.add_argument('--save', type=Path)
    args = parser.parse_args()
    content = json.dumps(grade(args.case_dir, args.output, args.cli_log, args.seconds), indent=2, ensure_ascii=False)
    if args.save:
        args.save.write_text(content + '\n')
    else:
        print(content)
