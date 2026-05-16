from __future__ import annotations

from PySide6.QtWidgets import QFormLayout, QLabel, QProgressBar, QWidget


class ProcessingPage(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.video_label = QLabel("—")
        self.stage_label = QLabel("Ожидание")
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: #cc3333;")

        layout = QFormLayout(self)
        layout.addRow("Видео:", self.video_label)
        layout.addRow("Этап:", self.stage_label)
        layout.addRow("Прогресс:", self.progress_bar)
        layout.addRow("Ошибка:", self.error_label)

    def set_state(
        self,
        video_title: str,
        stage: str,
        progress: int,
        error: str = "",
    ) -> None:
        self.video_label.setText(video_title or "—")
        self.stage_label.setText(stage or "Ожидание")
        self.progress_bar.setValue(max(0, min(100, progress)))
        self.error_label.setText(error)

