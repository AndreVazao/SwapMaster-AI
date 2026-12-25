"""Command-line entry point for the optional desktop application."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from swapmaster.application.measurement_service import MeasurementService
from swapmaster.application.measurement_workspace import ProjectMeasurementWorkspace
from swapmaster.application.project_workspace import ProjectWorkspace
from swapmaster.application.swap_project_service import SwapProjectService
from swapmaster.infrastructure.persistence.sqlite import (
    SQLiteDatabase,
    SQLiteMeasurementRepository,
)
from swapmaster.infrastructure.persistence.sqlite_projects import SQLiteSwapProjectRepository


def default_database_path() -> Path:
    """Return a per-user local application-data path without extra dependencies."""
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        root = Path.home() / "Library" / "Application Support"
    else:
        root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return root / "SwapMaster AI" / "swapmaster.sqlite3"


def main() -> int:
    """Launch the Qt desktop workspace."""
    parser = argparse.ArgumentParser(description="SwapMaster AI — ambiente de trabalho")
    parser.add_argument(
        "--database",
        type=Path,
        default=default_database_path(),
        help="caminho da base de dados SQLite local",
    )
    arguments = parser.parse_args()

    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        parser.error(
            "A interface gráfica requer PySide6. Instale com: "
            'python -m pip install -e ".[ui]"'
        )

    from swapmaster.ui.main_window import MainWindow

    application = QApplication(sys.argv[:1])
    database = SQLiteDatabase(arguments.database)
    try:
        repository = SQLiteSwapProjectRepository(database.connection)
        workspace = ProjectWorkspace(SwapProjectService(repository))
        measurement_repository = SQLiteMeasurementRepository(database.connection)
        measurement_service = MeasurementService(measurement_repository)
        measurement_workspace = ProjectMeasurementWorkspace(workspace, measurement_service)
        window = MainWindow(workspace, measurement_workspace)
        window.show()
        return application.exec()
    finally:
        database.close()


if __name__ == "__main__":
    raise SystemExit(main())
