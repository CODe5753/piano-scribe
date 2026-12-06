"""Invoke the production CLI after removing preregistered evaluation score lineages."""

import argparse
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from piano_scribe import catalogue, cli


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('excluded', type=Path, help='JSON list of excluded catalogue SHA-256 digests')
    parser.add_argument('cli_args', nargs=argparse.REMAINDER, help='normal piano-scribe arguments')
    args = parser.parse_args()
    excluded = set(json.loads(args.excluded.read_text(encoding='utf-8')))
    entries = catalogue.catalogue_entries()
    actual_ids = {entry['sha256'] for entry in entries}
    if missing := excluded.difference(actual_ids):
        parser.error(f'Excluded score hashes absent from the current index: {sorted(missing)}')
    eligible = [entry for entry in entries if entry['sha256'] not in excluded]
    cli_args = args.cli_args[1:] if args.cli_args[:1] == ['--'] else args.cli_args
    print(f'Evaluation catalogue: {len(eligible)} scores, {len(entries) - len(eligible)} masked.', file=sys.stderr)
    with (TemporaryDirectory() as tmp,
          patch.object(cli, 'DEFAULT_REFERENCES', Path(tmp) / 'empty-local-library'),
          patch.object(catalogue, 'catalogue_entries', return_value=eligible)):
        return cli.main(cli_args)


if __name__ == '__main__':
    raise SystemExit(main())
