from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QMainWindow,
    QMessageBox,
    QTabWidget,
)

from stream_searcher.core.audio_extractor import AudioExtractionError, AudioExtractor
from stream_searcher.core.chat_parser import ChatParseError, parse_chat_file
from stream_searcher.core.search_service import SearchService
from stream_searcher.core.transcriber import Transcriber, TranscriptionError
from stream_searcher.core.video_launcher import open_video_at
from stream_searcher.db.database import Database
from stream_searcher.db.repositories import ChatRepository, TranscriptRepository, VideoRepository
from stream_searcher.gui.search_page import SearchPage
from stream_searcher.gui.video_list_widget import VideoListWidget
from stream_searcher.settings import SUPPORTED_CHAT_EXTENSIONS, SUPPORTED_VIDEO_EXTENSIONS


class MainWindow(QMainWindow):
    def __init__(self, db: Database, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Stream Searcher MVP")
        self.resize(1320, 780)

        self.db = db
        self.video_repo = VideoRepository(db)
        self.transcript_repo = TranscriptRepository(db)
        self.chat_repo = ChatRepository(db)
        self.search_service = SearchService(db)
        self.audio_extractor = AudioExtractor()
        self.transcriber = Transcriber()

        self.video_page = VideoListWidget()
        self.search_page = SearchPage()
        self.tabs = QTabWidget()
        self.tabs.addTab(self.video_page, "Видео")
        self.tabs.addTab(self.search_page, "Поиск")
        self.setCentralWidget(self.tabs)
        self.statusBar().showMessage("Готово")

        self.video_page.add_video_clicked.connect(self.on_add_video)
        self.video_page.create_transcript_clicked.connect(self.on_create_transcript)
        self.video_page.add_chat_clicked.connect(self.on_add_chat)
        self.search_page.search_requested.connect(self.on_search)
        self.search_page.open_result_requested.connect(self.on_open_result)

        self.refresh_videos()

    def refresh_videos(self) -> None:
        videos = self.video_repo.list_videos()
        self.video_page.set_videos(videos)
        self.search_page.set_video_options(videos)

    def on_add_video(self) -> None:
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите видео",
            "",
            "Видео (*.mp4 *.mkv *.webm *.mov)",
        )
        if not selected:
            return

        video_path = Path(selected)
        if video_path.suffix.lower() not in SUPPORTED_VIDEO_EXTENSIONS:
            QMessageBox.warning(self, "Ошибка", "Неподдерживаемый формат видео")
            return

        duration = self.audio_extractor.get_duration(video_path)
        video = self.video_repo.add_video(
            title=video_path.stem,
            file_path=str(video_path.resolve()),
            duration=duration,
        )
        self.video_page.set_status_message(f"Видео #{video.id} добавлено")
        self.statusBar().showMessage(f"Добавлено видео: {video.title}", 3000)
        self.refresh_videos()

    def on_create_transcript(self) -> None:
        video_id = self.video_page.current_video_id()
        if video_id is None:
            QMessageBox.information(self, "Внимание", "Сначала выберите видео")
            return

        video = self.video_repo.get_video(video_id)
        if video is None:
            QMessageBox.warning(self, "Ошибка", "Видео не найдено в базе")
            return

        if self.transcript_repo.has_segments(video_id):
            self.video_page.set_status_message("Транскрипт уже существует, повторная обработка не нужна")
            return

        model_size = self.video_page.selected_model_size()
        self.transcriber.set_model_size(model_size)

        try:
            self.video_repo.update_status(video.id, "extracting_audio")
            self.video_page.processing_widget.set_state(
                video_title=video.title,
                stage="Извлечение аудио",
                progress=20,
            )
            QApplication.processEvents()

            audio_path = self.audio_extractor.extract(Path(video.file_path), video.id)
            self.video_repo.set_audio_path(video.id, str(audio_path))

            self.video_repo.update_status(video.id, "transcribing")
            self.video_page.processing_widget.set_state(
                video_title=video.title,
                stage=f"Распознавание речи ({model_size})",
                progress=50,
            )
            QApplication.processEvents()

            chunks = self.transcriber.transcribe(audio_path)

            self.video_page.processing_widget.set_state(
                video_title=video.title,
                stage="Сохранение результата",
                progress=80,
            )
            QApplication.processEvents()

            self.transcript_repo.replace_segments(
                video.id,
                [(chunk.start_time, chunk.end_time, chunk.text) for chunk in chunks],
            )
            self.video_repo.update_status(video.id, "ready")
            self.video_page.processing_widget.set_state(
                video_title=video.title,
                stage="Готово",
                progress=100,
            )
            self.video_page.set_status_message(f"Сегментов сохранено: {len(chunks)}")
            self.statusBar().showMessage("Транскрипт создан", 5000)
        except (AudioExtractionError, TranscriptionError, OSError) as exc:
            self.video_repo.update_status(video.id, "error")
            self.video_page.processing_widget.set_state(
                video_title=video.title,
                stage="Ошибка",
                progress=0,
                error=str(exc),
            )
            QMessageBox.critical(self, "Ошибка обработки", str(exc))
        finally:
            self.refresh_videos()

    def on_add_chat(self) -> None:
        video_id = self.video_page.current_video_id()
        if video_id is None:
            QMessageBox.information(self, "Внимание", "Сначала выберите видео")
            return

        video = self.video_repo.get_video(video_id)
        if video is None:
            QMessageBox.warning(self, "Ошибка", "Видео не найдено в базе")
            return

        selected, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите файл чата",
            "",
            "Чат (*.json *.txt)",
        )
        if not selected:
            return

        chat_path = Path(selected)
        if chat_path.suffix.lower() not in SUPPORTED_CHAT_EXTENSIONS:
            QMessageBox.warning(self, "Ошибка", "Неподдерживаемый формат чата")
            return

        try:
            parsed = parse_chat_file(chat_path)
        except ChatParseError as exc:
            QMessageBox.warning(self, "Ошибка чата", str(exc))
            return

        saved = self.chat_repo.replace_messages(
            video.id,
            [(m.time_offset, m.username, m.message) for m in parsed],
        )
        self.video_page.set_status_message(f"Импортировано сообщений чата: {saved}")
        self.statusBar().showMessage(f"Чат добавлен к видео {video.title}", 4000)

    def on_search(self, query: str, mode: str, video_id: object) -> None:
        query = query.strip()
        numeric_video_id = int(video_id) if video_id is not None else None
        if not query:
            self.search_page.set_results([])
            self.search_page.set_stats_text("")
            return

        results = self.search_service.search(query=query, mode=mode, video_id=numeric_video_id)
        self.search_page.set_results(results)

        stats_text = f"Найдено: {len(results)}"
        if mode in ("chat", "both"):
            stats = self.search_service.chat_stats(query=query, video_id=numeric_video_id)
            stats_text = f"{stats_text} | Чат: {stats.total_messages}"
            if stats.peak_minute_start is not None:
                start = _format_seconds(stats.peak_minute_start)
                end = _format_seconds(stats.peak_minute_start + 60)
                stats_text = f"{stats_text} | Пик: {start}–{end} ({stats.peak_minute_count})"

        self.search_page.set_stats_text(stats_text)
        self.statusBar().showMessage(f"Поиск завершен: {len(results)} результатов", 3000)

    def on_open_result(self, row: int) -> None:
        result = self.search_page.result_at(row)
        if result is None:
            return

        video = self.video_repo.get_video(result.video_id)
        if video is None:
            QMessageBox.warning(self, "Ошибка", "Видео для результата не найдено")
            return

        launch = open_video_at(Path(video.file_path), result.start_time)
        self.statusBar().showMessage(launch.message, 5000)
        if not launch.success:
            QMessageBox.warning(self, "Открытие видео", launch.message)


def _format_seconds(seconds: int) -> str:
    hours, rem = divmod(max(0, int(seconds)), 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"

