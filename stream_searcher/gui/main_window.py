from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from PySide6.QtCore import QThreadPool
from PySide6.QtWidgets import (
    QFileDialog,
    QMainWindow,
    QMessageBox,
    QTabWidget,
)

from stream_searcher.core.app_settings import SettingsStore
from stream_searcher.core.audio_extractor import AudioExtractionError, AudioExtractor
from stream_searcher.core.chat_parser import ChatParseError, parse_chat_file
from stream_searcher.core.external_import.download_service import ExternalDownloadService
from stream_searcher.core.external_import.models import DownloadOptions, DownloadedMedia, ExternalMediaItem
from stream_searcher.core.external_import.twitch_chat_parser import (
    TwitchChatParseError,
    parse_twitch_chat_json,
)
from stream_searcher.core.external_import.twitch_downloader_runner import (
    TwitchDownloaderError,
    TwitchDownloaderRunner,
)
from stream_searcher.core.external_import.twitch_search_service import (
    TwitchApiError,
    TwitchSearchService,
)
from stream_searcher.core.external_import.twitch_url_service import TwitchUrlService
from stream_searcher.core.external_import.yt_dlp_runner import YtDlpError, YtDlpRunner
from stream_searcher.core.external_import.youtube_service import YouTubeService
from stream_searcher.core.search_service import SearchService
from stream_searcher.core.transcriber import Transcriber, TranscriptionError
from stream_searcher.core.video_launcher import open_video_at
from stream_searcher.db.database import Database
from stream_searcher.db.models import Video
from stream_searcher.db.repositories import (
    ChatRepository,
    DownloadRepository,
    TranscriptRepository,
    VideoRepository,
    utc_now_iso,
)
from stream_searcher.gui.background_worker import BackgroundWorker
from stream_searcher.gui.external_import_page import ExternalImportPage
from stream_searcher.gui.search_page import SearchPage
from stream_searcher.gui.video_list_widget import VideoListWidget
from stream_searcher.settings import (
    DOWNLOADS_DIR,
    SUPPORTED_CHAT_EXTENSIONS,
    SUPPORTED_VIDEO_EXTENSIONS,
)


