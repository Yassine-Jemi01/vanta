from __future__ import annotations

from PyQt5.QtCore import QSize, Qt
from PyQt5.QtGui import QFont, QPainter, QPalette
from PyQt5.QtWidgets import (
    QApplication,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
)

KIND_ROLE = Qt.UserRole + 1
APPLICATION_ROLE = Qt.UserRole + 2
CALCULATION_ROLE = Qt.UserRole + 3
FILE_ROLE = Qt.UserRole + 4
CLIPBOARD_ROLE = Qt.UserRole + 5
ACTION_ROLE = Qt.UserRole + 6
PLUGIN_ROLE = Qt.UserRole + 7


class LauncherDelegate(QStyledItemDelegate):
    ROW_HEIGHT = 42
    HEADER_HEIGHT = 28
    HINT_HEIGHT = 34

    def sizeHint(self, option, index) -> QSize:
        kind = index.data(KIND_ROLE)
        if kind == "header":
            return QSize(option.rect.width(), self.HEADER_HEIGHT)
        if kind == "hint":
            return QSize(option.rect.width(), self.HINT_HEIGHT)
        return QSize(option.rect.width(), self.ROW_HEIGHT)

    def paint(self, painter: QPainter, option, index) -> None:
        kind = index.data(KIND_ROLE)

        if kind == "header":
            painter.save()
            font = QFont(option.font)
            font.setPointSizeF(9)
            font.setWeight(QFont.DemiBold)
            painter.setFont(font)
            painter.setPen(option.palette.color(QPalette.PlaceholderText))
            rect = option.rect.adjusted(7, 2, -7, 0)
            painter.drawText(
                rect,
                Qt.AlignVCenter | Qt.AlignLeft,
                index.data(Qt.DisplayRole),
            )
            painter.restore()
            return

        if kind == "hint":
            painter.save()
            font = QFont(option.font)
            font.setPointSizeF(10)
            painter.setFont(font)
            painter.setPen(option.palette.color(QPalette.PlaceholderText))
            rect = option.rect.adjusted(10, 0, -10, 0)
            painter.drawText(
                rect,
                Qt.AlignVCenter | Qt.AlignLeft,
                index.data(Qt.DisplayRole),
            )
            painter.restore()
            return

        painter.save()
        panel_option = QStyleOptionViewItem(option)
        self.initStyleOption(panel_option, index)
        style = panel_option.widget.style() if panel_option.widget else QApplication.style()
        style.drawPrimitive(
            QStyle.PE_PanelItemViewItem,
            panel_option,
            painter,
            panel_option.widget,
        )
        selected = bool(option.state & QStyle.State_Selected)
        rect = option.rect.adjusted(2, 1, -2, -1)

        icon = index.data(Qt.DecorationRole)
        icon_rect = rect.adjusted(11, 0, 0, 0)
        icon_rect.setWidth(24)
        icon_rect.setHeight(24)
        icon_rect.moveTop(rect.center().y() - 12)

        if icon is not None and not icon.isNull():
            icon.paint(painter, icon_rect, Qt.AlignCenter)

        application = index.data(APPLICATION_ROLE)
        meta = application.generic_name.strip() if application is not None else ""

        name_rect = rect.adjusted(48, 0, -112 if meta else -14, 0)
        painter.setFont(option.font)
        painter.setPen(
            option.palette.color(QPalette.HighlightedText if selected else QPalette.Text)
        )
        painter.drawText(
            name_rect,
            Qt.AlignVCenter | Qt.AlignLeft,
            index.data(Qt.DisplayRole) or "",
        )

        if meta:
            meta_font = QFont(option.font)
            meta_font.setPointSizeF(max(8.5, option.font.pointSizeF() - 1))
            painter.setFont(meta_font)
            painter.setPen(
                option.palette.color(
                    QPalette.HighlightedText if selected else QPalette.PlaceholderText
                )
            )
            painter.drawText(
                rect.adjusted(0, 0, -14, 0),
                Qt.AlignVCenter | Qt.AlignRight,
                meta,
            )

        painter.restore()
