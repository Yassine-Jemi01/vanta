from __future__ import annotations

import logging

from PyQt5.QtCore import QThread, pyqtSignal

from vanta.core.discovery import ApplicationDiscovery

LOGGER = logging.getLogger(__name__)


class ApplicationLoader(QThread):
    loaded = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

    def run(self) -> None:
        try:
            applications = ApplicationDiscovery().discover()
        except Exception as exc:  # Report any discovery failure in the UI.
            LOGGER.exception("Application discovery failed")
            self.failed.emit(str(exc) or exc.__class__.__name__)
            return
        self.loaded.emit(applications)
