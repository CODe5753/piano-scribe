# ![Piano Scribe](docs/assets/cover.png)

[![Version 0.5.1](https://img.shields.io/badge/version-0.5.1-326B59)](benchmarks/release-051.md) [![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](.python-version) [![macOS on Apple Silicon](https://img.shields.io/badge/macOS-Apple%20Silicon-24292F?logo=apple&logoColor=white)](pyproject.toml)

Turn a solo piano performance into a two-staff score on your Mac. Paste a YouTube link or open a local recording to get a printable A4 PDF, editable MusicXML and a performance MIDI with key strikes and pedal events.

Bach’s first Goldberg variation, played by Kimiko Ishizaka, produced this three-page score. [View the example PDF](docs/examples/goldberg-variation-1.pdf) · [Recording, edition and credits](docs/examples/README.md) · [한국어 안내](README.ko.md)

## Quick start on macOS

The supported platform is Apple Silicon. The project was tested on an M4 Mac with 16 GB of memory. Install the command-line tools with Homebrew, then run the example from the repository. `uv` manages Python 3.11 and the pinned dependencies.

```sh
brew install uv ffmpeg deno cairo
git clone https://github.com/CODe5753/piano-scribe.git
cd piano-scribe
uv sync --frozen
uv run --frozen piano-scribe 'https://youtu.be/T7J_MHLgRt4' --open
```

The PDF opens when the run finishes. Find the files under `~/Music/Piano Scribe/<title>/`, or choose a parent directory with `-o`. For later runs, you can double-click **Piano Scribe.command** in Finder and paste a link. Audio analysis runs on your Mac. The first run that needs DuET downloads about 428 MB of model weights. YouTube inputs and uncached public editions also require internet access.

## Working with a performance

```sh
# Transcribe 30 seconds of a local recording, starting at 1:20.
uv run --frozen piano-scribe 'recital.m4a' --start 1:20 --duration 30

# Use your own edition to place the played notes on the score.
uv run --frozen piano-scribe 'recital.wav' --reference 'my-edition.musicxml'

# Re-engrave the saved MIDI with a known meter and fixed quarter-note tempo.
uv run --frozen piano-scribe 'performance.mid' --meter 3/4 --bpm 110
```

Piano Scribe checks the detected note sequence against a catalogue of 3,735 editions. A verified match supplies written beats and staff assignments. Extra notes in the performance stay in the score. When a match fails, the program estimates beats, voices and staff assignments from the playing. Use `--no-reference` to transcribe entirely from the performance. [Catalogue sources and terms](licenses/Score-catalogue.md)

| File | What it contains |
| --- | --- |
| `score.pdf` | The full performance engraved on A4 pages, including differences between repeated passages. |
| `score.musicxml` | The editable score for correcting rhythms, voices, hand assignments or bar lines. |
| `performance.mid` | Key strikes, releases, velocities and pedal events. Reuse it to try different notation settings. |
| `report.json` | Input details, the selected edition, transcription method and passages flagged for review. |
| `practice.pdf`, `practice.musicxml` | A shorter score using the first visit to each printed measure, when the matched edition has repeats that the performer varied. |

## Accuracy and limitations

Across **26 works and 28 complete recordings**, version 0.5.1 produced the following scores. Each work counts equally. An estimated note matches the reference edition when its pitch is correct and its start is within 1/16 of a quarter note, after aligning the first sounding note. [Full benchmark and per-work results](benchmarks/release-051.md)

| How the generated score was read | Mean note F1 | Works at or above 99% |
| --- | ---: | ---: |
| Written note positions in MusicXML, read by music21 | 66.41% | 3 of 26 |
| Note positions interpreted by Verovio, the PDF engraver | 43.29% | 2 of 26 |

In 14 recordings with Disklavier sensors, detected key strikes reached **99.01% F1** within 50 ms. Including key releases lowered F1 to **75.69%**. Turning those attacks into written rhythm remains harder. In three recordings of Ravel’s *Ondine*, the MusicXML score reached **34.71–36.43%** against an independently edited score. Differences in the length of a single measure shifted later passages. Played repeats, ornaments and overlapping voices also warrant a close read before printing. [Sensor results](benchmarks/broader_notation.md) · [*Ondine* analysis](benchmarks/ondine-audit-05.md) · [Benchmark protocol](benchmarks/README.md)

## Models and licences

Piano Scribe’s own source code currently has no project-wide licence. The components below have their own terms.

- **Transkun V2** extracts piano notes and pedal events. Its code is MIT-licensed. The 2.0.1 distribution supplies the weights without a separate weight licence. [Transkun notice](licenses/Transkun.txt) · [Upstream package](https://pypi.org/project/transkun/2.0.1/)
- **DuET** infers notation from a performance MIDI. The code uses MIT and the model weights use **CC BY-NC 4.0**. [Code and model terms](https://github.com/wei-zeng98/DuET/tree/ba5a21466fba4c70c60e851cff65ae47c96de963#license)
- **Rubato** provides an optional second score directly from the audio with `--compare-rubato`. The first comparison downloads an additional 816 MB. The authors release the code and checkpoint under AGPL-3.0. [Rubato release and terms](https://github.com/nctamer/rubato-transcription/releases/tag/v1)
- **Score editions and performance annotations** carry their own terms. The ASAP-derived *Ondine* timing data uses CC BY-NC-SA 4.0. The selected edition and its credits are recorded with the output. [Catalogue credits and licences](licenses/Score-catalogue.md)
