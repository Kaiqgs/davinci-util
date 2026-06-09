"""Application entry point: build the QApplication and show the main window."""
from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from .main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("davinci-util")
    app.setApplicationDisplayName("davinci-util")

    window = MainWindow()
    window.show()
    window.prompt_open_if_needed()  # spec point 1: ask for a project on launch

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
