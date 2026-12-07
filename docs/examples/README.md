# Example recordings and scores

## Goldberg Variations, BWV 988, Variation 1

Piano Scribe 0.5.1 generated this three-page example from Kimiko Ishizaka’s 2012 Open Goldberg Variations studio recording. The program detected the performance, aligned it to a score and engraved the result. [Sample PDF](goldberg-variation-1.pdf) · [Recording project](https://opengoldbergvariations.org/) · [Timing and transcription measurements](../../benchmarks/field-inputs.md)

Music by Johann Sebastian Bach, public domain. The guide was Noctave’s edition based on the OpenGoldberg MuseScore transcription (CC0, via PDMX), checked against the 1853 Bach-Gesellschaft edition edited by Carl Ferdinand Becker. This performance-derived adaptation is distributed under CC BY 4.0. [Noctave edition](https://noctavepiano.com/en/sheet-music/bach-goldberg-variation-1/) · [OpenGoldberg transcription](https://musescore.com/user/9836/scores/48072) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

The repository cover uses a cropped, rotated and recoloured excerpt from page 1. The score excerpt in the cover carries the same CC BY 4.0 attribution. [Repository cover](../assets/cover.png)

## Promises to Keep

Listen to the first 40 seconds of Kevin MacLeod’s solo piano impromptu and follow the same passage in the PDF. Piano Scribe inferred the notes, pulse and staff assignments from the MP3 with the score catalogue and local reference library disabled. The PDF is the unedited CLI output. [Audio excerpt](promises-to-keep.mp3) · [Generated score](promises-to-keep.pdf)

In the opening phrases, the model alternates between 4/4 and 3/4. Listen to the repeated notes while following the barlines to decide how you would group them.

From the repository root, run the following command to generate the score from the included excerpt.

```sh
uv run --frozen piano-scribe docs/examples/promises-to-keep.mp3 --no-reference --title "Promises to Keep - Kevin MacLeod (excerpt)"
```

*Promises to Keep* by Kevin MacLeod (incompetech.com), ISRC USUAN1200004. The original recording is licensed under CC BY 4.0. The project clipped the opening 40 seconds, re-encoded them as MP3 and transcribed that excerpt. The clip and score are distributed under CC BY 4.0. [Original track and credit](https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1200004) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

## Four-note installation check

The project supplies an original four-quarter-note MIDI fixture for release checks under the project licence. Its notes are C3, C4, E4 and G4. From the repository root, run the command below to produce a one-page PDF, editable MusicXML and a copy of the performance MIDI. Rendering this fixture uses a fixed tempo and meter and works offline after installation. [MIDI input](four-notes.mid) · [Project licence](../../LICENSE)

```sh
uv run --frozen piano-scribe docs/examples/four-notes.mid --title "Four notes" --no-reference --meter 4/4 --bpm 120
```
