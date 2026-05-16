from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
    QProgressBar,
)

from stream_searcher.core.external_import.models import ExternalMediaItem


class ExternalImportPage(QWidget):
    youtube_resolve_requested = Signal(str)
    youtube_search_requested = Signal(str)
    youtube_download_requested = Signal(int, str, str)

    twitch_resolve_requested = Signal(str)
    twitch_search_vods_requested = Signal(str)
    twitch_search_clips_requested = Signal(str)
    twitch_download_requested = Signal(int, str, str, bool)

    direct_check_requested = Signal(str)
    direct_download_requested = Signal(str, str, str)

    settings_save_requested = Signal(dict)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._youtube_items: list[ExternalMediaItem] = []
        self._twitch_items: list[ExternalMediaItem] = []

        tabs = QTabWidget()
        tabs.addTab(self._build_youtube_tab(), "YouTube")
        tabs.addTab(self._build_twitch_tab(), "Twitch")
        tabs.addTab(self._build_direct_tab(), "Direct URL")
        tabs.addTab(self._build_settings_tab(), "Настройки")

        self.status_label = QLabel("")
        self.operation_progress_bar = QProgressBar()
        self.operation_progress_bar.setRange(0, 100)
        self.operation_progress_bar.setValue(0)

        root = QVBoxLayout(self)
        root.addWidget(tabs)
        root.addWidget(self.status_label)
        root.addWidget(self.operation_progress_bar)

    def _build_youtube_tab(self) -> QWidget:
        page = QWidget()

        self.youtube_url_input = QLineEdit()
        self.youtube_url_input.setPlaceholderText("https://www.youtube.com/watch?v=...")
        self.youtube_url_resolve_button = QPushButton("Проверить ссылку")

        self.youtube_channel_input = QLineEdit()
        self.youtube_channel_input.setPlaceholderText("@channel, URL канала или название")
        self.youtube_channel_search_button = QPushButton("Найти видео")

        self.youtube_mode_combo = QComboBox()
        self.youtube_mode_combo.addItem("audio only", "audio")
        self.youtube_mode_combo.addItem("video", "video")

        self.youtube_quality_combo = QComboBox()
        self.youtube_quality_combo.addItem("360p", "360p")
        self.youtube_quality_combo.addItem("480p", "480p")
        self.youtube_quality_combo.addItem("low", "low")
        self.youtube_quality_combo.addItem("best", "best")

        self.youtube_table = QTableWidget(0, 5)
        self.youtube_table.setHorizontalHeaderLabels(["Название", "Дата", "Длительность", "Автор", "URL"])
        self.youtube_table.horizontalHeader().setStretchLastSection(True)
        self.youtube_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.youtube_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)

        self.youtube_download_button = QPushButton("Скачать выбранное")

        top = QGridLayout()
        top.addWidget(QLabel("YouTube URL:"), 0, 0)
        top.addWidget(self.youtube_url_input, 0, 1)
        top.addWidget(self.youtube_url_resolve_button, 0, 2)
        top.addWidget(QLabel("Канал/username:"), 1, 0)
        top.addWidget(self.youtube_channel_input, 1, 1)
        top.addWidget(self.youtube_channel_search_button, 1, 2)
        top.addWidget(QLabel("Режим:"), 2, 0)
        top.addWidget(self.youtube_mode_combo, 2, 1)
        top.addWidget(QLabel("Качество:"), 2, 2)
        top.addWidget(self.youtube_quality_combo, 2, 3)

        root = QVBoxLayout(page)
        root.addLayout(top)
        root.addWidget(self.youtube_table)
        root.addWidget(self.youtube_download_button)

        self.youtube_url_resolve_button.clicked.connect(self._emit_youtube_resolve)
        self.youtube_channel_search_button.clicked.connect(self._emit_youtube_search)
        self.youtube_download_button.clicked.connect(self._emit_youtube_download)
        return page

    def _build_twitch_tab(self) -> QWidget:
        page = QWidget()

        self.twitch_url_input = QLineEdit()
        self.twitch_url_input.setPlaceholderText("https://www.twitch.tv/videos/...")
        self.twitch_url_resolve_button = QPushButton("Проверить URL")

        self.twitch_username_input = QLineEdit()
        self.twitch_username_input.setPlaceholderText("username")
        self.twitch_search_vods_button = QPushButton("Найти VOD")
        self.twitch_search_clips_button = QPushButton("Найти clips")

        self.twitch_mode_combo = QComboBox()
        self.twitch_mode_combo.addItem("audio only", "audio")
        self.twitch_mode_combo.addItem("video", "video")
        self.twitch_mode_combo.addItem("audio + video", "audio_video")

        self.twitch_quality_combo = QComboBox()
        self.twitch_quality_combo.addItem("360p", "360p")
        self.twitch_quality_combo.addItem("480p", "480p")
        self.twitch_quality_combo.addItem("best", "best")

        self.twitch_chat_checkbox = QCheckBox("Скачать чат (только VOD)")
        self.twitch_chat_checkbox.setChecked(True)

        self.twitch_table = QTableWidget(0, 7)
        self.twitch_table.setHorizontalHeaderLabels(
            ["Тип", "Название", "Дата", "Длительность", "Просмотры", "Автор", "URL"]
        )
        self.twitch_table.horizontalHeader().setStretchLastSection(True)
        self.twitch_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.twitch_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)

        self.twitch_download_button = QPushButton("Скачать выбранное")

        top = QGridLayout()
        top.addWidget(QLabel("Twitch URL:"), 0, 0)
        top.addWidget(self.twitch_url_input, 0, 1)
        top.addWidget(self.twitch_url_resolve_button, 0, 2)
        top.addWidget(QLabel("Username:"), 1, 0)
        top.addWidget(self.twitch_username_input, 1, 1)
        top.addWidget(self.twitch_search_vods_button, 1, 2)
        top.addWidget(self.twitch_search_clips_button, 1, 3)
        top.addWidget(QLabel("Режим:"), 2, 0)
        top.addWidget(self.twitch_mode_combo, 2, 1)
        top.addWidget(QLabel("Качество:"), 2, 2)
        top.addWidget(self.twitch_quality_combo, 2, 3)
        top.addWidget(self.twitch_chat_checkbox, 3, 0, 1, 2)

        root = QVBoxLayout(page)
        root.addLayout(top)
        root.addWidget(self.twitch_table)
        root.addWidget(self.twitch_download_button)

        self.twitch_url_resolve_button.clicked.connect(self._emit_twitch_resolve)
        self.twitch_search_vods_button.clicked.connect(self._emit_twitch_search_vods)
        self.twitch_search_clips_button.clicked.connect(self._emit_twitch_search_clips)
        self.twitch_download_button.clicked.connect(self._emit_twitch_download)
        return page

    def _build_direct_tab(self) -> QWidget:
        page = QWidget()

        self.direct_url_input = QLineEdit()
        self.direct_url_input.setPlaceholderText("https://...")
        self.direct_check_button = QPushButton("Проверить")

        self.direct_mode_combo = QComboBox()
        self.direct_mode_combo.addItem("audio only", "audio")
        self.direct_mode_combo.addItem("video", "video")

        self.direct_quality_combo = QComboBox()
        self.direct_quality_combo.addItem("low", "low")
        self.direct_quality_combo.addItem("360p", "360p")
        self.direct_quality_combo.addItem("480p", "480p")
        self.direct_quality_combo.addItem("best", "best")

        self.direct_info_text = QTextEdit()
        self.direct_info_text.setReadOnly(True)
        self.direct_download_button = QPushButton("Скачать через yt-dlp")

        top = QHBoxLayout()
        top.addWidget(self.direct_url_input, stretch=1)
        top.addWidget(self.direct_check_button)

        mode = QHBoxLayout()
        mode.addWidget(QLabel("Режим:"))
        mode.addWidget(self.direct_mode_combo)
        mode.addWidget(QLabel("Качество:"))
        mode.addWidget(self.direct_quality_combo)
        mode.addStretch(1)

        root = QVBoxLayout(page)
        root.addLayout(top)
        root.addLayout(mode)
        root.addWidget(self.direct_info_text)
        root.addWidget(self.direct_download_button)

        self.direct_check_button.clicked.connect(self._emit_direct_check)
        self.direct_download_button.clicked.connect(self._emit_direct_download)
        return page

    def _build_settings_tab(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)

        self.settings_yt_dlp_path = QLineEdit()
        self.settings_twitch_downloader_path = QLineEdit()
        self.settings_ffmpeg_path = QLineEdit()
        self.settings_download_folder = QLineEdit()
        self.settings_default_quality = QComboBox()
        self.settings_default_quality.addItems(["360p", "480p", "low", "best"])
        self.settings_default_mode = QComboBox()
        self.settings_default_mode.addItems(["audio", "video"])
        self.settings_twitch_client_id = QLineEdit()
        self.settings_twitch_client_secret = QLineEdit()
        self.settings_youtube_api_key = QLineEdit()
        self.settings_whisper_model = QComboBox()
        self.settings_whisper_model.addItems(["tiny", "base", "small"])
        self.settings_whisper_device = QComboBox()
        self.settings_whisper_device.addItems(["auto", "cpu", "cuda"])
        self.settings_save_button = QPushButton("Сохранить настройки")

        form.addRow("yt-dlp path", self.settings_yt_dlp_path)
        form.addRow("TwitchDownloader path", self.settings_twitch_downloader_path)
        form.addRow("ffmpeg path", self.settings_ffmpeg_path)
        form.addRow("download folder", self.settings_download_folder)
        form.addRow("default quality", self.settings_default_quality)
        form.addRow("default mode", self.settings_default_mode)
        form.addRow("Twitch Client ID", self.settings_twitch_client_id)
        form.addRow("Twitch Client Secret", self.settings_twitch_client_secret)
        form.addRow("YouTube API key", self.settings_youtube_api_key)
        form.addRow("Whisper model", self.settings_whisper_model)
        form.addRow("Whisper device", self.settings_whisper_device)
        form.addRow(self.settings_save_button)

        self.settings_save_button.clicked.connect(self._emit_settings_save)
        return page

    def set_youtube_items(self, items: Sequence[ExternalMediaItem]) -> None:
        self._youtube_items = list(items)
        self.youtube_table.setRowCount(len(items))
        for row, item in enumerate(items):
            self.youtube_table.setItem(row, 0, QTableWidgetItem(item.title))
            self.youtube_table.setItem(row, 1, QTableWidgetItem(item.published_at or "—"))
            self.youtube_table.setItem(row, 2, QTableWidgetItem(_format_duration(item.duration)))
            self.youtube_table.setItem(row, 3, QTableWidgetItem(item.author or "—"))
            self.youtube_table.setItem(row, 4, QTableWidgetItem(item.url))
        self.youtube_table.resizeColumnsToContents()
        if items:
            self.youtube_table.selectRow(0)

    def set_twitch_items(self, items: Sequence[ExternalMediaItem]) -> None:
        self._twitch_items = list(items)
        self.twitch_table.setRowCount(len(items))
        for row, item in enumerate(items):
            item_type_label = "VOD" if item.item_type == "twitch_vod" else "Clip"
            self.twitch_table.setItem(row, 0, QTableWidgetItem(item_type_label))
            self.twitch_table.setItem(row, 1, QTableWidgetItem(item.title))
            self.twitch_table.setItem(row, 2, QTableWidgetItem(item.published_at or "—"))
            self.twitch_table.setItem(row, 3, QTableWidgetItem(_format_duration(item.duration)))
            self.twitch_table.setItem(row, 4, QTableWidgetItem(str(item.view_count or 0)))
            self.twitch_table.setItem(row, 5, QTableWidgetItem(item.author or "—"))
            self.twitch_table.setItem(row, 6, QTableWidgetItem(item.url))
        self.twitch_table.resizeColumnsToContents()
        if items:
            self.twitch_table.selectRow(0)

    def youtube_item_at(self, row: int) -> ExternalMediaItem | None:
        if 0 <= row < len(self._youtube_items):
            return self._youtube_items[row]
        return None

    def twitch_item_at(self, row: int) -> ExternalMediaItem | None:
        if 0 <= row < len(self._twitch_items):
            return self._twitch_items[row]
        return None

    def set_direct_info(self, text: str) -> None:
        self.direct_info_text.setPlainText(text)

    def set_status(self, text: str) -> None:
        self.status_label.setText(text)

    def set_operation_waiting(self, text: str) -> None:
        self.status_label.setText(text)
        self.operation_progress_bar.setRange(0, 0)

    def set_operation_progress(self, progress: int, text: str | None = None) -> None:
        self.operation_progress_bar.setRange(0, 100)
        self.operation_progress_bar.setValue(max(0, min(100, progress)))
        if text:
            self.status_label.setText(text)

    def set_operation_done(self, text: str) -> None:
        self.operation_progress_bar.setRange(0, 100)
        self.operation_progress_bar.setValue(100)
        self.status_label.setText(text)

    def set_operation_reset(self) -> None:
        self.operation_progress_bar.setRange(0, 100)
        self.operation_progress_bar.setValue(0)

    def set_download_busy(self, busy: bool) -> None:
        self.youtube_download_button.setEnabled(not busy)
        self.twitch_download_button.setEnabled(not busy)
        self.direct_download_button.setEnabled(not busy)
        self.youtube_mode_combo.setEnabled(not busy)
        self.youtube_quality_combo.setEnabled(not busy)
        self.twitch_mode_combo.setEnabled(not busy)
        self.twitch_quality_combo.setEnabled(not busy)
        self.twitch_chat_checkbox.setEnabled(not busy)
        self.direct_mode_combo.setEnabled(not busy)
        self.direct_quality_combo.setEnabled(not busy)

    def set_search_busy(self, busy: bool) -> None:
        self.youtube_url_resolve_button.setEnabled(not busy)
        self.youtube_channel_search_button.setEnabled(not busy)
        self.twitch_url_resolve_button.setEnabled(not busy)
        self.twitch_search_vods_button.setEnabled(not busy)
        self.twitch_search_clips_button.setEnabled(not busy)
        self.direct_check_button.setEnabled(not busy)

    def set_settings(self, data: dict[str, str]) -> None:
        self.settings_yt_dlp_path.setText(data.get("yt_dlp_path", "yt-dlp"))
        self.settings_twitch_downloader_path.setText(data.get("twitch_downloader_path", "TwitchDownloaderCLI"))
        self.settings_ffmpeg_path.setText(data.get("ffmpeg_path", "ffmpeg"))
        self.settings_download_folder.setText(data.get("download_folder", ""))

        _set_combo_by_data(self.settings_default_quality, data.get("default_download_quality", "360p"))
        _set_combo_by_data(self.settings_default_mode, data.get("default_download_mode", "audio"))
        self.settings_twitch_client_id.setText(data.get("twitch_client_id", ""))
        self.settings_twitch_client_secret.setText(data.get("twitch_client_secret", ""))
        self.settings_youtube_api_key.setText(data.get("youtube_api_key", ""))
        _set_combo_by_data(self.settings_whisper_model, data.get("whisper_model", "base"))
        _set_combo_by_data(self.settings_whisper_device, data.get("whisper_device", "auto"))

    def _emit_youtube_resolve(self) -> None:
        url = self.youtube_url_input.text().strip()
        if url:
            self.youtube_resolve_requested.emit(url)

    def _emit_youtube_search(self) -> None:
        value = self.youtube_channel_input.text().strip()
        if value:
            self.youtube_search_requested.emit(value)

    def _emit_youtube_download(self) -> None:
        row = self.youtube_table.currentRow()
        if row < 0:
            return
        self.youtube_download_requested.emit(
            row,
            str(self.youtube_mode_combo.currentData()),
            str(self.youtube_quality_combo.currentData()),
        )

    def _emit_twitch_resolve(self) -> None:
        url = self.twitch_url_input.text().strip()
        if url:
            self.twitch_resolve_requested.emit(url)

    def _emit_twitch_search_vods(self) -> None:
        username = self.twitch_username_input.text().strip()
        if username:
            self.twitch_search_vods_requested.emit(username)

    def _emit_twitch_search_clips(self) -> None:
        username = self.twitch_username_input.text().strip()
        if username:
            self.twitch_search_clips_requested.emit(username)

    def _emit_twitch_download(self) -> None:
        row = self.twitch_table.currentRow()
        if row < 0:
            return
        self.twitch_download_requested.emit(
            row,
            str(self.twitch_mode_combo.currentData()),
            str(self.twitch_quality_combo.currentData()),
            self.twitch_chat_checkbox.isChecked(),
        )

    def _emit_direct_check(self) -> None:
        url = self.direct_url_input.text().strip()
        if url:
            self.direct_check_requested.emit(url)

    def _emit_direct_download(self) -> None:
        url = self.direct_url_input.text().strip()
        if not url:
            return
        self.direct_download_requested.emit(
            url,
            str(self.direct_mode_combo.currentData()),
            str(self.direct_quality_combo.currentData()),
        )

    def _emit_settings_save(self) -> None:
        payload = {
            "yt_dlp_path": self.settings_yt_dlp_path.text().strip(),
            "twitch_downloader_path": self.settings_twitch_downloader_path.text().strip(),
            "ffmpeg_path": self.settings_ffmpeg_path.text().strip(),
            "download_folder": self.settings_download_folder.text().strip(),
            "default_download_quality": self.settings_default_quality.currentText().strip(),
            "default_download_mode": self.settings_default_mode.currentText().strip(),
            "twitch_client_id": self.settings_twitch_client_id.text().strip(),
            "twitch_client_secret": self.settings_twitch_client_secret.text().strip(),
            "youtube_api_key": self.settings_youtube_api_key.text().strip(),
            "whisper_model": self.settings_whisper_model.currentText().strip(),
            "whisper_device": self.settings_whisper_device.currentText().strip(),
        }
        self.settings_save_requested.emit(payload)


def _set_combo_by_data(combo: QComboBox, value: str) -> None:
    idx = combo.findText(value)
    if idx >= 0:
        combo.setCurrentIndex(idx)


def _format_duration(value: float | None) -> str:
    if value is None:
        return "—"
    total = max(0, int(value))
    hours, rem = divmod(total, 3600)
    minutes, seconds = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
