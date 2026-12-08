# ![Piano Scribe](docs/assets/cover.png)

[![Version 0.6.0](https://img.shields.io/badge/version-0.6.0-326B59)](pyproject.toml) [![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](.python-version) [![PolyForm Noncommercial 1.0.0](https://img.shields.io/badge/licence-PolyForm%20Noncommercial-326B59)](LICENSE)

**English** · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

Transcribe solo piano from a YouTube link or a local audio, video or MIDI file. Piano Scribe produces a two-staff A4 PDF, an editable MusicXML score and a performance MIDI file with notes, velocities and pedal changes.

![Piano Scribe running on a local computer](docs/assets/gui-preview.png)

[Watch a file become a PDF](docs/assets/gui-demo.gif) · [Download the project ZIP](https://github.com/CODe5753/piano-scribe/archive/refs/heads/main.zip)

## Use Piano Scribe in your browser

Install the tools for your operating system below, extract the ZIP, then open the launcher for your system. The first launch sets up the transcription software and needs an internet connection.

On macOS, double-click `Open Piano Scribe.command`. On Windows, double-click `Open Piano Scribe.cmd`. On Linux, run `sh "Open Piano Scribe.sh"` from the extracted folder.

Paste a YouTube link or choose a recording. Keep the launcher open while Piano Scribe works, then open the PDF or save the editable MusicXML. To try it with a short recording, choose `docs/examples/promises-to-keep.mp3` from the extracted folder.

The three-page example follows Kimiko Ishizaka’s 2012 recording of Variation 1 from Bach’s *Goldberg Variations*. Piano Scribe used Noctave’s edition, based on the OpenGoldberg score. The example PDF is licensed under CC BY 4.0. [View the example PDF](docs/examples/goldberg-variation-1.pdf) · [Recording, edition and credits](docs/examples/README.md)

For a transcription from audio alone, compare the opening 40 seconds of Kevin MacLeod’s *Promises to Keep* with the PDF. Piano Scribe generated it with the score catalogue switched off. [Listen to the excerpt](docs/examples/promises-to-keep.mp3?raw=true) · [Open the unedited score](docs/examples/promises-to-keep.pdf) · [Credits and reproduction steps](docs/examples/README.md#promises-to-keep)

## Installation

The CLI runs on Apple Silicon Macs, Linux (x86-64 and ARM64) and Windows x64. Processing the Bach recording from YouTube produced a three-page PDF on macOS and Debian 12 ARM64. Tests on Ubuntu 24.04 x86-64 and Windows Server 2022 x64 generate PDFs from local files. [Platform checks](https://github.com/CODe5753/piano-scribe/actions/workflows/platform-check.yml)

Install the tools for your system first. Git downloads the project, uv sets up Python 3.11, FFmpeg decodes recordings and Deno runs JavaScript for YouTube downloads.

**macOS · Apple Silicon** — Use Homebrew to install the tools and Cairo for PDF output. [Homebrew](https://brew.sh/)

```sh
brew install git uv ffmpeg deno cairo
```

**Linux · Debian or Ubuntu, x86-64 or ARM64** — Install FFmpeg and Noto fonts for titles and credits. The install scripts add uv and Deno to your account. [uv installation](https://docs.astral.sh/uv/getting-started/installation/) · [Deno installation](https://docs.deno.com/runtime/getting_started/installation/)

```sh
sudo apt update
sudo apt install git ffmpeg curl unzip build-essential fonts-noto-cjk
curl -LsSf https://astral.sh/uv/install.sh | sh
curl -fsSL https://deno.land/install.sh | sh
export PATH="$HOME/.local/bin:$HOME/.deno/bin:$PATH"
```

**Windows · x64** — Run the commands in PowerShell, then open a new terminal to pick up the updated PATH. For Korean titles, install a font such as Malgun Gothic.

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
```

Save the FLAC of Variation 1 in the cloned folder as `goldberg-variation-1.flac`. Kimiko Ishizaka released the recording into the public domain. [Download the FLAC](https://archive.org/download/OpenGoldbergVariations/Kimiko%20Ishizaka%20-%20J.S.%20Bach-%20-Open-%20Goldberg%20Variations%2C%20BWV%20988%20%28Piano%29%20-%2002%20Variatio%201%20a%201%20Clav..flac) · [Listen on YouTube](https://youtu.be/T7J_MHLgRt4) · [Recording project](https://opengoldbergvariations.org/)

```sh
uv run --frozen piano-scribe 'goldberg-variation-1.flac'
```

For a YouTube input, replace `YOUTUBE_URL` with the video link. Check that the download and your use of the music are permitted under the platform’s terms and the rights holder’s terms. [YouTube Terms of Service](https://www.youtube.com/static?template=terms)

```sh
uv run --frozen piano-scribe 'YOUTUBE_URL'
```

The CLI prints the PDF path. It saves each run in your Music folder under `Piano Scribe/<title>/`, numbering folders when titles repeat. Use `-o` for a different parent directory or `--open` to open the PDF. On macOS, you can also double-click **Piano Scribe.command** in Finder.

Audio processing runs on your computer. The first run that uses DuET downloads and caches about 428 MB of model weights. YouTube links and uncached public editions also need an internet connection.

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

For a performance with rubato, try the default settings first. If the note values are consistently half as long as they should be, re-engrave the saved MIDI with `--beat-scale 2`. If they’re twice as long, use `--beat-scale 1/2`. To see all options, run `uv run --frozen piano-scribe --help`.

## Output files

| File | What it contains |
| --- | --- |
| `score.pdf` | The full performance on two staves, with bar lines, pedal markings and variations as played on repeats. The pages are sized for A4 printing. |
| `score.musicxml` | An editable score for correcting pitches, rhythms, voices, hand assignments and bar lines. |
| `performance.mid` | Key strikes and releases, note velocities and pedal changes. Use it to try different notation settings. |
| `report.json` | The excerpt, matched edition, transcription method, note counts, processing times and passages to review. |
| `practice.pdf`, `practice.musicxml` | When the performer varies a repeat in a matched edition, this shorter score keeps the first time through each printed bar. |

## Matching editions and recordings

Transkun detects which keys the pianist played. Piano Scribe compares that sequence locally with a catalogue of 3,735 editions. A matching edition guides beat placement, note values and the choice of staff. Extra ornaments and changes on repeats stay in the score.

If there’s no match, as with many original pieces and arrangements, DuET estimates beats, voices and staff assignments from the performance. A single keystroke can appear as two noteheads when two voices share a note. [Catalogue sources and terms](licenses/Score-catalogue.md) · [How repeats and returns are handled](benchmarks/printed-returns.md)

| To… | Use… |
| --- | --- |
| Work from your own edition | Pass a MusicXML, MXL or Humdrum KERN file or directory to `--reference`. For automatic matching, keep editions in `Piano Scribe References/` inside your Music folder. |
| Transcribe entirely from the performance | `--no-reference` skips the public catalogue and your local reference library. |
| Compare the timing of two releases of the same take | `--timing-reference 'master.flac'` compares excerpts of both waveforms. The report lists timing differences it can verify, such as a delayed start, drift or a local edit. |
| Get a second interpretation from the audio | `--compare-rubato` writes `rubato.pdf` and `rubato.musicxml`. The first comparison downloads about 816 MB of additional model weights. |

## Reviewing your score

The transcription may miss notes in fast passages or place them on the wrong beats in tuplets and passages with rubato. Listen to those bars alongside the PDF and correct pitches, rhythms or bar lines in `score.musicxml`.

A pianist may vary the ornaments or notes on a repeat. The full score follows the performance in order, so its bar numbers can differ from a printed edition. The benchmarks measure keystroke detection and agreement with a reference score separately. [Evaluation methods and results](benchmarks/README.md)

## Licence and components

Piano Scribe’s original code and documentation are source-available under **PolyForm Noncommercial 1.0.0**. You can use, modify and redistribute them for noncommercial purposes. The listed institutions may use them regardless of funding. A paid transcription service requires separate permission. When sharing a score, check the rights in the music and any edition used to prepare it. [Licence](LICENSE) · [Scope and third-party notices](licenses/Scope.md)

yt-dlp downloads recordings and FFmpeg decodes them. Transkun detects notes, DuET and music21 handle notation, and Verovio lays out the pages. Cairo and Quartz render the PDF on macOS. Linux and Windows use the bundled Typst engine. [yt-dlp](https://github.com/yt-dlp/yt-dlp) · [FFmpeg](https://ffmpeg.org/) · [Transkun](https://github.com/Yujia-Yan/Transkun) · [DuET](https://github.com/wei-zeng98/DuET) · [music21](https://github.com/cuthbertLab/music21) · [Verovio](https://github.com/rism-digital/verovio)

- **Transkun V2** has MIT-licensed code. The 2.0.1 package includes the model weights without a separate licence for them. [MIT notice](licenses/Transkun.txt) · [Upstream package](https://pypi.org/project/transkun/2.0.1/)
- **DuET** has MIT-licensed code and **CC BY-NC 4.0** model weights. Commercial use of the weights requires separate permission. [Code licence](https://github.com/wei-zeng98/DuET/blob/ba5a21466fba4c70c60e851cff65ae47c96de963/LICENSE) · [Model licence](https://github.com/wei-zeng98/DuET/blob/ba5a21466fba4c70c60e851cff65ae47c96de963/LICENSE-MODEL)
- **Rubato** is optional. The first time you use `--compare-rubato`, uv sets up the pinned CLI separately and downloads about 816 MB of weights. Rubato generates a second score directly from the audio. Its code and weights are licensed under AGPL-3.0. [Rubato release](https://github.com/nctamer/rubato-transcription/releases/tag/v1) · [Distribution scope](licenses/Scope.md)
- **Editions and annotations** have their own terms. The *Ondine* timing data comes from ASAP and is licensed under CC BY-NC-SA 4.0. Edition credits appear in the report and in the MusicXML and PDF metadata. The Goldberg PDF and its cover excerpt are licensed under CC BY 4.0. [Catalogue notices](licenses/Score-catalogue.md) · [Example credits](docs/examples/README.md)

Run the regression suite with `uv run --frozen pytest -q`.
