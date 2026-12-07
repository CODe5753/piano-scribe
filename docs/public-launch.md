# Release process

Publish GitHub prereleases and stable releases from tested tags. The first candidate uses Python version `0.6.0rc1` and Git tag `v0.6.0-rc.1`. Its stable successor uses Python version `0.6.0` and Git tag `v0.6.0`.

## Verify the candidate

1. Check that `pyproject.toml`, `uv.lock` and the version badges in all README translations use the candidate version. Add a dated English changelog entry describing changes users can observe. Link each score-accuracy claim to its metric, comparison version and test set. [Changelog](../CHANGELOG.md) · [Score evaluation protocol](../benchmarks/README.md)
2. In a clean checkout, run `uv sync --frozen` and `uv run --frozen pytest -q`. Every pull request also runs **Offline waveform to PDF** on Ubuntu, using a local WAV with network access disabled for the transcription test. Dependency installation happens before the offline test. [Pull request workflow](../.github/workflows/pull-request.yml)
3. Tag the tested commit. **Platform check** checks out the event SHA and runs the full suite on Ubuntu 24.04 x86-64 and Windows Server 2022 x64 for a new tag or manual dispatch. Record the commit SHA, run URL and both job outcomes for the tag. [Platform check](../.github/workflows/platform-check.yml)
4. Exercise a full YouTube URL separately and record the input, OS, architecture and PDF page count. Report local waveform, MIDI and live-download checks with their respective platforms. For changes to detection or notation, include before-and-after results on the same performances and editions. [First-score example](../README.md#generate-your-first-score) · [Benchmark protocol](../benchmarks/README.md)

## Build and publish a prerelease

1. Build the wheel and source distribution from the tagged checkout with `uv build`. Install each distribution in a clean Python 3.11 environment and run the installed `piano-scribe` from outside the checkout. Use the example MIDI, `--no-reference --meter 4/4 --bpm 120`, and verify the four pitches in MusicXML and one readable PDF page. [Example MIDI, pitches and command](examples/README.md#four-note-installation-check)
2. Attach the tested wheel, source distribution, original four-note MIDI, its generated PDF and a SHA-256 manifest of those four files to the release. Verify each file against the manifest. The Goldberg example has separate performance and edition credits. Third-party engines, models and score editions retain their own terms. [Example credits](examples/README.md) · [Licence scope](../licenses/Scope.md)
3. Draft and publish the release against the existing tag with GitHub’s **pre-release** flag. Include the version, full commit SHA, platform run link, install instructions, asset verification steps and known limitations. Use the changelog for user-visible changes and generated release notes for merged pull requests and contributors. [Release-note categories](../.github/release.yml) · [Installation](../README.md#installation)

## Promote to stable

After the candidate passes the installation, conversion and platform checks, update the version, lockfile, changelog and the version badges in all README translations to `0.6.0`. Create a new `v0.6.0` tag. Build, install and verify the stable distributions and publish them with their own checksums and tag-specific workflow link as a stable release. Keep candidate tags and their assets available for reproducing earlier reports.

## Public availability

Piano Scribe became publicly available on December 7, 2026, after the first stable release was verified in the private repository. GitHub private vulnerability reporting is enabled. [Contribution guide](../CONTRIBUTING.md) · [Report a security concern privately](https://github.com/CODe5753/piano-scribe/security/advisories/new) · [Licence scope](../licenses/Scope.md)

### Main branch protection

The active **Protect main** ruleset applies to the default branch. Use the branch rules query below to verify the effective configuration. [Active ruleset](https://github.com/CODe5753/piano-scribe/rules/28917158)

GitHub Free supports branch rulesets on public repositories. A personal private repository can activate the same ruleset with GitHub Pro. Making a repository public grants read access. Merging into the upstream repository still requires write access. [GitHub ruleset availability](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets)

If the ruleset ever needs to be recreated, a repository administrator can run the first command from the repository root. The second command lists the rules GitHub currently applies to `main`. [Ruleset configuration](../.github/rulesets/main.json)

```sh
gh api --method POST repos/CODe5753/piano-scribe/rulesets --input .github/rulesets/main.json
gh api repos/CODe5753/piano-scribe/rules/branches/main --jq '.[].type'
```

Expect `pull_request`, `required_status_checks`, `non_fast_forward` and `deletion`. Every change to `main` goes through a PR, with review threads resolved, the branch up to date and the GitHub Actions check **Offline waveform to PDF** passing. Force pushes and branch deletion are blocked. The bypass list is empty. Required reviewer approvals are set to zero so the sole maintainer can merge a passing PR. Set this to one when a second reviewer with write access is available.
