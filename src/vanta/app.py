from __future__ import annotations

import argparse
import logging
import signal
import sys
from collections.abc import Sequence

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QApplication, QStyle

from vanta import __version__
from vanta.core.clipboard import run_clipboard_daemon
from vanta.ui.main_window import MainWindow


def _parse_arguments(arguments: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="vanta",
        description="Search and launch installed Linux applications.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "--clipboard-daemon",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    options, _unknown = parser.parse_known_args(arguments)
    return options


def _configure_high_dpi() -> None:
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)


def _application_icon(application: QApplication) -> QIcon:
    icon = QIcon.fromTheme("system-search")
    if icon.isNull():
        icon = application.style().standardIcon(QStyle.SP_DesktopIcon)
    return icon


def _install_sigint_handler(application: QApplication) -> QTimer:
    def quit_on_sigint(_signum, _frame) -> None:
        application.quit()

    signal.signal(signal.SIGINT, quit_on_sigint)

    # Let Python process signals while Qt owns the event loop.
    timer = QTimer(application)
    timer.timeout.connect(lambda: None)
    timer.start(250)
    return timer


def main(argv: Sequence[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.WARNING,
        format="vanta: %(levelname)s: %(message)s",
    )
    arguments = list(sys.argv if argv is None else argv) or ["vanta"]
    options = _parse_arguments(arguments[1:])
    if options.clipboard_daemon:
        return run_clipboard_daemon()

    _configure_high_dpi()
    application = QApplication(arguments)
    application.setApplicationName("Vanta")
    application.setApplicationDisplayName("Vanta")
    application.setApplicationVersion(__version__)
    application.setOrganizationName("Vanta")
    application.setDesktopFileName("vanta")
    application.setWindowIcon(_application_icon(application))

    window = MainWindow()
    window.show()

    signal_timer = _install_sigint_handler(application)
    exit_code = application.exec_()
    signal_timer.stop()
    return exit_code