class MainWindow(QMainWindow):
    def __init__(self, db: Database, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Stream Searcher v1.2")
        self.resize(1440, 860)

        self.db = db
        self.video_repo = VideoRepository(db)
        self.transcript_repo = TranscriptRepository(db)
        self.chat_repo = ChatRepository(db)
        self.download_repo = DownloadRepository(db)
        self.search_service = SearchService(db)

        self.settings_store = SettingsStore()
        self.app_settings = self.settings_store.load()

        self.audio_extractor = AudioExtractor(ffmpeg_bin=self.app_settings.ffmpeg_path)

        self.yt_dlp: YtDlpRunner | None = None
        self.twitch_runner: TwitchDownloaderRunner | None = None
        self.youtube_service: YouTubeService | None = None
        self.twitch_url_service: TwitchUrlService | None = None
        self.twitch_search_service: TwitchSearchService | None = None
        self.external_download_service: ExternalDownloadService | None = None
        self._rebuild_external_services()
        self.thread_pool = QThreadPool.globalInstance()
        self._active_workers: set[BackgroundWorker] = set()
        self._transcription_running = False
        self._download_tasks_running = 0
        self._search_tasks_running = 0

        self.video_page = VideoListWidget()
        self.search_page = SearchPage()
        self.external_import_page = ExternalImportPage()
        self.video_page.set_selected_model_size(self.app_settings.whisper_model)

        self.tabs = QTabWidget()
        self.tabs.addTab(self.video_page, "Видео")
        self.tabs.addTab(self.search_page, "Поиск")
        self.tabs.addTab(self.external_import_page, "External Import")
        self.setCentralWidget(self.tabs)
        self.statusBar().showMessage("Готово")

        self.video_page.add_video_clicked.connect(self.on_add_video)
        self.video_page.delete_video_clicked.connect(self.on_delete_video)
        self.video_page.create_transcript_clicked.connect(self.on_create_transcript)
        self.video_page.add_chat_clicked.connect(self.on_add_chat)
        self.search_page.search_requested.connect(self.on_search)
        self.search_page.open_result_requested.connect(self.on_open_result)

        self.external_import_page.youtube_resolve_requested.connect(self.on_youtube_resolve_url)
        self.external_import_page.youtube_search_requested.connect(self.on_youtube_search_channel)
        self.external_import_page.youtube_download_requested.connect(self.on_youtube_download)
        self.external_import_page.twitch_resolve_requested.connect(self.on_twitch_resolve_url)
        self.external_import_page.twitch_search_vods_requested.connect(self.on_twitch_search_vods)
        self.external_import_page.twitch_search_clips_requested.connect(self.on_twitch_search_clips)
        self.external_import_page.twitch_download_requested.connect(self.on_twitch_download)
        self.external_import_page.direct_check_requested.connect(self.on_direct_check)
        self.external_import_page.direct_download_requested.connect(self.on_direct_download)
        self.external_import_page.settings_save_requested.connect(self.on_save_settings)

        self.external_import_page.set_settings(asdict(self.app_settings))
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
            source_type="local",
            status="metadata_loaded",
            download_status="done",
            downloaded_at=utc_now_iso(),
        )
        self.video_page.set_status_message(f"Видео #{video.id} добавлено")
        self.statusBar().showMessage(f"Добавлено видео: {video.title}", 3000)
        self.refresh_videos()

    def on_delete_video(self) -> None:
        video_id = self.video_page.current_video_id()
        if video_id is None:
            QMessageBox.information(self, "Удаление", "Сначала выберите видео")
            return

        video = self.video_repo.get_video(video_id)
        if video is None:
            QMessageBox.warning(self, "Удаление", "Видео не найдено в базе")
            return

        choice = self._ask_delete_mode(video)
        if choice == "cancel":
            return

        deleted_files = 0
        if choice == "disk":
            deleted_files = self._delete_video_files(video)

        self.video_repo.delete_video(video.id)
        self.refresh_videos()
        if choice == "disk":
            self.video_page.set_status_message(f"Видео удалено из базы и удалено файлов: {deleted_files}")
            self.statusBar().showMessage("Видео и связанные файлы удалены", 5000)
        else:
            self.video_page.set_status_message("Видео удалено из базы")
            self.statusBar().showMessage("Видео удалено из списка", 5000)

    def on_create_transcript(self) -> None:
        if self._transcription_running:
            QMessageBox.information(self, "Внимание", "Транскрипция уже выполняется")
            return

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
        self._transcription_running = True
        self.video_page.set_transcription_busy(True)
        self.video_page.processing_widget.set_state(
            video_title=video.title,
            stage="Подготовка к транскрипции",
            progress=5,
        )
        self.statusBar().showMessage("Запущена транскрипция в фоне", 3000)

        worker = BackgroundWorker(
            self._run_transcription_task,
            video_id=video.id,
            model_size=model_size,
            whisper_device=self.app_settings.whisper_device,
            ffmpeg_path=self.app_settings.ffmpeg_path or "ffmpeg",
        )
        self._start_worker(
            worker,
            on_progress=self._on_transcription_progress,
            on_result=self._on_transcription_result,
            on_error=lambda message: self._on_transcription_error(video.id, message),
            on_finished=self._on_transcription_finished,
        )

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
            [(m.time_offset, m.username, m.message, None) for m in parsed],
        )
        self.video_repo.update_status(video.id, "chat_imported")
        self.video_page.set_status_message(f"Импортировано сообщений чата: {saved}")
        self.statusBar().showMessage(f"Чат добавлен к видео {video.title}", 4000)
        self.refresh_videos()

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

    def on_youtube_resolve_url(self, url: str) -> None:
        if not self.youtube_service:
            self._show_external_error("yt-dlp сервис не инициализирован")
            return
        try:
            item = self.youtube_service.resolve_video(url)
        except (YtDlpError, OSError) as exc:
            self._show_external_error(str(exc))
            return
        self.external_import_page.set_youtube_items([item])
        self.external_import_page.set_status("YouTube metadata_loaded")

    def on_youtube_search_channel(self, query: str) -> None:
        self._set_search_busy(True)
        self.external_import_page.set_operation_waiting("Ожидайте, идет поиск YouTube видео...")
        worker = BackgroundWorker(
            self._run_youtube_search_task,
            query=query,
        )
        self._start_worker(
            worker,
            on_result=self._on_external_search_result,
            on_error=self._on_external_search_error,
            on_finished=self._on_external_search_finished,
        )

    def on_youtube_download(self, row: int, mode: str, quality: str) -> None:
        item = self.external_import_page.youtube_item_at(row)
        if item is None:
            return
        options = DownloadOptions(mode=mode, quality=quality, download_chat=False)
        self._download_external_item(item=item, options=options, download_type=mode)

    def on_twitch_resolve_url(self, url: str) -> None:
        if not self.twitch_url_service:
            self._show_external_error("yt-dlp сервис не инициализирован")
            return
        try:
            item = self.twitch_url_service.resolve_url(url)
        except (YtDlpError, OSError) as exc:
            self._show_external_error(str(exc))
            return
        self.external_import_page.set_twitch_items([item])
        self.external_import_page.set_status("Twitch metadata_loaded")

    def on_twitch_search_vods(self, username: str) -> None:
        if not self._has_twitch_credentials():
            self._show_external_error("Для Twitch username поиска нужны Twitch Client ID и Client Secret")
            return
        self._set_search_busy(True)
        self.external_import_page.set_operation_waiting("Ожидайте, идет поиск Twitch VOD...")
        worker = BackgroundWorker(
            self._run_twitch_search_task,
            username=username,
            mode="vods",
        )
        self._start_worker(
            worker,
            on_result=self._on_external_search_result,
            on_error=self._on_external_search_error,
            on_finished=self._on_external_search_finished,
        )

    def on_twitch_search_clips(self, username: str) -> None:
        if not self._has_twitch_credentials():
            self._show_external_error("Для Twitch username поиска нужны Twitch Client ID и Client Secret")
            return
        self._set_search_busy(True)
        self.external_import_page.set_operation_waiting("Ожидайте, идет поиск Twitch clips...")
        worker = BackgroundWorker(
            self._run_twitch_search_task,
            username=username,
            mode="clips",
        )
        self._start_worker(
            worker,
            on_result=self._on_external_search_result,
            on_error=self._on_external_search_error,
            on_finished=self._on_external_search_finished,
        )

    def on_twitch_download(self, row: int, mode: str, quality: str, download_chat: bool) -> None:
        item = self.external_import_page.twitch_item_at(row)
        if item is None:
            return
        if mode == "audio_video" and item.item_type != "twitch_vod":
            QMessageBox.warning(
                self,
                "Twitch download",
                "Пакет audio+video доступен только для Twitch VOD",
            )
            return
        options = DownloadOptions(mode=mode, quality=quality, download_chat=download_chat)
        self._download_external_item(item=item, options=options, download_type=mode)

    def on_direct_check(self, url: str) -> None:
        if not self.yt_dlp:
            self._show_external_error("yt-dlp сервис не инициализирован")
            return
        try:
            payload = self.yt_dlp.get_info(url)
        except (YtDlpError, OSError) as exc:
            self._show_external_error(str(exc))
            return

        info_text = (
            f"Title: {payload.get('title', '—')}\n"
            f"Uploader: {payload.get('uploader') or payload.get('channel') or '—'}\n"
            f"Duration: {_format_seconds(int(float(payload.get('duration') or 0)))}\n"
            f"URL: {payload.get('webpage_url') or url}"
        )
        self.external_import_page.set_direct_info(info_text)
        self.external_import_page.set_status("Direct URL metadata_loaded")

    def on_direct_download(self, url: str, mode: str, quality: str) -> None:
        if not self.external_download_service:
            self._show_external_error("Download service не инициализирован")
            return
        download = self.download_repo.create(
            source_url=url,
            download_type="audio" if mode == "audio" else "video",
            quality=quality,
        )
        self.download_repo.update_status(download.id, "running", progress=0.05)
        self.external_import_page.set_operation_waiting("Скачивание (direct URL) запущено в фоне...")
        self._set_download_busy(True)

        worker = BackgroundWorker(
            self._run_direct_download_task,
            download_id=download.id,
            url=url,
            mode=mode,
            quality=quality,
        )
        self._start_worker(
            worker,
            on_progress=self._on_download_progress,
            on_result=self._on_download_result,
            on_error=lambda message: self._on_download_error(download.id, message),
            on_finished=self._on_download_finished,
        )

    def on_save_settings(self, payload: dict) -> None:
        for field in self.app_settings.__dataclass_fields__.keys():
            if field in payload:
                setattr(self.app_settings, field, payload[field])
        if not self.app_settings.yt_dlp_path:
            self.app_settings.yt_dlp_path = "yt-dlp"
        if not self.app_settings.ffmpeg_path:
            self.app_settings.ffmpeg_path = "ffmpeg"
        if not self.app_settings.download_folder:
            self.app_settings.download_folder = str(DOWNLOADS_DIR)
        self.settings_store.save(self.app_settings)
        self.audio_extractor = AudioExtractor(ffmpeg_bin=self.app_settings.ffmpeg_path)
        self.video_page.set_selected_model_size(self.app_settings.whisper_model)
        self._rebuild_external_services()
        self.external_import_page.set_settings(asdict(self.app_settings))
        self.statusBar().showMessage("Настройки сохранены", 3000)

    def _rebuild_external_services(self) -> None:
        self.yt_dlp = YtDlpRunner(binary_path=self.app_settings.yt_dlp_path or "yt-dlp")

        twitch_path = (self.app_settings.twitch_downloader_path or "").strip()
        if twitch_path:
            self.twitch_runner = TwitchDownloaderRunner(
                binary_path=twitch_path,
                ffmpeg_path=self.app_settings.ffmpeg_path or "ffmpeg",
            )
        else:
            self.twitch_runner = None

        self.youtube_service = YouTubeService(self.yt_dlp)
        self.twitch_url_service = TwitchUrlService(self.yt_dlp)
        self.external_download_service = ExternalDownloadService(self.yt_dlp, self.twitch_runner)

        if self.app_settings.twitch_client_id and self.app_settings.twitch_client_secret:
            self.twitch_search_service = TwitchSearchService(
                self.app_settings.twitch_client_id,
                self.app_settings.twitch_client_secret,
            )
        else:
            self.twitch_search_service = None

    def _has_twitch_credentials(self) -> bool:
        return bool(self.app_settings.twitch_client_id and self.app_settings.twitch_client_secret)

    def _download_external_item(
        self,
        *,
        item: ExternalMediaItem,
        options: DownloadOptions,
        download_type: str,
    ) -> None:
        if not self.external_download_service:
            self._show_external_error("Download service не инициализирован")
            return

        download = self.download_repo.create(
            source_url=item.url,
            download_type="audio" if download_type == "audio" else ("video" if download_type == "video" else "package"),
            quality=options.quality,
        )
        self.download_repo.update_status(download.id, "running", progress=0.05)
        self.external_import_page.set_operation_waiting("Скачивание запущено в фоне...")
        self._set_download_busy(True)

        worker = BackgroundWorker(
            self._run_external_item_download_task,
            download_id=download.id,
            item=item,
            options=options,
        )
        self._start_worker(
            worker,
            on_progress=self._on_download_progress,
            on_result=self._on_download_result,
            on_error=lambda message: self._on_download_error(download.id, message),
            on_finished=self._on_download_finished,
        )

    def _save_downloaded_video(self, downloaded: DownloadedMedia, *, download_id: int) -> Video:
        video_path = Path(downloaded.file_path)
        extractor = AudioExtractor(ffmpeg_bin=self.app_settings.ffmpeg_path or "ffmpeg")
        duration = extractor.get_duration(video_path)
        video = self.video_repo.add_video(
            title=downloaded.title,
            file_path=str(video_path.resolve()),
            duration=duration or downloaded.duration,
            source_type=downloaded.source_type,
            source_url=downloaded.source_url,
            external_id=downloaded.external_id,
            channel_name=downloaded.channel_name,
            channel_id=downloaded.channel_id,
            thumbnail_url=downloaded.thumbnail_url,
            status="downloaded",
            download_status="done",
            downloaded_at=utc_now_iso(),
        )
        self.video_repo.update_status(video.id, "downloaded")

        if downloaded.chat_path:
            self.video_repo.update_status(video.id, "chat_downloading")
            messages = parse_twitch_chat_json(Path(downloaded.chat_path))
            self.chat_repo.replace_messages(
                video.id,
                [(m.time_offset, m.username, m.message, m.raw_json) for m in messages],
            )
            self.video_repo.update_status(video.id, "chat_imported")

        self.download_repo.update_status(download_id, "done", progress=1.0, finished=True, video_id=video.id)
        return video

    def _start_worker(
        self,
        worker: BackgroundWorker,
        *,
        on_result: Any | None = None,
        on_error: Any | None = None,
        on_finished: Any | None = None,
        on_progress: Any | None = None,
    ) -> None:
        if on_progress is not None:
            worker.signals.progress.connect(on_progress)
        if on_result is not None:
            worker.signals.result.connect(on_result)
        if on_error is not None:
            worker.signals.error.connect(on_error)
        if on_finished is not None:
            worker.signals.finished.connect(on_finished)

        worker.signals.finished.connect(lambda: self._active_workers.discard(worker))
        self._active_workers.add(worker)
        self.thread_pool.start(worker)

    def _set_download_busy(self, busy: bool) -> None:
        if busy:
            self._download_tasks_running += 1
        else:
            self._download_tasks_running = max(0, self._download_tasks_running - 1)
        self.external_import_page.set_download_busy(self._download_tasks_running > 0)

    def _set_search_busy(self, busy: bool) -> None:
        if busy:
            self._search_tasks_running += 1
        else:
            self._search_tasks_running = max(0, self._search_tasks_running - 1)
        self.external_import_page.set_search_busy(self._search_tasks_running > 0)

    def _run_transcription_task(
        self,
        *,
        video_id: int,
        model_size: str,
        whisper_device: str,
        ffmpeg_path: str,
        progress_callback: Any,
    ) -> dict[str, Any]:
        video_repo = VideoRepository(self.db)
        transcript_repo = TranscriptRepository(self.db)
        extractor = AudioExtractor(ffmpeg_bin=ffmpeg_path or "ffmpeg")
        transcriber = Transcriber(model_size=model_size, device=whisper_device)

        video = video_repo.get_video(video_id)
        if video is None:
            raise ValueError("Видео не найдено в базе")

        try:
            video_repo.update_status(video.id, "transcribing")
            progress_callback.emit(
                {
                    "video_title": video.title,
                    "stage": "Извлечение аудио",
                    "progress": 20,
                    "error": "",
                }
            )
            audio_path = extractor.extract(Path(video.file_path), video.id)
            video_repo.set_audio_path(video.id, str(audio_path))
            video_repo.update_status(video.id, "audio_extracted")

            progress_callback.emit(
                {
                    "video_title": video.title,
                    "stage": f"Распознавание речи ({model_size})",
                    "progress": 55,
                    "error": "",
                }
            )
            video_repo.update_status(video.id, "transcribing")
            def on_segment_progress(percent: float) -> None:
                mapped = 30 + int(percent * 0.60)
                progress_callback.emit(
                    {
                        "video_title": video.title,
                        "stage": f"Распознавание речи ({model_size})",
                        "progress": max(30, min(90, mapped)),
                        "error": "",
                    }
                )

            chunks = transcriber.transcribe(
                audio_path,
                progress_callback=on_segment_progress,
                total_duration=video.duration,
            )

            progress_callback.emit(
                {
                    "video_title": video.title,
                    "stage": "Сохранение результата",
                    "progress": 85,
                    "error": "",
                }
            )
            transcript_repo.replace_segments(
                video.id,
                [(chunk.start_time, chunk.end_time, chunk.text) for chunk in chunks],
            )
            video_repo.update_status(video.id, "transcribed")
            return {
                "video_id": video.id,
                "video_title": video.title,
                "segments_count": len(chunks),
            }
        except (AudioExtractionError, TranscriptionError, OSError) as exc:
            video_repo.update_status(video.id, "failed")
            raise RuntimeError(str(exc)) from exc
        except Exception as exc:  # noqa: BLE001
            video_repo.update_status(video.id, "failed")
            raise RuntimeError(str(exc)) from exc

    def _on_transcription_progress(self, payload: object) -> None:
        if not isinstance(payload, dict):
            return
        self.video_page.processing_widget.set_state(
            video_title=str(payload.get("video_title") or "—"),
            stage=str(payload.get("stage") or "Ожидание"),
            progress=int(payload.get("progress") or 0),
            error=str(payload.get("error") or ""),
        )

    def _on_transcription_result(self, payload: object) -> None:
        if not isinstance(payload, dict):
            return
        title = str(payload.get("video_title") or "")
        segments_count = int(payload.get("segments_count") or 0)
        self.video_page.processing_widget.set_state(
            video_title=title,
            stage="Транскрипт готов",
            progress=100,
        )
        self.video_page.set_status_message(f"Сегментов сохранено: {segments_count}")
        self.statusBar().showMessage("Транскрипт создан", 5000)

    def _on_transcription_error(self, video_id: int, message: str) -> None:
        self.video_repo.update_status(video_id, "failed")
        video = self.video_repo.get_video(video_id)
        self.video_page.processing_widget.set_state(
            video_title=video.title if video else "",
            stage="Ошибка",
            progress=0,
            error=message,
        )
        QMessageBox.critical(self, "Ошибка обработки", message)

    def _on_transcription_finished(self) -> None:
        self._transcription_running = False
        self.video_page.set_transcription_busy(False)
        self.refresh_videos()

    def _run_direct_download_task(
        self,
        *,
        download_id: int,
        url: str,
        mode: str,
        quality: str,
        progress_callback: Any,
    ) -> dict[str, Any]:
        yt_dlp = YtDlpRunner(binary_path=self.app_settings.yt_dlp_path or "yt-dlp")
        download_service = ExternalDownloadService(yt_dlp, None)
        options = DownloadOptions(mode=mode, quality=quality, download_chat=False)

        progress_callback.emit({"status": "Скачивание direct URL...", "progress": 0})

        def dl_progress(percent: float, message: str) -> None:
            progress_callback.emit(
                {
                    "status": "Скачивание direct URL...",
                    "progress": int(max(0, min(100, percent))),
                    "detail": message,
                }
            )

        downloaded = download_service.download_direct_url(
            url=url,
            options=options,
            output_dir=Path(self.app_settings.download_folder),
            progress_callback=dl_progress,
        )
        video = self._save_downloaded_video(downloaded, download_id=download_id)
        return {"video_id": video.id, "video_title": video.title}

    def _run_external_item_download_task(
        self,
        *,
        download_id: int,
        item: ExternalMediaItem,
        options: DownloadOptions,
        progress_callback: Any,
    ) -> dict[str, Any]:
        yt_dlp = YtDlpRunner(binary_path=self.app_settings.yt_dlp_path or "yt-dlp")
        twitch_runner = None
        twitch_path = (self.app_settings.twitch_downloader_path or "").strip()
        if twitch_path:
            twitch_runner = TwitchDownloaderRunner(
                binary_path=twitch_path,
                ffmpeg_path=self.app_settings.ffmpeg_path or "ffmpeg",
            )
        download_service = ExternalDownloadService(yt_dlp, twitch_runner)

        progress_callback.emit({"status": f"Скачивание {item.platform}...", "progress": 0})
        if item.platform == "twitch" and options.mode == "audio_video":
            if item.item_type != "twitch_vod":
                raise RuntimeError("Пакет audio+video поддерживается только для VOD")

            progress_callback.emit({"status": "Скачивание Twitch VOD (video + chat)..."})
            def video_progress(percent: float, message: str) -> None:
                progress_callback.emit(
                    {
                        "status": "Скачивание Twitch VOD (video + chat)...",
                        "progress": int(max(0, min(100, percent * 0.5))),
                        "detail": message,
                    }
                )

            video_downloaded = download_service.download_twitch_item(
                item=item,
                options=DownloadOptions(
                    mode="video",
                    quality=options.quality,
                    download_chat=options.download_chat,
                ),
                output_dir=Path(self.app_settings.download_folder),
                progress_callback=video_progress,
            )
            video_downloaded.title = f"{item.title} [video]"
            video_entity = self._save_downloaded_video(video_downloaded, download_id=download_id)

            progress_callback.emit({"status": "Скачивание Twitch VOD (audio)..."})
            def audio_progress(percent: float, message: str) -> None:
                progress_callback.emit(
                    {
                        "status": "Скачивание Twitch VOD (audio)...",
                        "progress": int(max(50, min(100, 50 + (percent * 0.5)))),
                        "detail": message,
                    }
                )

            audio_downloaded = download_service.download_twitch_item(
                item=item,
                options=DownloadOptions(
                    mode="audio",
                    quality=options.quality,
                    download_chat=False,
                ),
                output_dir=Path(self.app_settings.download_folder),
                progress_callback=audio_progress,
            )
            audio_downloaded.title = f"{item.title} [audio]"
            audio_entity = self._save_downloaded_video(audio_downloaded, download_id=download_id)

            return {
                "videos": [
                    {"video_id": video_entity.id, "video_title": video_entity.title},
                    {"video_id": audio_entity.id, "video_title": audio_entity.title},
                ]
            }

        if item.platform == "youtube":
            def yt_progress(percent: float, message: str) -> None:
                progress_callback.emit(
                    {
                        "status": f"Скачивание {item.platform}...",
                        "progress": int(max(0, min(100, percent))),
                        "detail": message,
                    }
                )

            downloaded = download_service.download_youtube_item(
                item=item,
                options=options,
                output_dir=Path(self.app_settings.download_folder),
                progress_callback=yt_progress,
            )
        else:
            def tw_progress(percent: float, message: str) -> None:
                progress_callback.emit(
                    {
                        "status": f"Скачивание {item.platform}...",
                        "progress": int(max(0, min(100, percent))),
                        "detail": message,
                    }
                )

            downloaded = download_service.download_twitch_item(
                item=item,
                options=options,
                output_dir=Path(self.app_settings.download_folder),
                progress_callback=tw_progress,
            )

        video = self._save_downloaded_video(downloaded, download_id=download_id)
        return {"videos": [{"video_id": video.id, "video_title": video.title}]}

    def _run_youtube_search_task(
        self,
        *,
        query: str,
        progress_callback: Any,
    ) -> dict[str, Any]:
        progress_callback.emit({"status": "Ожидайте, идет поиск YouTube видео...", "indeterminate": True})
        service = YouTubeService(YtDlpRunner(binary_path=self.app_settings.yt_dlp_path or "yt-dlp"))
        items = service.search_by_channel(query, limit=30)
        return {"kind": "youtube", "items": items}

    def _run_twitch_search_task(
        self,
        *,
        username: str,
        mode: str,
        progress_callback: Any,
    ) -> dict[str, Any]:
        progress_callback.emit({"status": "Ожидайте, идет поиск Twitch...", "indeterminate": True})
        service = TwitchSearchService(
            self.app_settings.twitch_client_id,
            self.app_settings.twitch_client_secret,
        )
        if mode == "vods":
            items = service.list_vods(username=username, limit=20)
            return {"kind": "twitch_vods", "items": items}
        items = service.list_clips(username=username, limit=20)
        return {"kind": "twitch_clips", "items": items}

    def _on_external_search_result(self, payload: object) -> None:
        if not isinstance(payload, dict):
            return
        kind = payload.get("kind")
        raw_items = payload.get("items")
        items = raw_items if isinstance(raw_items, list) else []

        if kind == "youtube":
            self.external_import_page.set_youtube_items(items)
            self.external_import_page.set_operation_done(f"Найдено YouTube видео: {len(items)}")
        elif kind == "twitch_vods":
            self.external_import_page.set_twitch_items(items)
            self.external_import_page.set_operation_done(f"Найдено Twitch VOD: {len(items)}")
        elif kind == "twitch_clips":
            self.external_import_page.set_twitch_items(items)
            self.external_import_page.set_operation_done(f"Найдено Twitch clips: {len(items)}")

    def _on_external_search_error(self, message: str) -> None:
        self._show_external_error(message)
        self.external_import_page.set_operation_progress(0)

    def _on_external_search_finished(self) -> None:
        self._set_search_busy(False)

    def _on_download_result(self, payload: object) -> None:
        if not isinstance(payload, dict):
            return
        raw_videos = payload.get("videos")
        if isinstance(raw_videos, list):
            videos: list[dict[str, object]] = raw_videos
        else:
            single_id = payload.get("video_id")
            single_title = payload.get("video_title")
            videos = []
            if single_id is not None or single_title is not None:
                videos.append({"video_id": single_id, "video_title": single_title})
        if not videos:
            return

        if len(videos) == 1:
            video_id = videos[0].get("video_id")
            video_title = str(videos[0].get("video_title") or "unknown")
            self.external_import_page.set_operation_done(f"Скачано: {video_title} (#{video_id})")
            self.statusBar().showMessage(f"Материал добавлен в список видео: {video_title}", 4000)
        else:
            titles = ", ".join(str(row.get("video_title") or "unknown") for row in videos)
            self.external_import_page.set_operation_done(f"Скачан пакет: {titles}")
            self.statusBar().showMessage(f"Скачан пакет Twitch: {len(videos)} файла", 4000)
        self.refresh_videos()

    def _on_download_progress(self, payload: object) -> None:
        if not isinstance(payload, dict):
            return
        status_text = payload.get("status")
        detail_text = payload.get("detail")
        indeterminate = bool(payload.get("indeterminate"))
        progress_value = payload.get("progress")

        if indeterminate:
            if isinstance(status_text, str) and status_text:
                self.external_import_page.set_operation_waiting(status_text)
            return

        progress = int(progress_value) if isinstance(progress_value, (int, float)) else None
        text = None
        if isinstance(status_text, str) and status_text:
            text = status_text
        if isinstance(detail_text, str) and detail_text:
            text = f"{status_text} | {detail_text}" if text else detail_text

        if progress is None:
            if text:
                self.external_import_page.set_status(text)
            return
        self.external_import_page.set_operation_progress(progress, text)

    def _on_download_error(self, download_id: int, message: str) -> None:
        self.download_repo.update_status(
            download_id,
            "failed",
            progress=1.0,
            error_message=message,
            finished=True,
        )
        self.external_import_page.set_operation_progress(0, f"Ошибка загрузки: {message}")
        self._show_external_error(message)
        self.refresh_videos()

    def _on_download_finished(self) -> None:
        self._set_download_busy(False)
        self.refresh_videos()

    def _ask_delete_mode(self, video: Video) -> str:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Удаление видео")
        box.setText(f"Удалить видео '{video.title}'?")

        if video.source_type == "local":
            box.setInformativeText(
                "Файл локальный. Вы можете удалить только запись из приложения или удалить файл с диска."
            )
        else:
            box.setInformativeText(
                "Видео скачано приложением. Можно удалить только запись или запись + файл(ы) с диска."
            )

        db_only_button = box.addButton("Только из приложения", QMessageBox.ButtonRole.ActionRole)
        delete_disk_button = box.addButton("Удалить с диска", QMessageBox.ButtonRole.DestructiveRole)
        cancel_button = box.addButton("Отмена", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(db_only_button)
        box.exec()

        clicked = box.clickedButton()
        if clicked is delete_disk_button:
            return "disk"
        if clicked is db_only_button:
            return "db"
        if clicked is cancel_button:
            return "cancel"
        return "cancel"

    def _delete_video_files(self, video: Video) -> int:
        deleted = 0
        errors: list[str] = []

        targets: list[Path] = []
        if video.file_path:
            targets.append(Path(video.file_path))
        if video.audio_path:
            targets.append(Path(video.audio_path))

        for target in targets:
            try:
                if target.exists() and target.is_file():
                    target.unlink()
                    deleted += 1
            except OSError as exc:
                errors.append(f"{target}: {exc}")

        if errors:
            detail = "\n".join(errors[:5])
            QMessageBox.warning(
                self,
                "Удаление файлов",
                f"Не удалось удалить часть файлов:\n{detail}",
            )
        return deleted

    def _show_external_error(self, message: str) -> None:
        self.external_import_page.set_status(f"Ошибка: {message}")
        QMessageBox.warning(self, "External Import", message)


def _format_seconds(seconds: int) -> str:
    hours, rem = divmod(max(0, int(seconds)), 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"
