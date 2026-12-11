from __future__ import annotations

from pathlib import Path

from PyQt5.QtCore import QThread, pyqtSignal

from vanta.core.file_search import search_files


class FileSearchWorker(QThread):
    results_ready = pyqtSignal(str, object, bool)

    def __init__(self, query: str, parent=None):
        super().__init__(parent)
        self.query = query

    def run(self) -> None:
        matches, truncated = search_files(
            Path.home(),
            self.query,
            cancelled=self.isInterruptionRequested,
        )
        if self.isInterruptionRequested():
            return
        self.results_ready.emit(self.query, matches, truncated)
