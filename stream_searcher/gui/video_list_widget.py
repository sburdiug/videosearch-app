from __future__ import annotations

from collections.abc import Iterable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from stream_searcher.db.models import Video
from stream_searcher.gui.processing_page import ProcessingPage
from stream_searcher.settings import AVAILABLE_MODEL_SIZES, DEFAULT_MODEL_SIZE


class VideoListWidget(QWidget):
    add_video_clicked = Signal()
    delete_video_clicked = Signal()
    create_transcript_clicked = Signal()
    add_chat_clicked = Signal()
    selected_video_changed = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.video_table = QTableWidget(0, 7)
        self.video_table.setHorizontalHeaderLabels(
            ["ID", "Название", "Источник", "Длительность", "Статус", "Скачивание", "Путь"]
        )
        self.video_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.video_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.video_table.itemSelectionChanged.connect(self._emit_selection_change)
        self.video_table.horizontalHeader().setStretchLastSection(True)

        self.add_video_button = QPushButton("Добавить видео")
        self.delete_video_button = QPushButton("Удалить видео")
        self.transcript_button = QPushButton("Создать транскрипт")
        self.add_chat_button = QPushButton("Добавить чат")
        self.status_label = QLabel("")

        self.model_combo = QComboBox()
        for model_size in AVAILABLE_MODEL_SIZES:
            self.model_combo.addItem(model_size, model_size)
        default_index = self.model_combo.findData(DEFAULT_MODEL_SIZE)
        if default_index >= 0:
            self.model_combo.setCurrentIndex(default_index)

        controls_layout = QHBoxLayout()
        controls_layout.addWidget(self.add_video_button)
        controls_layout.addWidget(self.delete_video_button)
        controls_layout.addWidget(self.transcript_button)
        controls_layout.addWidget(self.add_chat_button)
        controls_layout.addWidget(QLabel("Модель Whisper:"))
        controls_layout.addWidget(self.model_combo)
        controls_layout.addStretch(1)

        self.processing_widget = ProcessingPage()

        root_layout = QVBoxLayout(self)
        root_layout.addLayout(controls_layout)
        root_layout.addWidget(self.video_table)
        root_layout.addWidget(self.processing_widget)
        root_layout.addWidget(self.status_label)

        self.add_video_button.clicked.connect(self.add_video_clicked.emit)
        self.delete_video_button.clicked.connect(self.delete_video_clicked.emit)
        self.transcript_button.clicked.connect(self.create_transcript_clicked.emit)
        self.add_chat_button.clicked.connect(self.add_chat_clicked.emit)

    def set_videos(self, videos: Iterable[Video]) -> None:
        video_list = list(videos)
        self.video_table.setRowCount(len(video_list))
        for row_index, video in enumerate(video_list):
            self.video_table.setItem(row_index, 0, QTableWidgetItem(str(video.id)))
            self.video_table.setItem(row_index, 1, QTableWidgetItem(video.title))
            self.video_table.setItem(
                row_index,
                2,
                QTableWidgetItem(video.source_type),
            )
            self.video_table.setItem(
                row_index,
                3,
                QTableWidgetItem(_format_duration(video.duration)),
            )
            self.video_table.setItem(row_index, 4, QTableWidgetItem(_human_status(video.status)))
            self.video_table.setItem(
                row_index,
                5,
                QTableWidgetItem(_human_download_status(video.download_status)),
            )
            self.video_table.setItem(row_index, 6, QTableWidgetItem(video.file_path))
        if video_list and self.video_table.currentRow() == -1:
            self.video_table.selectRow(0)

    def current_video_id(self) -> int | None:
        current_row = self.video_table.currentRow()
        if current_row < 0:
            return None
        item = self.video_table.item(current_row, 0)
        if item is None:
            return None
        try:
            return int(item.text())
        except ValueError:
            return None

    def selected_model_size(self) -> str:
        return str(self.model_combo.currentData())

    def set_selected_model_size(self, model_size: str) -> None:
        index = self.model_combo.findData(model_size)
        if index >= 0:
            self.model_combo.setCurrentIndex(index)

    def set_status_message(self, text: str) -> None:
        self.status_label.setText(text)

    def set_transcription_busy(self, busy: bool) -> None:
        self.transcript_button.setEnabled(not busy)
        self.model_combo.setEnabled(not busy)

    def _emit_selection_change(self) -> None:
        self.selected_video_changed.emit(self.current_video_id())


def _format_duration(duration_seconds: float | None) -> str:
    if duration_seconds is None:
        return "—"
    total = int(duration_seconds)
    hours, rem = divmod(total, 3600)
    minutes, seconds = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def _human_status(value: str) -> str:
    labels = {
        "metadata_loaded": "Метаданные загружены",
        "download_pending": "Ожидает скачивания",
        "downloading": "Скачивается",
        "downloaded": "Скачано",
        "audio_extracted": "Аудио извлечено",
        "transcribing": "Распознается речь",
        "transcribed": "Транскрипт готов",
        "chat_downloading": "Скачивается чат",
        "chat_imported": "Чат импортирован",
        "failed": "Ошибка",
        "added": "Добавлено",
        "ready": "Готово",
        "error": "Ошибка",
    }
    return labels.get(value, value or "—")


def _human_download_status(value: str | None) -> str:
    if not value:
        return "—"
    labels = {
        "pending": "Ожидает",
        "running": "Скачивается",
        "done": "Скачано",
        "failed": "Ошибка",
        "cancelled": "Отменено",
    }
    return labels.get(value, value)
