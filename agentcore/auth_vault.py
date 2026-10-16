# Credential vault. JSON file, mode 0600 on POSIX. Holds headers and
# cookies keyed by name. The agent pulls auth material from here rather
# than hardcoding keys in the planner prompt.

from __future__ import annotations
import json, os, stat                                 # File ops and mode.
from pathlib import Path                              # Path handling.


class AuthVault:
    def __init__(self, path: str):
        # Store the path and load existing data if the file exists.
        self.path = Path(path)
        self._data: dict[str, dict] = {}
        if self.path.exists():
            self._data = json.loads(self.path.read_text() or "{}")

    def get(self, key: str) -> dict:
        # Return a copy so callers cannot mutate the internal store.
        return dict(self._data.get(key, {}))

    def headers_for(self, key: str) -> dict:
        # Convenience: pull just the headers sub-dict for a key.
        return self.get(key).get("headers", {})

    def cookies_for(self, key: str) -> dict:
        # Convenience: pull just the cookies sub-dict.
        return self.get(key).get("cookies", {})

    def set(self, key: str, value: dict):
        # Write the entry and persist to disk. Tighten permissions to
        # owner-only on POSIX. Ignore chmod failures on Windows.
        self._data[key] = value
        self.path.write_text(json.dumps(self._data, indent=2))
        try:
            os.chmod(self.path, stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            pass
