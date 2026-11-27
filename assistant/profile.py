"""Persist private folder notes with atomic replacement."""

import hashlib
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


class FolderProfile:
    def __init__(self, directory, folder):
        self.directory = directory
        key = hashlib.sha256(os.fsencode(folder.resolve())).hexdigest()
        self.path = directory / (key + ".txt")

    def read(self):
        try:
            return self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return ""

    def save(self, notes):
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=self.path.parent, delete=False) as temp:
            path = Path(temp.name)
            try:
                temp.write(notes.encode("utf-8"))
                temp.flush()
                os.fsync(temp.fileno())
                temp.close()
                os.replace(path, self.path)
            finally:
                path.unlink(missing_ok=True)
