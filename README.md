# Stream Searcher MVP

Локальное desktop-приложение для:
- добавления локального видео;
- извлечения аудио через `ffmpeg`;
- транскрипции через `faster-whisper`;
- поиска по речи и чату с таймкодами;
- открытия найденного момента через `VLC/mpv/системный плеер`.

## Запуск

1. Установить зависимости:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

2. Убедиться, что `ffmpeg` и `ffprobe` доступны в `PATH`.

3. Запустить приложение:

```powershell
.\.venv\Scripts\python.exe app.py
```

## Тесты

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

