from PyQt5.QtCore import QModelIndex

from vanta.ui.main_window import MainWindow


class FakeResults:
    def __init__(self):
        self.selection_cleared = False
        self.current_index = QModelIndex()

    def clearSelection(self):
        self.selection_cleared = True

    def setCurrentIndex(self, index):
        self.current_index = index


class FakeWindow:
    def __init__(self):
        self.results = FakeResults()


def test_clear_selection_leaves_no_current_row():
    window = FakeWindow()

    MainWindow._clear_selection(window)

    assert window.results.selection_cleared
    assert not window.results.current_index.isValid()
