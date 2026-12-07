"""Bundled, edition-specific clocks derived from independent public performances."""

import re
import zlib
from importlib.resources import files
from zipfile import BadZipFile

import numpy as np


def load_performance_templates(digest):
    """Return usable clocks for this exact score, or an empty list for normal score matching."""
    if not isinstance(digest, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", digest):
        return []
    digest = digest.lower()
    path = files("piano_scribe").joinpath("data", "performance-templates", f"{digest}.npz")
    try:
        with path.open("rb") as source, np.load(source, allow_pickle=False) as pack:
            if pack["edition"].tolist() != digest.encode("ascii"):
                return []
            names = pack["names"].astype(str).tolist()
            identities = pack["identities"].astype(str).tolist()
            offsets, pitches, ticks = pack["offsets"], pack["pitches"], pack["ticks"]
        if (len(names) < 3 or len(set(names)) != len(names) or len(set(identities)) != len(names)
                or len(identities) != len(names) or not all(re.fullmatch(r"[0-9a-f]{64}", x) for x in identities)
                or offsets.shape != (len(names) + 1,) or offsets.dtype != np.dtype("<u4")
                or offsets[0] != 0 or np.any(offsets[1:] <= offsets[:-1])
                or pitches.shape != (int(offsets[-1]),) or ticks.shape != pitches.shape
                or pitches.dtype != np.uint8 or ticks.dtype != np.dtype("<i2") or np.any(pitches > 127)):
            return []
        from .performance_clock import ClockTemplate

        quarters = ticks / 48.0
        return [ClockTemplate(name, ident, pitches[start:end], quarters[start:end])
                for name, ident, start, end in zip(names, identities, offsets[:-1], offsets[1:], strict=True)]
    except (OSError, EOFError, ValueError, TypeError, KeyError, BadZipFile, zlib.error):
        return []
