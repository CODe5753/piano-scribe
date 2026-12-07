"""Transplant, remove or repeat human-played passages at annotated beat boundaries."""

import argparse
import json
from pathlib import Path

import numpy as np
from duet.midi import read_performance_midi
from local_alignment_cases import read_beats, relaxed_windows, select
from music21 import converter

from piano_scribe.reference_multistaff import multistaff_readings


def edits(piano, foreign, beats):
    p, s = piano["ref_pitch"], piano["ref_onset"]
    fp, fs = foreign["ref_pitch"], foreign["ref_onset"]
    yield "unedited", "matching", p, s
    yield "different composition", "wrong", fp, fs
    yield "starts after eighth beat", "cut", p[s >= beats[8]], s[s >= beats[8]]
    yield "omits final eight beats", "cut", p[s < beats[-9]], s[s < beats[-9]]
    for position in (0.25, 0.5, 0.75):
        i = round(len(beats) * position)
        start, stop = beats[[i, i + 4]]
        length = stop - start
        before, after = s < start, s >= stop
        inside = ~before & ~after
        name = f"{i + 1}–{i + 4}"
        yield f"excise {name}", "cut", p[~inside], s[~inside] - after[~inside] * length
        yield (f"repeat {name}", "repeat", np.r_[p[before | inside], p[inside | after]],
               np.r_[s[before | inside], s[inside | after] + length])
        foreign_start = fs[np.searchsorted(fs, fs[-1] * position)]
        used = (fs >= foreign_start) & (fs < foreign_start + length)
        yield (f"foreign passage {name}", "splice", np.r_[p[before], fp[used], p[after]],
               np.r_[s[before], start + fs[used] - foreign_start, s[after]])
        changed = p.copy()
        upper = inside & (p > np.median(p[inside]))
        changed[upper] += 4
        yield f"upper register variant {name}", "same continuing pulse", changed, s


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asap", type=Path)
    args = parser.parse_args()
    directory = args.asap / "Ravel/Gaspard_de_la_Nuit/1_Ondine"
    reference = converter.parse(str(directory / "xml_score.musicxml"), forceSource=True)
    readings = list(multistaff_readings(reference, certified_solo_piano=True))
    piano = read_performance_midi(directory / "KharselM09.mid")
    foreign = read_performance_midi(args.asap / "Liszt/Hungarian_Rhapsodies/6/Ye04.mid")
    beats, _ = read_beats(directory / "KharselM09_annotations.txt")
    for name, condition, pitches, seconds in edits(piano, foreign, beats):
        data = {"ref_pitch": pitches, "ref_onset": seconds}
        candidate = select(data, readings)
        strict = bool(candidate and candidate[0])
        with relaxed_windows():
            relaxed = select(data, readings) is not None
        print(json.dumps({"edit": name, "condition": condition, "attacks": len(pitches),
                          "strict": strict, "relaxed_60": relaxed, "local": bool(candidate)}), flush=True)


if __name__ == "__main__":
    main()
