"""User-configured music library and per-user application cache."""

from platformdirs import user_cache_path, user_music_path

CACHE = user_cache_path("Piano Scribe", appauthor=False)
MUSIC = user_music_path()
