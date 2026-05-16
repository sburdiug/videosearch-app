from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from stream_searcher.db.database import Database
from stream_searcher.gui.main_window import MainWindow
from stream_searcher.settings import DB_PATH, ensure_data_dirs


def main() -> int:
    ensure_data_dirs()
    db = Database(DB_PATH)
    db.initialize()

    app = QApplication(sys.argv)
    window = MainWindow(db)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

