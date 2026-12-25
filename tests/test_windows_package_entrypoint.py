from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from swapmaster.__main__ import default_database_path


def test_windows_database_path_uses_local_app_data(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import swapmaster.__main__ as entrypoint

    local_app_data = tmp_path / "UserProfile" / "AppData" / "Local"
    monkeypatch.setattr(entrypoint, "IS_WINDOWS", True)
    monkeypatch.setenv("LOCALAPPDATA", str(local_app_data))

    assert default_database_path() == (
        local_app_data / "SwapMaster AI" / "swapmaster.sqlite3"
    )


def test_database_path_is_not_inside_program_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import swapmaster.__main__ as entrypoint

    local_app_data = tmp_path / "writable-user-data"
    monkeypatch.setattr(entrypoint, "IS_WINDOWS", True)
    monkeypatch.setenv("LOCALAPPDATA", str(local_app_data))

    path = default_database_path()
    assert "dist" not in path.parts
    assert path.is_relative_to(local_app_data)


def test_version_option_exits_without_importing_qt() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "swapmaster", "--version"],
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0
    assert "SwapMaster AI 0.1.0" in result.stdout


def test_startup_error_is_written_as_readable_traceback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import swapmaster.__main__ as entrypoint

    destination = tmp_path / "logs" / "startup.log"
    monkeypatch.setattr(entrypoint, "_startup_log_path", lambda: destination)

    try:
        raise RuntimeError("falha simulada de arranque")
    except RuntimeError as error:
        log_path = entrypoint._write_startup_error(error)

    content = log_path.read_text(encoding="utf-8")
    assert log_path == destination
    assert "falha simulada de arranque" in content
    assert "Traceback" in content


def test_smoke_option_builds_window_headlessly(tmp_path: Path) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6.QtWidgets", exc_type=ImportError)
    from PySide6.QtWidgets import QApplication, QLabel

    from swapmaster.__main__ import _build_workspaces
    from swapmaster.ui.main_window import SAFETY_NOTICE, MainWindow

    application = QApplication.instance() or QApplication([])
    database, projects, measurements = _build_workspaces(tmp_path / "smoke.sqlite3")
    try:
        window = MainWindow(projects, measurements)
        assert window.windowTitle() == "SwapMaster AI"
        label = window.findChild(QLabel, "avisoSeguranca")
        assert label is not None
        assert label.text() == SAFETY_NOTICE
        window.close()
        application.processEvents()
    finally:
        database.close()
