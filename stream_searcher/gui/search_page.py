from __future__ import annotations

from collections.abc import Iterable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from stream_searcher.db.models import SearchResult, Video

MODE_LABELS = {
    "speech": "Речь",
    "chat": "Чат",
    "both": "Оба",
}

SOURCE_LABELS = {
    "speech": "Речь",
    "chat": "Чат",
}


class SearchPage(QWidget):
    search_requested = Signal(str, str, object)
    open_result_requested = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._results: list[SearchResult] = []

        self.video_combo = QComboBox()
        self.video_combo.addItem("Все видео", None)

        self.mode_combo = QComboBox()
        for key, label in MODE_LABELS.items():
            self.mode_combo.addItem(label, key)

        self.query_input = QLineEdit()
        self.query_input.setPlaceholderText("Слово или фраза")
        self.search_button = QPushButton("Поиск")
        self.stats_label = QLabel("")

        self.result_table = QTableWidget(0, 8)
        self.result_table.setHorizontalHeaderLabels(
            ["Источник", "Видео", "Начало", "Конец", "Пользователь", "Текст", "ID видео", "Открыть"]
        )
        self.result_table.horizontalHeader().setStretchLastSection(True)
        self.result_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.result_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)

        controls = QHBoxLayout()
        controls.addWidget(QLabel("Видео:"))
        controls.addWidget(self.video_combo)
        controls.addWidget(QLabel("Режим:"))
        controls.addWidget(self.mode_combo)
        controls.addWidget(self.query_input, stretch=1)
        controls.addWidget(self.search_button)

        root = QVBoxLayout(self)
        root.addLayout(controls)
        root.addWidget(self.result_table)
        root.addWidget(self.stats_label)

        self.search_button.clicked.connect(self._emit_search_requested)
        self.query_input.returnPressed.connect(self._emit_search_requested)

    def set_video_options(self, videos: Iterable[Video]) -> None:
        current_id = self.video_combo.currentData()
        self.video_combo.clear()
        self.video_combo.addItem("Все видео", None)
        for video in videos:
            self.video_combo.addItem(f"{video.id}: {video.title}", video.id)

        idx = self.video_combo.findData(current_id)
        if idx >= 0:
            self.video_combo.setCurrentIndex(idx)

    def set_results(self, results: list[SearchResult]) -> None:
        self._results = results
        self.result_table.setRowCount(len(results))

        for row, result in enumerate(results):
            self.result_table.setItem(
                row,
                0,
                QTableWidgetItem(SOURCE_LABELS.get(result.source, result.source)),
            )
            self.result_table.setItem(row, 1, QTableWidgetItem(result.video_title))
            self.result_table.setItem(row, 2, QTableWidgetItem(_format_time(result.start_time)))
            self.result_table.setItem(row, 3, QTableWidgetItem(_format_time(result.end_time)))
            self.result_table.setItem(row, 4, QTableWidgetItem(result.username or "—"))
            self.result_table.setItem(row, 5, QTableWidgetItem(result.text))
            self.result_table.setItem(row, 6, QTableWidgetItem(str(result.video_id)))
            open_button = QPushButton("Открыть")
            open_button.clicked.connect(lambda _checked=False, row_index=row: self.open_result_requested.emit(row_index))
            self.result_table.setCellWidget(row, 7, open_button)

        self.result_table.resizeColumnsToContents()
        self.result_table.setColumnHidden(6, True)

    def set_stats_text(self, text: str) -> None:
        self.stats_label.setText(text)

    def selected_video_id(self) -> int | None:
        current = self.video_combo.currentData()
        return int(current) if current is not None else None

    def selected_mode(self) -> str:
        return str(self.mode_combo.currentData())

    def query(self) -> str:
        return self.query_input.text().strip()

    def result_at(self, row: int) -> SearchResult | None:
        if 0 <= row < len(self._results):
            return self._results[row]
        return None

    def _emit_search_requested(self) -> None:
        self.search_requested.emit(
            self.query(),
            self.selected_mode(),
            self.selected_video_id(),
        )


def _format_time(value: float) -> str:
    whole = max(0, int(value))
    hours, rem = divmod(whole, 3600)
    minutes, seconds = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

