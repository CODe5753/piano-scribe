"""Recreate the three recorded WAV tests, same-MIDI controls and optional Rubato comparison."""

import argparse
import json
import os
import subprocess
from pathlib import Path

BENCHMARKS = Path(__file__).resolve().parent
REPOSITORY = BENCHMARKS.parent


def run(*args, env=None, log=None):
    return subprocess.run([str(arg) for arg in args], env=env, stdout=log,
                          stderr=subprocess.STDOUT if log else None, cwd=REPOSITORY,
                          check=log is None)


def grade(case, label, output, data, reports, log, status):
    sensor = data / f"x{case['case']}.mid"
    native = ['--native-humdrum'] if case['native_humdrum'] else []
    gold_files = {'verified': case['verified_gold']}
    if case['registered_gold'] != case['verified_gold']:
        gold_files['as-registered'] = case['registered_gold']
    for pairing, name in gold_files.items():
        saved = reports / f"{label}-{case['case']}-{pairing}.json"
        prefix = ('uv', 'run', BENCHMARKS / 'catalogue_evaluation.py', '--save', saved)
        if status or not (output / 'score.pdf').is_file():
            detected = output / 'performance.mid'
            midi_arg = ['--performance-midi', detected] if detected.is_file() else []
            run(*prefix, 'failed', data / name, log, '--sensor', sensor, *midi_arg, *native)
        elif label == 'rubato':
            run(*prefix, 'rubato', data / name, output, *native)
        else:
            run(*prefix, 'score', data / name, output, '--sensor', sensor, '--playback', *native)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='src directory from a frozen product checkout')
    parser.add_argument('data', type=Path, help='directory for checksummed benchmark assets')
    parser.add_argument('output', type=Path, help='new directory for CLI output, logs and grading JSON')
    parser.add_argument('--rubato', action='store_true', help='also run the optional Rubato model on every WAV')
    args = parser.parse_args()
    data, output, source = (p.resolve() for p in (args.data, args.output, args.source))
    if not (source / 'piano_scribe' / 'cli.py').is_file():
        parser.error(f'Missing piano_scribe CLI in {source}')
    output.mkdir(parents=True, exist_ok=False)
    reports = output / 'reports'
    reports.mkdir()
    manifest = BENCHMARKS / 'methods-cases.json'
    run('uv', 'run', BENCHMARKS / 'catalogue_cases.py', data, '--manifest', manifest)
    env = dict(os.environ, PYTHONPATH=str(source), OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='1',
               MKL_NUM_THREADS='2')
    product = ['uv', 'run', '--frozen', 'python']
    labels = ['default', 'masked', 'blind'] + (['rubato'] if args.rubato else [])
    for case in json.loads(manifest.read_text())['cases']:
        n = case['case']
        title = f'Case {n}'
        wav = data / f'x{n}.wav'
        midi = output / 'default' / title / 'performance.mid'
        for label in labels:
            if label == 'masked':
                command = [BENCHMARKS / 'masked_catalogue.py', data / f'mask-{n}.json', midi]
            elif label == 'blind':
                command = ['-m', 'piano_scribe.cli', midi, '--no-reference']
            else:
                command = ['-m', 'piano_scribe.cli', wav]
                if label == 'rubato':
                    command.append('--compare-rubato')
            log = reports / f'{label}-{n}.log'
            with log.open('w') as stream:
                status = run(*product, *command, '--title', title, '-o', output / label, '--debug',
                             env=env, log=stream).returncode
            grade(case, label, output / label / title, data, reports, log, status)


if __name__ == '__main__':
    main()
