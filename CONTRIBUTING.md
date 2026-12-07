# Contributing to Piano Scribe

For an installation or conversion failure, include the command and the first error you saw. For an incorrect score, give the timestamp or printed measure and describe the notes you expected. A small MIDI example or a link to a shareable recording is enough to start. Security concerns have a private reporting route. [Installation report](https://github.com/CODe5753/piano-scribe/issues/new?template=install.yml) · [Score report](https://github.com/CODe5753/piano-scribe/issues/new?template=score.yml) · [Security reporting](SECURITY.md)

## Work on a change

Install the system tools for your platform, clone the repository or your fork, and run the following commands from the checkout. The lockfile sets up the project's Python 3.11 environment. [Installation guide](README.md#installation) · [한국어 설치 안내](README.ko.md)

```sh
uv sync --frozen
uv run --frozen piano-scribe --help
uv run --frozen pytest -q
```

The CLI and PDF tests give a quicker check while editing input or rendering code. They exercise local files and open the generated PDF. [CLI tests](tests/test_cli.py) · [Rendering tests](tests/test_render.py)

```sh
uv run --frozen pytest -q tests/test_cli.py tests/test_render.py
```

For a transcription change, compare the same performance before and after. Give the edition and whether its repeats were unfolded. If you report an F1 score, include the matched, reference and output note counts, the timing tolerance and which reader you used. For key-strike detection measured against a sensor MIDI, give the tolerance in milliseconds. [Benchmark protocol](benchmarks/README.md) · [Example with both score readers](benchmarks/release-051.md)

## Submit a pull request

Make the change on a branch and open a pull request against `main`. Describe what changes for someone using the CLI, link a relevant issue if one exists and list the commands you ran with their results. A small regression fixture is particularly helpful when a problem depends on one measure, codec or operating system.

Original contributions to the code and documentation are distributed under the project's PolyForm Noncommercial 1.0.0 licence. For an edition, recording, font or third-party code sample, identify the source and applicable terms. Share only material you have permission to redistribute. [Project licence](LICENSE) · [Scope and third-party notices](licenses/Scope.md)
