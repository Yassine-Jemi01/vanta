from PyQt5.QtCore import QModelIndex

from vanta.ui.delegate import KIND_ROLE
from vanta.ui.main_window import MainWindow


class FakeIndex:
    def __init__(self, row: int, kind: str):
        self._row = row
        self._kind = kind

    def data(self, role):
        if role == KIND_ROLE:
            return self._kind
        return None

    def isValid(self):
        return True

    def row(self):
        return self._row


class FakeSelectionModel:
    def __init__(self):
        self.selected = None

    def select(self, index, flags):
        self.selected = index


class FakeResults:
    def __init__(self):
        self.selection_cleared = False
        self.current_index = QModelIndex()
        self.selection_model = FakeSelectionModel()
        self.scrolled = []

    def clearSelection(self):
        self.selection_cleared = True

    def setCurrentIndex(self, index):
        self.current_index = index

    def selectionModel(self):
        return self.selection_model

    def scrollTo(self, index):
        self.scrolled.append(index)


class FakeModel:
    def __init__(self, kinds):
        self.kinds = kinds

    def rowCount(self):
        return len(self.kinds)

    def index(self, row, column):
        return FakeIndex(row, self.kinds[row])


class FakeWindow:
    ACTIONABLE_KINDS = MainWindow.ACTIONABLE_KINDS
    _first_actionable_index = MainWindow._first_actionable_index
    _set_current_index = MainWindow._set_current_index

    def __init__(self, kinds):
        self.results = FakeResults()
        self.model = FakeModel(kinds)


def test_first_actionable_result_is_selected_automatically():
    window = FakeWindow(["header", "hint", "application", "clipboard"])

    MainWindow._select_first_actionable(window)

    assert window.results.current_index.row() == 2
    assert window.results.selection_model.selected is window.results.current_index
    assert window.results.scrolled == [window.results.current_index]
    assert not window.results.selection_cleared


def test_header_only_results_leave_no_selection():
    window = FakeWindow(["header", "hint"])

    MainWindow._select_first_actionable(window)

    assert window.results.selection_cleared
    assert not window.results.current_index.isValid()
