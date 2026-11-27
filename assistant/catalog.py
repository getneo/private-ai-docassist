"""Build a replacement index off-thread and publish it as one snapshot."""

from dataclasses import dataclass
from threading import Lock, Thread


@dataclass(frozen=True)
class Index:
    search: object
    files: list
    retrieval: str
    folder: object = None


class Catalog:
    def __init__(self, index, report, scan, build):
        self._lock = Lock()
        self._index = index
        self._report = report
        self._state = "ready"
        self._message = ""
        self._scan = scan
        self._build = build

    def snapshot(self):
        with self._lock:
            return self._index, self._report, self._state, self._message

    def refresh(self, folder=None):
        with self._lock:
            if self._state == "running":
                return False
            previous = self._index
            self._state = "running"
            self._message = ""
            try:
                Thread(
                    target=self._refresh, args=(previous, folder), daemon=True
                ).start()
            except RuntimeError:
                self._state = "failed"
                self._message = (
                    "Could not start a refresh. The previous index is still active."
                )
                raise
            return True

    def _refresh(self, previous, folder):
        report = None
        try:
            target = folder if folder is not None else previous.folder
            files, sections, report = (
                self._scan(target) if target is not None else self._scan()
            )
            if not sections:
                raise ValueError("No searchable files")
            index = self._build(files, sections, previous.retrieval == "hybrid")
            index = Index(index.search, index.files, index.retrieval, target)
        except Exception:
            with self._lock:
                if report is not None:
                    self._report = report
                self._state = "failed"
                self._message = (
                    "No searchable files found. The previous index is still active."
                    if report is not None and not files
                    else "Refresh failed. The previous index is still active."
                )
            return
        with self._lock:
            self._index = index
            self._report = report
            self._state = "ready"
            self._message = "Refresh complete."
