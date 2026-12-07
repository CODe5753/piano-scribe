# /// script
# requires-python = ">=3.11,<3.12"
# dependencies = ["mido==1.3.3", "mir-eval==0.8.2", "music21==9.9.1", "pikepdf==10.0.2", "pretty-midi==0.2.11.post0", "remotezip==0.12.3", "verovio==6.4.1"]
# ///
"""Audit these solo-piano outputs using nominal MusicXML measure lengths as a sensitivity check."""

import argparse
import json
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

from catalogue_evaluation import gold_events
from smd import metric_counts


def xml_score(path):
    if path.suffix != '.mxl':
        return ElementTree.parse(path).getroot()
    with ZipFile(path) as archive:
        container = ElementTree.fromstring(archive.read('META-INF/container.xml'))
        member = container.find('.//{*}rootfile').get('full-path')
        return ElementTree.fromstring(archive.read(member))


def nominal_attacks(path):
    root = xml_score(path)
    attacks = []
    for part in root.findall('part'):
        start, divisions, meter = Fraction(), 1, Fraction(4)
        for index, measure in enumerate(part.findall('measure')):
            clock = last_onset = furthest = Fraction()
            for item in measure:
                if item.tag == 'attributes':
                    divisions = int(item.findtext('divisions', str(divisions)))
                    if (time := item.find('time')) is not None:
                        beats = sum(map(int, time.findtext('beats').split('+')))
                        meter = Fraction(4 * beats, int(time.findtext('beat-type')))
                elif item.tag in {'forward', 'backup'}:
                    duration = Fraction(int(item.findtext('duration')), divisions)
                    clock += duration if item.tag == 'forward' else -duration
                    furthest = max(furthest, clock)
                elif item.tag == 'note' and item.find('grace') is None:
                    if item.find('chord') is None:
                        last_onset = clock
                        clock += Fraction(int(item.findtext('duration', '0')), divisions)
                        furthest = max(furthest, clock)
                    pitch = item.find('pitch')
                    if pitch is None or any(tie.get('type') == 'stop' for tie in item.findall('tie')):
                        continue
                    steps = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
                    midi = 12 * (int(pitch.findtext('octave')) + 1) + steps[pitch.findtext('step')]
                    attacks.append((start + last_onset, midi + int(pitch.findtext('alter', '0'))))
            pickup = index == 0 and furthest < meter
            start += furthest if pickup or measure.get('implicit') == 'yes' else meter
    first = min(onset for onset, _ in attacks)
    return sorted((onset - first, pitch) for onset, pitch in attacks)


def attacks_by_pitch(events):
    grouped = defaultdict(list)
    for onset, pitch in sorted(events):
        grouped[pitch].append(onset)
    return grouped


def count_matches(reference, prediction):
    tolerance = Fraction(1, 16)
    refs = attacks_by_pitch(reference)
    predictions = attacks_by_pitch(prediction)
    matched = 0
    # With one fixed tolerance, sorted one-dimensional intervals admit earliest-first matching.
    for pitch in refs.keys() & predictions.keys():
        track, output = refs[pitch], predictions[pitch]
        i = j = 0
        while i < len(track) and j < len(output):
            if track[i] + tolerance < output[j]:
                i += 1
            elif output[j] + tolerance < track[i]:
                j += 1
            else:
                matched += 1
                i += 1
                j += 1
    return metric_counts(len(reference), len(prediction), matched)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('gold', type=Path)
    parser.add_argument('output_musicxml', type=Path)
    args = parser.parse_args()
    if args.gold.suffix in {'.mxl', '.xml', '.musicxml'}:
        target = nominal_attacks(args.gold)
    else:
        notes = gold_events(args.gold, native_humdrum=args.gold.suffix == '.krn')
        target = [(Fraction(str(note.onset)), note.pitch) for note in notes]
    print(json.dumps(count_matches(target, nominal_attacks(args.output_musicxml)), indent=2))
