# Goldberg Variations, BWV 988, Variation 1

Piano Scribe 0.5.1 generated this three-page example from Kimiko Ishizaka’s 2012 Open Goldberg Variations studio recording. The program detected the performance, aligned it to a score and engraved the result. [Sample PDF](goldberg-variation-1.pdf) · [Recording project](https://opengoldbergvariations.org/) · [Timing and transcription measurements](../../benchmarks/field-inputs.md)

Music by Johann Sebastian Bach, public domain. The guide was Noctave’s edition based on the OpenGoldberg MuseScore transcription (CC0, via PDMX), checked against the 1853 Bach-Gesellschaft edition edited by Carl Ferdinand Becker. This performance-derived adaptation is distributed under CC BY 4.0. [Noctave edition](https://noctavepiano.com/en/sheet-music/bach-goldberg-variation-1/) · [OpenGoldberg transcription](https://musescore.com/user/9836/scores/48072) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

The repository cover uses a cropped, rotated and recoloured excerpt from page 1. The score excerpt in the cover carries the same CC BY 4.0 attribution. [Repository cover](../assets/cover.png)

## Four-note installation check

The project supplies an original four-quarter-note MIDI fixture for release checks under the project licence. Its notes are C3, C4, E4 and G4. From the repository root, run the command below to produce a one-page PDF, editable MusicXML and a copy of the performance MIDI. Rendering this fixture uses a fixed tempo and meter and works offline after installation. [MIDI input](four-notes.mid) · [Project licence](../../LICENSE)

```sh
uv run --frozen piano-scribe docs/examples/four-notes.mid --title "Four notes" --no-reference --meter 4/4 --bpm 120
```
