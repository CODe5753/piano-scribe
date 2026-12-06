"""Check the seven three/four-staff ASAP scores against their recorded performances."""

import argparse
import json
from pathlib import Path

from duet.midi import read_performance_midi
from music21 import converter

from piano_scribe.reference import _match_route, _rank
from piano_scribe.reference_multistaff import multistaff_readings

DIRECTORIES = (
    "Liszt/Annees_de_pelerinage_2/1_Gondoliera",
    "Liszt/Hungarian_Rhapsodies/6",
    "Liszt/Transcendental_Etudes/4",
    "Ravel/Gaspard_de_la_Nuit/1_Ondine",
    "Ravel/Miroirs/3_Une_Barque",
    "Ravel/Miroirs/4_Alborada_del_gracioso",
    "Scriabin/Sonatas/5",
)


def inspect(directory):
    score = converter.parse(str(directory / "xml_score.musicxml"), forceSource=True)
    # The pinned ASAP collection contains solo-piano scores paired with piano performances.
    readings = list(multistaff_readings(score, certified_solo_piano=True))
    for midi in sorted(directory.glob("*.mid")):
        if midi.name == "midi_score.mid":
            continue
        data = read_performance_midi(midi)
        best = None
        for reading in readings:
            guide, aligned = _match_route(data, reading.guide, reading.repeat_part)
            if not aligned or not reading.auxiliary_supported(aligned[0], guide.measure_map or None):
                continue
            rank = _rank(data, guide, aligned)
            if best is None or rank > best[0]:
                best = rank, {
                    "matched_attacks": len(aligned[0]), "ornament_attacks": len(aligned[2]),
                    "measures": len(guide.bars), "ossia_measure_ranges": [(a + 1, b + 1) for a, b in reading.ossia_bars],
                }
        yield {"midi": midi.name, "attacks": len(data["ref_pitch"]), "accepted": best is not None,
               **(best[1] if best else {})}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asap", type=Path, help="Root of a local ASAP dataset checkout")
    parser.add_argument("--piece", choices=DIRECTORIES, help="Process a single directory")
    args = parser.parse_args()
    for name in (args.piece,) if args.piece else DIRECTORIES:
        for result in inspect(args.asap / name):
            print(json.dumps({"piece": name, **result}), flush=True)
