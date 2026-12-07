"""Measure retrieval specificity and leave-one-pianist-out timing for a single ASAP work."""

import argparse
import json
from pathlib import Path

import numpy as np
from duet.midi import read_performance_midi
from local_alignment_cases import read_beats
from local_alignment_controls import edits
from multistaff_corpus import DIRECTORIES
from performance_transfer import prepare, score_beats, transfer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asap", type=Path)
    args = parser.parse_args()
    target_name = "Ravel/Gaspard_de_la_Nuit/1_Ondine"
    directory = args.asap / target_name
    guide, templates = prepare(directory)
    score_q, kinds = score_beats(directory)
    for name in DIRECTORIES:
        for midi in sorted((args.asap / name).glob("*.mid")):
            if midi.name == "midi_score.mid":
                continue
            data = read_performance_midi(midi)
            aligned, result = transfer(data, guide, templates)
            if name == target_name and aligned:
                human, human_kinds = read_beats(midi.with_name(f"{midi.stem}_annotations.txt"))
                if human_kinds == kinds:
                    st, sq = aligned[1]
                    error = abs(np.interp(score_q, sq, st) - human)
                    result.update(annotated_beats=len(error), within_100ms=int(np.sum(error <= 0.1)),
                                  median_abs_seconds=round(float(np.median(error)), 4))
            print(json.dumps(dict(piece=name, source=midi.name, **result)), flush=True)
    piano = read_performance_midi(directory / "KharselM09.mid")
    foreign = read_performance_midi(args.asap / "Liszt/Hungarian_Rhapsodies/6/Ye04.mid")
    beats, _ = read_beats(directory / "KharselM09_annotations.txt")
    leave_out = [t for t in templates if t.name != "KharselM09"]
    for name, kind, pitches, seconds in edits(piano, foreign, beats):
        _, result = transfer({"ref_pitch": pitches, "ref_onset": seconds}, guide, leave_out)
        print(json.dumps(dict(edit=name, condition=kind, **result)), flush=True)


if __name__ == "__main__":
    main()
