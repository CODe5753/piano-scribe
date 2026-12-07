"""Run the regular CLI with public score retrieval and an empty personal library."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from piano_scribe import cli

if __name__ == "__main__":
    with TemporaryDirectory() as library, patch.object(cli, "DEFAULT_REFERENCES", Path(library) / "empty"):
        raise SystemExit(cli.main())
