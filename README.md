# ![Piano Scribe](docs/assets/cover.png)

[![0.6.0rc1 release candidate](https://img.shields.io/badge/version-0.6.0rc1-326B59)](pyproject.toml) [![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](.python-version) [![PolyForm Noncommercial 1.0.0](https://img.shields.io/badge/licence-PolyForm%20Noncommercial-326B59)](LICENSE)

**English** · [한국어](README.ko.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

Turn a solo piano performance into a two-staff score. Paste a YouTube link or open a local audio, video or performance MIDI file to get a printable A4 PDF, editable MusicXML and a performance MIDI with key strikes, velocities and pedal events.

Piano Scribe generated this three-page score of Bach’s first Goldberg variation from Kimiko Ishizaka’s 2012 recording using Noctave’s OpenGoldberg-based edition. The example PDF is distributed under CC BY 4.0. [View the example PDF](docs/examples/goldberg-variation-1.pdf) · [Recording, edition and credits](docs/examples/README.md)

## Installation

The CLI runs on Apple Silicon macOS, Linux (x86-64 and ARM64) and Windows x64. The YouTube example below produced a three-page PDF on both macOS and Debian 12 ARM64. The native Ubuntu 24.04 x86-64 and Windows Server 2022 x64 checks exercise local inputs and PDF output. [Platform checks](https://github.com/CODe5753/piano-scribe/actions/workflows/platform-check.yml)

Install the tools for your operating system, then run the shared commands below. Git and uv set up the project and Python 3.11. FFmpeg decodes recordings and Deno runs the JavaScript needed for YouTube downloads.

**macOS · Apple Silicon** — Install the command-line tools and Cairo with Homebrew. [Homebrew](https://brew.sh/)

```sh
brew install git uv ffmpeg deno cairo
```

**Linux · Debian or Ubuntu, x86-64 or ARM64** — Install FFmpeg and fonts for score titles and credits. The commands below also install uv and Deno for your user. [uv installation](https://docs.astral.sh/uv/getting-started/installation/) · [Deno installation](https://docs.deno.com/runtime/getting_started/installation/)

```sh
sudo apt update
sudo apt install git ffmpeg curl unzip build-essential fonts-noto-cjk
curl -LsSf https://astral.sh/uv/install.sh | sh
curl -fsSL https://deno.land/install.sh | sh
export PATH="$HOME/.local/bin:$HOME/.deno/bin:$PATH"
```

**Windows · x64** — Run these commands in PowerShell and reopen the terminal so the tools are on your PATH. For Korean titles, install a Korean system font such as Malgun Gothic.

```powershell
winget install -e --id Git.Git
winget install -e --id astral-sh.uv
winget install -e --id Gyan.FFmpeg
winget install -e --id DenoLand.Deno
```

### Generate your first score

```sh
git clone https://github.com/CODe5753/piano-scribe.git
cd piano-scribe
uv sync --frozen
uv run --frozen piano-scribe 'https://youtu.be/T7J_MHLgRt4'
```

The CLI prints the PDF path. By default, scores are saved under `Piano Scribe/<title>/` in your Music folder. Use `-o` to choose a different parent directory or `--open` to launch your PDF viewer. Another run with the same title gets a numbered folder. On macOS you can also double-click **Piano Scribe.command** in Finder. Audio analysis runs locally. The first run that needs DuET downloads and caches about 428 MB of model weights. YouTube inputs and uncached public editions also require internet access.

To check your installation offline, convert the included four-note MIDI to a one-page PDF. [Four-note installation check](docs/examples/README.md#four-note-installation-check)

## Working with a performance

```sh
# Transcribe 30 seconds of a local recording, starting at 1:20.
uv run --frozen piano-scribe 'recital.m4a' --start 1:20 --duration 30 --title 'Excerpt'

# Use your own edition to place the played notes on the score.
uv run --frozen piano-scribe 'recital.wav' --reference 'my-edition.musicxml'

# Re-engrave the saved MIDI with a known meter and fixed quarter-note tempo.
uv run --frozen piano-scribe 'performance.mid' --meter 3/4 --bpm 110
```

Start with the default settings for a performance with rubato. If the written note values are consistently half or twice the intended length, re-engrave the saved MIDI with `--beat-scale 2` or `--beat-scale 1/2`. For the full list of options, run `uv run --frozen piano-scribe --help`.

## Output files

| File | What it contains |
| --- | --- |
| `score.pdf` | The full performance on A4 pages, with two staves, bars, pedal markings and differences between repeated passages. |
| `score.musicxml` | The editable score for correcting pitches, rhythms, voices, hand assignments or bar lines. |
| `performance.mid` | Key strikes, releases, velocities and pedal events. Reuse it to try different notation settings. |
| `report.json` | The input excerpt, selected edition, transcription method, note counts, time spent at each stage and passages flagged for review. |
| `practice.pdf`, `practice.musicxml` | A shorter score using the first visit to each printed measure, when the matched edition has repeats that the performer varied. |

## Matching editions and recordings

Transkun detects the piano key strikes. Piano Scribe checks their sequence locally against a catalogue of 3,735 editions. A verified match supplies written beats, note values and staff assignments. Extra ornaments and changes on repeats stay in the score. When no edition matches, including for original music and arrangements, DuET estimates beats, voices and staff assignments from the performance. One played key can appear as two noteheads when two voices share it. [Catalogue sources and terms](licenses/Score-catalogue.md) · [How repeats and returns are handled](benchmarks/printed-returns.md)

| To… | Use… |
| --- | --- |
| Work from your own edition | `--reference` accepts a MusicXML, MXL or Humdrum KERN file or a directory. Store editions in `Piano Scribe References/` inside your Music folder for automatic matching. |
| Transcribe entirely from the performance | `--no-reference` disables both the public catalogue and your local reference library. |
| Compare the timing of two releases of the same take | `--timing-reference 'master.flac'` compares waveform excerpts. The report records verified timing differences such as a start delay, drift or a local edit. |
| Get a second interpretation from the audio | `--compare-rubato` writes `rubato.pdf` and `rubato.musicxml`. The first comparison downloads about 816 MB of additional model weights. |

## Accuracy and limitations

Across **26 works and 28 complete recordings**, version 0.5.1 produced 28 main PDFs with 189 verified pages. Each work counts equally. An estimated note matches the independent reference edition when its pitch is correct and its start is within 1/16 of a quarter note, after aligning the first sounding note. The two readers below evaluated the same generated scores. [Full benchmark](benchmarks/release-051.md) · [Per-work counts and file hashes](benchmarks/release-051-results.json)

| How the generated score was read | 0.4.1 mean note F1 | 0.5.1 mean note F1 | Works at or above 99% in 0.5.1 |
| --- | ---: | ---: | ---: |
| Written note positions in MusicXML, read by music21 | 57.97% | 66.41% | 3 of 26 |
| Note positions interpreted by Verovio, the PDF engraver | 36.57% | 43.29% | 2 of 26 |

In 14 recordings with Disklavier sensors, detected key strikes reached **99.01% F1** within 50 ms. Including key releases lowered F1 to **75.69%**. Turning those attacks into written rhythm remains harder. [Sensor results](benchmarks/broader_notation.md) · [Codec, packet loss and stereo tests](benchmarks/input-stress.md)

The recording and the printed edition can differ in repeats, ornaments and phrasing. In a same-take control, Bach’s first Goldberg variation scored 99.91% against the same edition from both the studio FLAC and its YouTube upload. For Joplin’s *Maple Leaf Rag*, the same generated score scored 21.35% against the reference in printed order and 98.91% when its repeats were unfolded into performance order. In Mozart K.265, feeding in the actual sensor MIDI raised agreement with the printed edition from 6.28% to 6.30% for the full performance. Taking only the first visit to each bar yielded 91.02% and 91.20%, respectively. [Paired sensor test](benchmarks/mozart265-sensor-control.json)

The program can also misplace notes within a bar or misread a rhythmic subdivision. Review those passages before using the PDF to learn a piece. [Recording and repeat controls](benchmarks/field-inputs.md) · [Rhythm comparison with the published ICARUS preview](benchmarks/icarus-preview.md)

Each of three recordings of Ravel’s *Ondine* produced 95 bars and 16 pages. Against an independent edition, music21 scores ranged from **34.71% to 36.43%**, averaging **35.71%**. Verovio averaged **43.60%**. The guide and reference editions assigned different lengths to the 28th measure, shifting later passages. In one passage, all 36 notes in the two editions matched after a shift of 0.75 quarter notes. These recordings have no accompanying keyboard-sensor data to verify individual attacks. Check fast inner lines, ornaments, repeats, overlapping voices, rubato and cadenzas against the recording before printing. [*Ondine* analysis](benchmarks/ondine-audit-05.md) · [Benchmark protocol](benchmarks/README.md)

## Licence and components

Piano Scribe’s original code and accompanying documentation are source-available under **PolyForm Noncommercial 1.0.0**. It permits noncommercial use, modification and redistribution under its terms and expressly permits use by the listed institutions regardless of funding. A paid transcription service requires separate permission. Rights in each generated score depend on the music and source edition. [Licence](LICENSE) · [Scope and third-party notices](licenses/Scope.md)

Audio acquisition and decoding use yt-dlp and FFmpeg, key detection uses Transkun, notation uses DuET and music21, and Verovio engraves the score. On macOS, Cairo and Quartz produce the PDF. Linux and Windows use the bundled Typst engine. [yt-dlp](https://github.com/yt-dlp/yt-dlp) · [FFmpeg](https://ffmpeg.org/) · [Transkun](https://github.com/Yujia-Yan/Transkun) · [DuET](https://github.com/wei-zeng98/DuET) · [music21](https://github.com/cuthbertLab/music21) · [Verovio](https://github.com/rism-digital/verovio)

- **Transkun V2** uses the MIT licence for its code. The 2.0.1 distribution includes the weights without a separate weight licence. [MIT notice](licenses/Transkun.txt) · [Upstream package](https://pypi.org/project/transkun/2.0.1/)
- **DuET** code uses MIT. Its model weights use **CC BY-NC 4.0** and require separate permission for commercial use. [Code licence](https://github.com/wei-zeng98/DuET/blob/ba5a21466fba4c70c60e851cff65ae47c96de963/LICENSE) · [Model licence](https://github.com/wei-zeng98/DuET/blob/ba5a21466fba4c70c60e851cff65ae47c96de963/LICENSE-MODEL)
- **Rubato** produces an optional second score from the audio with `--compare-rubato`. On first use, uv prepares the pinned upstream CLI separately and downloads about 816 MB of model weights. Rubato’s code and checkpoint use AGPL-3.0. The default installation excludes Rubato. [Rubato release](https://github.com/nctamer/rubato-transcription/releases/tag/v1) · [Distribution scope](licenses/Scope.md)
- **Editions and annotations** carry their own terms. The ASAP-derived *Ondine* timing data uses CC BY-NC-SA 4.0. The report, MusicXML and PDF metadata record the edition credits. The sample PDF and its cover excerpt use CC BY 4.0. [Catalogue notices](licenses/Score-catalogue.md) · [Example credits](docs/examples/README.md)

Run the regression suite with `uv run --frozen pytest -q`.
