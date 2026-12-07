# Proposed public release process

## First release

Use the existing private repository to prepare a release candidate. A suitable next version for the platform expansion is `0.6.0rc1` in Python and `v0.6.0-rc.1` as the Git tag. Draft a GitHub prerelease against the tested commit. Include installation instructions, a redistributable input and example PDF, checksums for any attached distributions, known limitations and the exact platform-check run. Record which platforms generated an actual PDF and which input types were tested. Promote to `v0.6.0` after the installation instructions work from a clean checkout of the candidate. Publish model weights and sample media only where their individual terms allow redistribution. [Licence scope](../licenses/Scope.md) · [Example credits](examples/README.md)

## Change history

Maintain one English `CHANGELOG.md` with an `Unreleased` section. Describe user-visible changes to the CLI, output, supported environments and model requirements. For an accuracy claim, link the evaluation and identify the metric, test set and comparison version. On release, move the entries into a dated version section. Use GitHub's generated notes to credit contributors and link merged PRs. Link the changelog from both READMEs. [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) · [GitHub release notes](https://docs.github.com/en/repositories/releasing-projects-on-github/automatically-generated-release-notes)

## Contributions and bug reports

Add a short English `CONTRIBUTING.md` with environment setup, the test command, how to submit a small PR and how contributions are licensed under the project's noncommercial terms. Provide issue forms for installation failures and transcription errors. For a score error ask for the OS and architecture, version, command, affected time range or measure, expected notation and a shareable excerpt or redacted report. A link or a minimal MIDI example is sufficient when a recording or edition cannot be redistributed. Give security reports a private route in `SECURITY.md` and enable that route before advertising it. [yt-dlp contributing guide](https://github.com/yt-dlp/yt-dlp/blob/master/CONTRIBUTING.md)

## Checks before publication

Run the platform check on release candidates. For incoming PRs, make a short offline waveform-to-PDF regression a required check, and run the larger score benchmark on model or notation changes. Exercise a real YouTube URL separately before a release so failures at the download stage can be identified. Review the files and Git history that will become public, including benchmarks, media credits, machine-specific paths and licence notices. Record the public availability date separately from previous internal version numbers. [Platform check](../.github/workflows/platform-check.yml) · [Score benchmark protocol](../benchmarks/README.md)
