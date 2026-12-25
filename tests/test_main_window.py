from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from swapmaster.application.project_workspace import ProjectWorkspace
from swapmaster.application.swap_project_service import SwapProjectService
from swapmaster.infrastructure.persistence.sqlite import SQLiteDatabase
from swapmaster.infrastructure.persistence.sqlite_projects import SQLiteSwapProjectRepository


def test_main_window_shows_portuguese_safety_notice_and_project_controls(
    tmp_path: Path,
) -> None:
    QtWidgets = pytest.importorskip("PySide6.QtWidgets", exc_type=ImportError)
    from swapmaster.ui.main_window import MainWindow

    application = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    database = SQLiteDatabase(tmp_path / "window.sqlite3")
    workspace = ProjectWorkspace(
        SwapProjectService(SQLiteSwapProjectRepository(database.connection))
    )
    window = MainWindow(workspace)
    window.show()
    application.processEvents()

    assert window.windowTitle() == "SwapMaster AI"
    assert window.project_list.objectName() == "listaProjetos"
    assert window.save_button.text() == "Guardar alterações"
    assert not window.save_button.isEnabled()
    assert window.findChild(QtWidgets.QLabel, "avisoSeguranca") is not None\n    assert window.findChild(QtWidgets.QLineEdit, "vehicle_manufacturer") is not None\n    assert window.findChild(QtWidgets.QComboBox, "power_unit_propulsion") is not None\n    assert window.findChild(QtWidgets.QLabel, "vehicle_source") is not None

    window.close()
    database.close()
