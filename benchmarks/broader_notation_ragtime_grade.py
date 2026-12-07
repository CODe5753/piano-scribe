"""Grade frozen candidate and baseline files against a withheld Humdrum engraving."""

import argparse
import json
from hashlib import file_digest
from pathlib import Path

from catalogue_evaluation import verify_pdf
from engraved_events import engraved_events
from smd import pitchwise_matching, written_events


def sha(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def measure(reference, prediction):
    paired = len(pitchwise_matching(reference, prediction, 1 / 16))
    return {'reference': len(reference), 'predicted': len(prediction), 'matched': paired,
            'f1': 2 * paired / (len(reference) + len(prediction))}


def grade(gold, paths):
    references = {label: engraved_events(gold, playback)
                  for label, playback in [('written_order', False), ('performed_order', True)]}
    printings = {}
    for label, xml in paths:
        pdf = xml.with_suffix('.pdf')
        printed = written_events(xml, full_edition=True)[0]
        native = engraved_events(xml, False)
        printings[label] = {
            'xml_sha256': sha(xml), 'pdf_sha256': sha(pdf), 'pages': verify_pdf(pdf),
            'reader_agreement': measure(printed, native),
            'music21': {order: measure(r, printed) for order, r in references.items()},
            'verovio': {order: measure(r, native) for order, r in references.items()},
        }
    return {'gold_sha256': sha(gold), 'printings': printings}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('gold', type=Path)
    parser.add_argument('baseline', type=Path, help='Original release score.musicxml')
    parser.add_argument('experiment', type=Path, help='Completed independent generation directory')
    parser.add_argument('save', type=Path)
    args = parser.parse_args()
    generated = json.loads((args.experiment / 'experiment.json').read_text())
    grading = grade(args.gold, [('baseline', args.baseline), ('performed', args.experiment / 'score.musicxml'),
                                ('first_visits', args.experiment / 'practice.musicxml')])
    args.save.write_text(json.dumps({'generation': generated, 'grading': grading}, ensure_ascii=False, indent=2) + '\n')
