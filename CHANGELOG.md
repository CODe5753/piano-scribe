# Changelog

This history follows the Python package versions. Versions 0.1.0 through 0.5.2 were developed in the private repository.

## Unreleased

Added a local browser interface for YouTube links and file uploads, with progress and links to the generated score. macOS, Windows and Linux launchers are included in the source checkout.

Added a [Simplified Chinese README](README.zh-CN.md) with installation instructions and examples for local recordings and YouTube inputs.

## 0.6.0 · 2026-12-07

First stable GitHub release in the private repository. This release packages the cross-platform transcription, PDF rendering and contributor changes listed under 0.6.0rc1. The release assets include the wheel, source distribution, a four-note MIDI input, its expected PDF and SHA-256 checksums. [Release and installation](https://github.com/CODe5753/piano-scribe/releases/tag/v0.6.0) · [Tested candidate](https://github.com/CODe5753/piano-scribe/releases/tag/v0.6.0-rc.1)

## 0.6.0rc1 · Release candidate · 2026-12-07

- Added Linux x86-64, Linux ARM64 and Windows x64 support. Verovio engraves the music on all platforms. Linux and Windows assemble the A4 PDF with Typst, and macOS uses Cairo and Quartz. The CLI finds the system Music and cache folders, accepts Windows-safe output names and opens the score with the system PDF viewer. [Installation and system requirements](README.md#installation)
- Checked the full YouTube example on Apple Silicon macOS and Debian 12 ARM64, where it produced three pages on each system. Native Ubuntu 24.04 x86-64 and Windows Server 2022 x64 checks exercised local input through PDF generation. [Platform test run](https://github.com/CODe5753/piano-scribe/actions/runs/47770367535)
- Added an original four-note MIDI with a one-page expected output for checking an installation offline. Every pull request also exercises audio decoding, key detection and PDF generation with a local waveform. [Four-note installation check](docs/examples/README.md#four-note-installation-check) · [Waveform regression](.github/workflows/pull-request.yml)

## 0.5.2 · 2026-12-07

- Moved the optional Rubato comparison into a separate environment. `--compare-rubato` passes the recording to a pinned upstream CLI and writes a second MusicXML and PDF. The first comparison downloads about 816 MB of model weights. [Comparison options](README.md#matching-editions-and-recordings)
- Adopted PolyForm Noncommercial 1.0.0 for the project's original code and documentation. Published English and Korean instructions with a three-page Goldberg Variations sample and its recording and edition credits. [Licence scope](licenses/Scope.md) · [Sample and credits](docs/examples/README.md)

## 0.5.1 · 2026-12-07

- Restored missing tuplet boundaries where the MusicXML makes the grouping unambiguous. In *Maple Leaf Rag*, music21 and Verovio then agreed on the written starts of all 2,576 notes in the generated score. [Engraving and timing results](benchmarks/release-051.md)
- Measured 26 works across 28 complete recordings and opened all 189 pages of the main PDFs. With each work weighted equally, pitch and written-onset F1 went from 57.97% in 0.4.1 to 66.41% in 0.5.1 using music21, and from 36.57% to 43.29% using Verovio’s PDF-engraving time map. Both readers used the same editions and a tolerance of 1/16 of a quarter note. At least 99% was reached on three works with music21 and two with Verovio. [Protocol and results](benchmarks/release-051.md) · [Per-recording counts](benchmarks/release-051-results.json)

## 0.5.0 · 2026-12-07

- Expanded the edition catalogue to 3,735 entries and added alignment using groups of notes played together. Added `--timing-reference` to measure the start offset, drift and local edits between two releases of the same performance. [Catalogue sources](licenses/Score-catalogue.md) · [Independent recordings](benchmarks/expanded-audio.md) · [Timing comparisons](benchmarks/field-inputs.md)
- Preserved the recording clock through decoding, recovered piano audio where opposite stereo polarities cancelled in a mono mix, and retried failed YouTube fragment downloads using an alternate complete audio file. [Input stress tests](benchmarks/input-stress.md)

## 0.4.0–0.4.1 · 2026-12-07

- Recovered isolated passages where the detected performance temporarily lost its place in a matched edition. Added `--compare-rubato` for a second score inferred directly from the recording. [Method comparison on complete performances](benchmarks/methods-validation.md)
- In 0.4.1, independent annotated performances helped place uncertain notes in the supported ASAP edition of Ravel’s *Ondine*. On a held-out recording by Martha Argerich, written pitch-and-onset F1 rose from 3.69% to 34.71% against a separate edition. [Performer and edition controls](benchmarks/transfer-validation.md)

## 0.3.0–0.3.3 · 2026-12-07

- Introduced local identification of published editions, retained performed ornaments and repeats, and added a practice score containing the first visit to each printed bar. Improved cadenza bar lines and engraving for pieces using more than two staves. [Full-recording experiments](benchmarks/accuracy-upgrade.md)
- Added support for a single printed *Da Capo* or *Dal Segno* return ending at *Fine* when the complete performance supports that reading. [Navigation examples](benchmarks/printed-returns.md)

## 0.2.0 · 2026-12-07

Improved rhythm inference from the performance and added engraving against a user-supplied score. [Recording experiments](benchmarks/recording-experiments.md)

## 0.1.0 · 2026-12-06

Introduced the macOS CLI to transcribe a YouTube link or local recording and re-engrave performance MIDI. It writes an A4 PDF, editable MusicXML, performance MIDI and a conversion report. [Initial implementation](https://github.com/CODe5753/piano-scribe/commit/62b01d13430161f6bc862260aa5f69175d693080)
