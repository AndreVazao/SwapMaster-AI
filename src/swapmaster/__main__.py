"""Command-line entry point for the optional desktop application."""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
import traceback
from datetime import UTC, datetime
from pathlib import Path

from swapmaster import __version__
from swapmaster.application.measurement_service import MeasurementService
from swapmaster.application.measurement_workspace import ProjectMeasurementWorkspace
from swapmaster.application.project_workspace import ProjectWorkspace
from swapmaster.application.swap_project_service import SwapProjectService
from swapmaster.infrastructure.persistence.sqlite import (
    SQLiteDatabase,
    SQLiteMeasurementRepository,
)
from swapmaster.infrastructure.persistence.sqlite_projects import SQLiteSwapProjectRepository

IS_WINDOWS = os.name == "nt"


def default_database_path() -> Path:
    """Return a writable per-user application-data path on each supported OS."""
    if IS_WINDOWS:
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        root = Path.home() / "Library" / "Application Support"
    else:
        root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return root / "SwapMaster AI" / "swapmaster.sqlite3"


def _startup_log_path() -> Path:
    """Prefer the user's local app-data directory, with a temp fallback."""
    return default_database_path().parent / "logs" / "startup.log"


def _write_startup_error(error: BaseException) -> Path:
    """Persist a readable traceback even when the windowed executable has no console."""
    content = (
        f"SwapMaster AI — erro de arranque — {datetime.now(UTC).isoformat()}\n"
        f"{type(error).__name__}: {error}\n\n"
        f"{''.join(traceback.format_exception(error))}"
    )
    candidates = (
        _startup_log_path(),
        Path(tempfile.gettempdir()) / "SwapMasterAI" / "logs" / "startup.log",
    )
    last_error: OSError | None = None
    for destination in candidates:
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("a", encoding="utf-8") as log_file:
                log_file.write(content + "\n")
            return destination
        except OSError as write_error:
            last_error = write_error
    raise OSError(f"Não foi possível escrever o registo de arranque: {last_error}") from error


def _build_workspaces(
    database_path: Path,
) -> tuple[SQLiteDatabase, ProjectWorkspace, ProjectMeasurementWorkspace]:
    database = SQLiteDatabase(database_path)
    projects = ProjectWorkspace(
        SwapProjectService(SQLiteSwapProjectRepository(database.connection))
    )
    measurements = MeasurementService(SQLiteMeasurementRepository(database.connection))
    measurement_workspace = ProjectMeasurementWorkspace(projects, measurements)
    return database, projects, measurement_workspace


def _run_smoke_test() -> int:
    """Exercise the packaged Qt imports, database and main window without a display."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QLabel

    from swapmaster.ui.main_window import SAFETY_NOTICE, MainWindow

    application = QApplication.instance() or QApplication(["SwapMasterAI", "--smoke"])
    with tempfile.TemporaryDirectory(prefix="SwapMasterAI-smoke-") as directory:
        database, projects, measurements = _build_workspaces(
            Path(directory) / "smoke.sqlite3"
        )
        try:
            window = MainWindow(projects, measurements)
            if window.windowTitle() != "SwapMaster AI":
                raise RuntimeError("O título da janela não corresponde ao esperado.")
            safety_label = window.findChild(QLabel, "avisoSeguranca")
            if safety_label is None or safety_label.text() != SAFETY_NOTICE:
                raise RuntimeError("O aviso permanente de segurança não foi encontrado.")
            window.close()
            application.processEvents()
        finally:
            database.close()
    return 0


def _run() -> int:
    parser = argparse.ArgumentParser(description="SwapMaster AI — ambiente de trabalho")
    parser.add_argument(
        "--database",
        type=Path,
        default=default_database_path(),
        help="caminho da base de dados SQLite local",
    )
    parser.add_argument(
        "--version",
        action="store_true",
        help="mostra a versão e termina",
    )
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="verifica Qt, janela e base local sem abrir a interface normal",
    )
    arguments = parser.parse_args()
    if arguments.version:
        version_message = f"SwapMaster AI {__version__}"
        if sys.stdout is not None:
            print(version_message)
        else:
            from PySide6.QtWidgets import QApplication, QMessageBox

            application = QApplication.instance() or QApplication(["SwapMasterAI", "--version"])
            QMessageBox.information(None, "SwapMaster AI", version_message)
            application.processEvents()
        return 0
    if arguments.smoke:
        return _run_smoke_test()

    from PySide6.QtWidgets import QApplication

    from swapmaster.ui.main_window import MainWindow

    application = QApplication(sys.argv[:1])
    database, workspace, measurement_workspace = _build_workspaces(arguments.database)
    try:
        window = MainWindow(workspace, measurement_workspace)
        window.show()
        return application.exec()
    finally:
        database.close()


def main() -> int:
    """Launch the desktop workspace and record unexpected startup failures."""
    try:
        return _run()
    except Exception as error:
        try:
            log_path = _write_startup_error(error)
            message = (
                f"Não foi possível iniciar o SwapMaster AI.\n\n"
                f"Erro: {error}\n\nRegisto: {log_path}"
            )
        except OSError as log_error:
            message = (
                f"Não foi possível iniciar o SwapMaster AI: {error}\n"
                f"Também não foi possível guardar o registo: {log_error}"
            )
        if sys.stderr is not None:
            print(message, file=sys.stderr)
        if "--smoke" not in sys.argv:
            try:
                from PySide6.QtWidgets import QApplication, QMessageBox

                application = QApplication.instance() or QApplication(["SwapMasterAI"])
                QMessageBox.critical(None, "Erro de arranque — SwapMaster AI", message)
                application.processEvents()
            except Exception:
                pass
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
