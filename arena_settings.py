"""Portable per-user audio preferences. Invalid files revert to safe defaults."""
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import sys


def preferences_path():
    if override := os.environ.get("BLAST_ARENA_SETTINGS"):
        return Path(override).expanduser()
    if sys.platform == "win32" and (root := os.environ.get("APPDATA")):
        return Path(root) / "Blast Arena" / "audio.json"
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/Blast Arena/audio.json"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "blast-arena/audio.json"


@dataclass
class AudioOptions:
    music_enabled: bool = True
    music_volume: int = 35
    sfx_volume: int = 65

    @classmethod
    def load(cls):
        defaults = cls()
        try:
            values = json.loads(preferences_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return defaults
        if not isinstance(values, dict):
            return defaults
        for key, default in asdict(defaults).items():
            value = values.get(key)
            if type(value) is type(default):
                setattr(defaults, key, value if isinstance(default, bool) else max(0, min(100, value)))
        return defaults

    def save(self):
        path = preferences_path()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(asdict(self), indent=2) + "\n", encoding="utf-8")
        except OSError:
            return False
        return True
