from __future__ import annotations

import logging
import sqlite3
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from PyQt5.QtCore import (
    QEvent,
    QItemSelectionModel,
    QModelIndex,
    Qt,
    QTimer,
    QUrl,
)
from PyQt5.QtGui import (
    QCloseEvent,
    QCursor,
    QDesktopServices,
    QIcon,
    QKeySequence,
    QPalette,
    QStandardItem,
    QStandardItemModel,
)
from PyQt5.QtWidgets import (
    QAction,
    QActionGroup,
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QMainWindow,
    QMenu,
    QMessageBox,
    QShortcut,
    QStyle,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from vanta.core.actions import (
    SystemAction,
    SystemActionError,
    available_system_actions,
    launch_system_action,
)
from vanta.core.calculator import evaluate_expression, format_result
from vanta.core.clipboard import (
    ClipboardEntry,
    ClipboardHistoryStore,
    set_clipboard_autostart,
)
from vanta.core.file_search import FileSearchMatch
from vanta.core.launcher import ApplicationLauncher, LaunchError
from vanta.core.models import DesktopAction, DesktopApplication
from vanta.core.plugins import PluginManager, PluginMatch
from vanta.core.settings import SettingsStore
from vanta.core.shortcuts import ShortcutError, configure_gnome_shortcut
from vanta.core.state import LauncherState
from vanta.ui.delegate import (
    ACTION_ROLE,
    APPLICATION_ROLE,
    CALCULATION_ROLE,
    CLIPBOARD_ROLE,
    FILE_ROLE,
    KIND_ROLE,
    PLUGIN_ROLE,
    LauncherDelegate,
)
from vanta.ui.file_search_worker import FileSearchWorker
from vanta.ui.icons import application_icon
from vanta.ui.loader import ApplicationLoader
from vanta.ui.style import apply_theme, ensure_user_stylesheet, load_stylesheet

LOGGER = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    MAX_RESULTS = 14
    MAX_FAVORITES = 8
    MAX_SUGGESTIONS = 8

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Vanta")
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.resize(660, 510)
        self.setMinimumSize(480, 360)

        self._qt_application = QApplication.instance()
        self._system_palette = QPalette(self._qt_application.palette())
        self.state = LauncherState(SettingsStore())
        apply_theme(self._qt_application, self.state.theme, self._system_palette)

        self.launcher = ApplicationLauncher()
        self.loader: ApplicationLoader | None = None
        self.clipboard_store = ClipboardHistoryStore()
        self.plugin_manager = PluginManager()
        self._file_workers: list[FileSearchWorker] = []
        self._drag_position = None
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(90)
        self._search_timer.timeout.connect(lambda: self._update_results(self.search_input.text()))

        self._build_ui()
        self._build_shortcuts()
        self._build_menu()
        self._append_hint("Scanning installed applications…")
        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start(30_000)
        self._update_clock()
        self.reload_style()
        self._center_on_screen()
        self._load_applications()

    def _build_ui(self) -> None:
        central = QWidget(self)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)

        self.surface = QFrame(central)
        self.surface.setObjectName("surface")
        layout = QVBoxLayout(self.surface)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(0)

        self.search_input = QLineEdit(self.surface)
        self.search_input.setObjectName("searchInput")
        self.search_input.setPlaceholderText("Search applications and commands…")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setAccessibleName("Application search")
        self.search_input.textChanged.connect(self._on_search_text_changed)
        self.search_input.returnPressed.connect(self._launch_selected)
        top.addWidget(self.search_input, 1)

        self.clipboard_button = QToolButton(self.surface)
        self.clipboard_button.setObjectName("clipboardButton")
        self.clipboard_button.setText("Clipboard")
        self.clipboard_button.setIcon(
            QIcon.fromTheme(
                "edit-paste",
                self.style().standardIcon(QStyle.SP_FileDialogDetailedView),
            )
        )
        self.clipboard_button.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.clipboard_button.setCheckable(True)
        self.clipboard_button.setFixedHeight(46)
        self.clipboard_button.setMinimumWidth(108)
        self.clipboard_button.setToolTip("Show clipboard history")
        self.clipboard_button.setAccessibleName("Clipboard history")
        self.clipboard_button.setFocusPolicy(Qt.NoFocus)
        self.clipboard_button.clicked.connect(self._toggle_clipboard_mode)
        top.addWidget(self.clipboard_button)

        self.menu_button = QToolButton(self.surface)
        self.menu_button.setObjectName("menuButton")
        self.menu_button.setText("⋯")
        self.menu_button.setFixedSize(42, 46)
        self.menu_button.setToolTip("Settings")
        self.menu_button.setAccessibleName("Settings menu")
        self.menu_button.setFocusPolicy(Qt.NoFocus)
        self.menu_button.clicked.connect(self._show_menu)
        top.addWidget(self.menu_button)

        self.model = QStandardItemModel(self)
        self.results = QListView(self.surface)
        self.results.setObjectName("results")
        self.results.setModel(self.model)
        self.results.setItemDelegate(LauncherDelegate(self.results))
        self.results.setEditTriggers(QListView.NoEditTriggers)
        self.results.setSelectionMode(QListView.SingleSelection)
        self.results.setVerticalScrollMode(QListView.ScrollPerPixel)
        self.results.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.results.setMouseTracking(True)
        self.results.setFocusPolicy(Qt.NoFocus)
        self.results.setAccessibleName("Applications")
        self.results.entered.connect(self._select_hovered)
        self.results.activated.connect(self._launch_index)
        self.results.setContextMenuPolicy(Qt.CustomContextMenu)
        self.results.customContextMenuRequested.connect(self._context_menu)

        self.footer = QHBoxLayout()
        self.footer.setContentsMargins(14, 8, 14, 9)
        self.footer.setSpacing(8)
        self.clock_label = QLabel("◷  --:--", self.surface)
        self.clock_label.setObjectName("footer")
        self.count_label = QLabel("Loading applications…", self.surface)
        self.count_label.setObjectName("footer")
        self.help_label = QLabel(
            "Enter  Open / Copy    ↑↓  Select    Ctrl+B  Favorite    Esc  Close",
            self.surface,
        )
        self.help_label.setObjectName("footer")
        self.help_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.footer.addWidget(self.clock_label)
        self.footer.addStretch(1)
        self.footer.addWidget(self.count_label)
        self.footer.addSpacing(18)
        self.footer.addWidget(self.help_label)

        separator = QFrame(self.surface)
        separator.setObjectName("footerSeparator")
        separator.setFixedHeight(1)

        layout.addLayout(top)
        layout.addWidget(self.results, 1)
        layout.addWidget(separator)
        layout.addLayout(self.footer)
        outer.addWidget(self.surface)
        self.setCentralWidget(central)

        self._drag_widgets = (
            self.surface,
            self.clock_label,
            self.count_label,
            self.help_label,
        )
        for widget in self._drag_widgets:
            widget.installEventFilter(self)

    def _build_shortcuts(self) -> None:
        shortcuts = [
            ("Ctrl+B", self._toggle_selected_favorite),
            ("Escape", self._escape),
            ("Ctrl+Q", self.close),
            ("Up", lambda: self._move_selection(-1)),
            ("Down", lambda: self._move_selection(1)),
        ]
        self._shortcuts = []
        for sequence, callback in shortcuts:
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.setContext(Qt.WidgetWithChildrenShortcut)
            shortcut.activated.connect(callback)
            self._shortcuts.append(shortcut)

    def _build_menu(self) -> None:
        self.menu = QMenu(self)

        appearance_menu = self.menu.addMenu("Appearance")
        self._theme_action_group = QActionGroup(self)
        self._theme_action_group.setExclusive(True)
        self._theme_actions: dict[str, QAction] = {}

        for mode, label in (
            ("system", "Follow system"),
            ("dark", "Dark"),
            ("black", "Black"),
            ("light", "Light"),
        ):
            action = QAction(label, self)
            action.setCheckable(True)
            action.setChecked(self.state.theme == mode)
            self._theme_action_group.addAction(action)
            appearance_menu.addAction(action)
            action.triggered.connect(
                lambda _checked=False, selected=mode: self._set_theme(selected)
            )
            self._theme_actions[mode] = action

        appearance_menu.addSeparator()
        customize_style = QAction("My customization", self)
        customize_style.triggered.connect(self._open_custom_style)
        appearance_menu.addAction(customize_style)
        reload_customization = QAction("Reload customization", self)
        reload_customization.triggered.connect(self.reload_style)
        appearance_menu.addAction(reload_customization)

        self.menu.addSeparator()
        self.clipboard_toggle = QAction("Enable clipboard history (stores text locally)", self)
        self.clipboard_toggle.setCheckable(True)
        self.clipboard_toggle.setChecked(self.state.clipboard_history_enabled)
        self.clipboard_toggle.triggered.connect(self._set_clipboard_history)
        self.menu.addAction(self.clipboard_toggle)
        clear_clipboard = QAction("Clear clipboard history", self)
        clear_clipboard.triggered.connect(self._clear_clipboard_history)
        self.menu.addAction(clear_clipboard)

        self.menu.addSeparator()
        global_shortcut = QAction("Enable global shortcut (Ctrl+Alt+Space)", self)
        global_shortcut.triggered.connect(self._enable_global_shortcut)
        self.menu.addAction(global_shortcut)

    def _set_clipboard_history(self, enabled: bool) -> None:
        try:
            self.state.set_clipboard_history_enabled(enabled)
            set_clipboard_autostart(enabled)
            if enabled:
                subprocess.Popen(
                    [sys.executable, "-m", "vanta", "--clipboard-daemon"],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    close_fds=True,
                    start_new_session=True,
                )
        except (OSError, RuntimeError) as exc:
            self.state.set_clipboard_history_enabled(not enabled)
            self.clipboard_toggle.setChecked(not enabled)
            if enabled:
                try:
                    set_clipboard_autostart(False)
                except OSError:
                    LOGGER.exception("Could not remove clipboard autostart entry")
            QMessageBox.warning(self, "Clipboard history", str(exc))
            return

        if self.search_input.text().strip().casefold().startswith("clip:"):
            self._update_results(self.search_input.text())

    def _clear_clipboard_history(self) -> None:
        answer = QMessageBox.question(
            self,
            "Clear clipboard history",
            "Permanently delete all locally saved clipboard text?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        try:
            self.clipboard_store.clear()
        except (OSError, sqlite3.Error) as exc:
            QMessageBox.warning(self, "Clipboard history", str(exc))
            return
        if self.search_input.text().strip().casefold().startswith("clip:"):
            self._update_results(self.search_input.text())

    def _set_theme(self, theme: str) -> None:
        self.state.set_theme(theme)
        apply_theme(self._qt_application, theme, self._system_palette)
        for mode, action in self._theme_actions.items():
            action.setChecked(mode == theme)
        self.reload_style()

    def _show_menu(self) -> None:
        self.menu.exec_(self.menu_button.mapToGlobal(self.menu_button.rect().bottomLeft()))

    def _enable_global_shortcut(self) -> None:
        try:
            shortcut = configure_gnome_shortcut()
        except ShortcutError as exc:
            QMessageBox.information(self, "Global shortcut", str(exc))
            return
        QMessageBox.information(
            self,
            "Global shortcut enabled",
            f"Vanta can now be opened from anywhere with {shortcut}.",
        )

    def _center_on_screen(self) -> None:
        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        if screen:
            geometry = screen.availableGeometry()
            self.move(
                geometry.x() + (geometry.width() - self.width()) // 2,
                geometry.y() + (geometry.height() - self.height()) // 2,
            )

    def _load_applications(self) -> None:
        self.loader = ApplicationLoader(self)
        self.loader.loaded.connect(self._applications_loaded)
        self.loader.failed.connect(self._applications_failed)
        self.loader.start()

    def _applications_loaded(self, applications) -> None:
        self.state.set_applications(applications)
        self._update_count(len(applications))
        self._update_results(self.search_input.text())
        self.search_input.setFocus()

    def _applications_failed(self, message: str) -> None:
        self.count_label.setText("Scan failed")
        QMessageBox.warning(
            self,
            "Vanta could not scan applications",
            message,
        )

    def _update_count(self, count: int) -> None:
        noun = "app" if count == 1 else "apps"
        self.count_label.setText(f"{count} {noun}")

    def _on_search_text_changed(self, query: str) -> None:
        clipboard_mode = query.strip().casefold().startswith("clip:")
        self.clipboard_button.setChecked(clipboard_mode)
        self.clipboard_button.setToolTip(
            "Search applications" if clipboard_mode else "Show clipboard history"
        )
        self.search_input.setPlaceholderText(
            "Search clipboard history…" if clipboard_mode else "Search applications and commands…"
        )
        self._schedule_results(query)

    def _toggle_clipboard_mode(self) -> None:
        query = self.search_input.text().strip()
        if query.casefold().startswith("clip:"):
            updated = query[5:].strip()
        else:
            updated = f"clip: {query}" if query else "clip:"
        self.search_input.setText(updated)
        self.search_input.setFocus()
        self.search_input.setCursorPosition(len(updated))

    def _schedule_results(self, _query: str = "") -> None:
        self._search_timer.start()

    def _cancel_file_searches(self) -> None:
        for worker in self._file_workers:
            if worker.isRunning():
                worker.requestInterruption()

    def _show_file_search(self, query: str) -> None:
        self._cancel_file_searches()
        self._append_header("FILES")
        if len(query) < 2:
            self.count_label.setText("File search")
            self._append_hint(
                "Type at least two characters after file: to search your home folder."
            )
            self._clear_selection()
            return
        self.count_label.setText("Searching files…")
        self._append_hint("Searching files in your home folder…")
        worker = FileSearchWorker(query, self)
        worker.results_ready.connect(self._file_search_ready)
        worker.finished.connect(lambda selected=worker: self._remove_file_worker(selected))
        self._file_workers.append(worker)
        worker.start()

    def _remove_file_worker(self, worker: FileSearchWorker) -> None:
        if worker in self._file_workers:
            self._file_workers.remove(worker)

    def _file_search_ready(
        self,
        query: str,
        matches: list[FileSearchMatch],
        truncated: bool,
    ) -> None:
        current = self.search_input.text().strip()
        if not current.casefold().startswith("file:") or current[5:].strip() != query:
            return
        self.model.clear()
        self._append_header("FILES")
        self.count_label.setText(f"{len(matches)} file results")
        for match in matches:
            self._append_file(match)
        if not matches:
            self._append_hint("No matching files found.")
        if truncated:
            self._append_hint("Search limit reached; refine the query for more results.")
        self._clear_selection()

    def _show_clipboard_history(self, query: str) -> None:
        self._cancel_file_searches()
        self._append_header("CLIPBOARD HISTORY")
        try:
            entries = self.clipboard_store.recent(query, limit=self.MAX_RESULTS)
        except (OSError, sqlite3.Error):
            LOGGER.exception("Could not read clipboard history")
            self._append_hint("Clipboard history could not be read.")
            self._clear_selection()
            return
        self.count_label.setText(f"{len(entries)} clipboard entries")
        if not self.state.clipboard_history_enabled:
            self._append_hint("Monitoring is off; saved entries are still available.")
        for entry in entries:
            self._append_clipboard_entry(entry)
        if not entries:
            hint = (
                "Clipboard monitoring is off. Enable it from the settings menu."
                if not self.state.clipboard_history_enabled
                else "No matching clipboard entries."
            )
            self._append_hint(hint)
        self._clear_selection()

    def _show_system_actions(self, query: str) -> None:
        self._cancel_file_searches()
        self._append_header("SYSTEM ACTIONS")
        actions = available_system_actions()
        needle = query.casefold()
        results = [
            action
            for action in actions
            if (
                not needle
                or needle in action.identifier
                or needle in action.title.casefold()
                or needle in action.description.casefold()
                or any(needle in keyword for keyword in action.keywords)
            )
        ]
        self.count_label.setText(f"{len(results)} system actions")
        for action in results:
            self._append_system_action(action)
        if not results:
            self._append_hint("No matching system actions are available on this desktop.")
        self._clear_selection()

    def _show_plugin_results(self, prefix: str, query: str) -> None:
        self._cancel_file_searches()
        self._append_header(f"PROVIDER: {prefix.upper()}")
        matches = self.plugin_manager.search(prefix, query, limit=self.MAX_RESULTS)
        self.count_label.setText(f"{len(matches)} provider results")
        for match in matches:
            self._append_plugin_result(match)
        if not matches:
            known = ", ".join(self.plugin_manager.prefixes())
            hint = "No installed providers."
            if known:
                hint = f"No results. Installed providers: {known}"
            self._append_hint(hint)
        self._clear_selection()

    def _update_results(self, query: str = "") -> None:
        self.model.clear()
        normalized = query.strip()
        lowered = normalized.casefold()

        if lowered.startswith("file:"):
            self._show_file_search(normalized[5:].strip())
            return
        if lowered.startswith("clip:"):
            self._show_clipboard_history(normalized[5:].strip())
            return
        if normalized.startswith(">") or lowered.startswith("action:"):
            offset = 1 if normalized.startswith(">") else 7
            action_query = normalized[offset:].strip()
            self._show_system_actions(action_query)
            return
        if ":" in normalized:
            prefix, provider_query = normalized.split(":", 1)
            if prefix and prefix not in {"file", "clip", "action"}:
                self._show_plugin_results(prefix.casefold(), provider_query.strip())
                return

        self._cancel_file_searches()
        if normalized:
            calculation = evaluate_expression(normalized)
            if calculation is not None:
                self._append_header("CALCULATION")
                self._append_calculation(calculation)

            self._append_header("APPLICATIONS")
            results = self.state.search(
                normalized,
                limit=self.MAX_RESULTS,
            )
            if not results and calculation is None:
                self._append_hint("No matching applications.")
            for result in results:
                self._append_application(result.application)
        else:
            favorites = self.state.favorite_applications()
            suggestions = self.state.suggested_applications(self.MAX_SUGGESTIONS)

            self._append_header("FAVORITES")
            if favorites:
                for application in favorites[: self.MAX_FAVORITES]:
                    self._append_application(application)
            else:
                self._append_hint("No favorites yet. Select an app and press Ctrl+B.")

            self._append_header("SUGGESTIONS")
            if suggestions:
                for application in suggestions:
                    self._append_application(application)

        self._clear_selection()

    def _append_header(self, text: str) -> None:
        item = QStandardItem(text)
        item.setData("header", KIND_ROLE)
        item.setFlags(Qt.NoItemFlags)
        self.model.appendRow(item)

    def _append_hint(self, text: str) -> None:
        item = QStandardItem(text)
        item.setData("hint", KIND_ROLE)
        item.setFlags(Qt.NoItemFlags)
        self.model.appendRow(item)

    def _append_calculation(self, value: int | float) -> None:
        result = format_result(value)
        icon = QIcon.fromTheme("accessories-calculator")
        if icon.isNull():
            icon = self.style().standardIcon(QStyle.SP_ComputerIcon)
        item = QStandardItem(icon, f"=  {result}")
        item.setData("calculation", KIND_ROLE)
        item.setData(value, CALCULATION_ROLE)
        item.setToolTip("Calculator · Press Enter to copy the result")
        item.setEditable(False)
        self.model.appendRow(item)

    def _append_file(self, match: FileSearchMatch) -> None:
        icon_type = QStyle.SP_DirIcon if match.is_directory else QStyle.SP_FileIcon
        item = QStandardItem(self.style().standardIcon(icon_type), match.path.name)
        item.setData("file", KIND_ROLE)
        item.setData(match.path, FILE_ROLE)
        item.setToolTip(str(match.path))
        item.setEditable(False)
        self.model.appendRow(item)

    def _append_clipboard_entry(self, entry: ClipboardEntry) -> None:
        preview = entry.text.replace("\r", "").replace("\n", " ↵ ").strip()
        if len(preview) > 90:
            preview = preview[:87] + "…"
        icon = self.style().standardIcon(QStyle.SP_FileDialogDetailedView)
        item = QStandardItem(icon, preview or "(empty text)")
        item.setData("clipboard", KIND_ROLE)
        item.setData(entry, CLIPBOARD_ROLE)
        item.setToolTip(entry.text)
        item.setEditable(False)
        self.model.appendRow(item)

    def _append_system_action(self, action: SystemAction) -> None:
        icon_names = {
            "lock": "system-lock-screen",
            "suspend": "system-suspend",
            "reboot": "system-reboot",
            "poweroff": "system-shutdown",
            "logout": "system-log-out",
        }
        icon = self.style().standardIcon(QStyle.SP_DialogApplyButton)
        from_theme = self.style().standardIcon(QStyle.SP_DesktopIcon)
        if icon_names.get(action.identifier):
            themed = QIcon.fromTheme(icon_names[action.identifier])
            icon = themed if not themed.isNull() else from_theme
        item = QStandardItem(icon, action.title)
        item.setData("system_action", KIND_ROLE)
        item.setData(action, ACTION_ROLE)
        item.setToolTip(action.description)
        item.setEditable(False)
        self.model.appendRow(item)

    def _append_plugin_result(self, match: PluginMatch) -> None:
        item = QStandardItem(
            self.style().standardIcon(QStyle.SP_ComputerIcon),
            match.result.title,
        )
        item.setData("plugin", KIND_ROLE)
        item.setData(match, PLUGIN_ROLE)
        if match.result.subtitle:
            item.setToolTip(match.result.subtitle)
        item.setEditable(False)
        self.model.appendRow(item)

    def _append_application(self, application: DesktopApplication) -> None:
        fallback = self.style().standardIcon(QStyle.SP_DesktopIcon)
        icon = application_icon(application.icon, fallback)

        item = QStandardItem(icon, application.name)
        item.setData("application", KIND_ROLE)
        item.setData(application, APPLICATION_ROLE)
        detail = application.comment or application.generic_name
        if detail:
            item.setToolTip(detail)
        item.setEditable(False)
        self.model.appendRow(item)

    def _clear_selection(self) -> None:
        self.results.clearSelection()
        self.results.setCurrentIndex(QModelIndex())

    def _select_application(self, desktop_id: str) -> bool:
        for row in range(self.model.rowCount()):
            index = self.model.index(row, 0)
            application = index.data(APPLICATION_ROLE)
            if application is not None and application.desktop_id == desktop_id:
                self._set_current_index(index)
                return True
        return False

    def _set_current_index(self, index: QModelIndex) -> None:
        self.results.setCurrentIndex(index)
        self.results.selectionModel().select(
            index,
            QItemSelectionModel.ClearAndSelect | QItemSelectionModel.Rows,
        )
        self.results.scrollTo(index)

    def _select_hovered(self, index: QModelIndex) -> None:
        if index.isValid() and index.data(KIND_ROLE) in {
            "application",
            "calculation",
            "file",
            "clipboard",
            "system_action",
            "plugin",
        }:
            self._set_current_index(index)

    def _move_selection(self, step: int) -> None:
        rows = [
            row
            for row in range(self.model.rowCount())
            if self.model.index(row, 0).data(KIND_ROLE)
            in {"application", "calculation", "file", "clipboard", "system_action", "plugin"}
        ]
        if not rows:
            return

        current = self.results.currentIndex().row()
        if current in rows:
            target = rows[(rows.index(current) + step) % len(rows)]
        else:
            target = rows[0] if step > 0 else rows[-1]
        self._set_current_index(self.model.index(target, 0))

    def _selected_application(self) -> DesktopApplication | None:
        index = self.results.currentIndex()
        if not index.isValid() or index.data(KIND_ROLE) != "application":
            return None
        return index.data(APPLICATION_ROLE)

    def _first_actionable_index(self) -> QModelIndex:
        actionable = {"application", "calculation", "file", "clipboard", "system_action", "plugin"}
        for row in range(self.model.rowCount()):
            index = self.model.index(row, 0)
            if index.data(KIND_ROLE) in actionable:
                return index
        return QModelIndex()

    def _launch_selected(self) -> None:
        if self._search_timer.isActive():
            self._search_timer.stop()
            self._update_results(self.search_input.text())

        index = self.results.currentIndex()
        if not index.isValid():
            index = self._first_actionable_index()
        if not index.isValid():
            return

        kind = index.data(KIND_ROLE)
        if kind == "calculation":
            QApplication.clipboard().setText(format_result(index.data(CALCULATION_ROLE)))
            self.close()
            return
        if kind == "file":
            path = Path(index.data(FILE_ROLE))
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
                QMessageBox.warning(self, "Could not open file", str(path))
                return
            self.close()
            return
        if kind == "clipboard":
            entry = index.data(CLIPBOARD_ROLE)
            QApplication.clipboard().setText(entry.text)
            self.close()
            return
        if kind == "system_action":
            action = index.data(ACTION_ROLE)
            if action.identifier in {"reboot", "poweroff", "logout"}:
                answer = QMessageBox.question(
                    self,
                    action.title,
                    f"Are you sure you want to {action.title.casefold()}?",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                if answer != QMessageBox.Yes:
                    return
            try:
                launch_system_action(action)
            except SystemActionError as exc:
                QMessageBox.warning(self, "System action failed", str(exc))
                return
            self.close()
            return
        if kind == "plugin":
            try:
                self.plugin_manager.activate(index.data(PLUGIN_ROLE))
            except Exception as exc:
                LOGGER.exception("Vanta provider activation failed")
                QMessageBox.warning(self, "Provider action failed", str(exc))
                return
            self.close()
            return

        application = index.data(APPLICATION_ROLE)
        if application is None:
            return
        try:
            self.launcher.launch(application)
        except LaunchError as exc:
            QMessageBox.warning(self, "Could not launch application", str(exc))
            return
        self.state.record_launch(application.desktop_id)
        self.close()

    def _launch_desktop_action(
        self,
        application: DesktopApplication,
        desktop_action: DesktopAction,
    ) -> None:
        try:
            self.launcher.launch_action(application, desktop_action)
        except LaunchError as exc:
            QMessageBox.warning(self, "Could not launch application action", str(exc))
            return
        self.state.record_launch(application.desktop_id)
        self.close()

    def _launch_index(self, index: QModelIndex) -> None:
        if index.isValid() and index.data(KIND_ROLE) in {
            "application",
            "calculation",
            "file",
            "clipboard",
            "system_action",
            "plugin",
        }:
            self._set_current_index(index)
            self._launch_selected()

    def _toggle_selected_favorite(self) -> None:
        application = self._selected_application()
        if application is None:
            return
        desktop_id = application.desktop_id
        self.state.toggle_favorite(desktop_id)
        self._update_results(self.search_input.text())
        self._select_application(desktop_id)

    def _context_menu(self, position) -> None:
        index = self.results.indexAt(position)
        if not index.isValid() or index.data(KIND_ROLE) != "application":
            return
        application = index.data(APPLICATION_ROLE)
        if application is None:
            return
        self._set_current_index(index)

        is_favorite = application.desktop_id in self.state.favorites
        action_text = "Remove from favorites" if is_favorite else "Add to favorites"
        menu = QMenu(self)
        favorite_action = menu.addAction(action_text)
        desktop_actions: dict[QAction, DesktopAction] = {}

        if application.actions:
            menu.addSeparator()
            actions_menu = menu.addMenu("Launch action")
            fallback = self.style().standardIcon(QStyle.SP_DesktopIcon)
            for desktop_action in application.actions:
                action = QAction(desktop_action.name, actions_menu)
                if desktop_action.icon:
                    action.setIcon(application_icon(desktop_action.icon, fallback))
                actions_menu.addAction(action)
                desktop_actions[action] = desktop_action

        selected_action = menu.exec_(self.results.viewport().mapToGlobal(position))
        if selected_action == favorite_action:
            self._toggle_selected_favorite()
        elif selected_action in desktop_actions:
            self._launch_desktop_action(application, desktop_actions[selected_action])

    def _escape(self) -> None:
        if self.search_input.text():
            self.search_input.clear()
            return
        self.close()

    def _open_custom_style(self) -> None:
        try:
            path = ensure_user_stylesheet()
        except OSError as exc:
            QMessageBox.warning(
                self,
                "Could not create style file",
                str(exc),
            )
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            QMessageBox.warning(
                self,
                "Could not open style file",
                f"Open this file manually:\n{path}",
            )

    def reload_style(self) -> None:
        self.setStyleSheet(load_stylesheet(palette=QApplication.palette()))

    def _update_clock(self) -> None:
        self.clock_label.setText(datetime.now().strftime("◷  %H:%M"))

    def _start_drag(self, event) -> None:
        window = self.windowHandle()
        if window is not None and window.startSystemMove():
            self._drag_position = None
            return
        self._drag_position = event.globalPos() - self.frameGeometry().topLeft()

    def eventFilter(self, watched, event) -> bool:
        if watched in self._drag_widgets:
            if event.type() == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
                self._start_drag(event)
                return True
            if (
                event.type() == QEvent.MouseMove
                and self._drag_position is not None
                and event.buttons() & Qt.LeftButton
            ):
                self.move(event.globalPos() - self._drag_position)
                return True
            if event.type() == QEvent.MouseButtonRelease:
                self._drag_position = None
                return True
        return super().eventFilter(watched, event)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._search_timer.stop()
        self._cancel_file_searches()
        for worker in tuple(self._file_workers):
            if worker.isRunning():
                worker.wait()
        if self.loader is not None and self.loader.isRunning():
            self.loader.wait()
        super().closeEvent(event)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.search_input.setFocus()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and event.pos().y() > 40:
            self._start_drag(event)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_position is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPos() - self._drag_position)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_position = None
        super().mouseReleaseEvent(event)
