"""User-configured music library and per-user application cache."""

import sys
from pathlib import Path

from platformdirs import user_cache_path, user_music_path

if sys.platform == "darwin":
    # Existing Mac installations keep their downloaded models and scores here,
    # including shells that set XDG paths for other command-line tools.
    CACHE = Path.home() / "Library" / "Caches" / "Piano Scribe"
    MUSIC = Path.home() / "Music"
else:
    CACHE = user_cache_path("Piano Scribe", appauthor=False)
    MUSIC = user_music_path()
