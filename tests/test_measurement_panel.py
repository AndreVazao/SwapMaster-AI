from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_measurement_panel_records_and_displays_project_history(tmp_path: Path) -> None:
    QtWidgets = pytest.importorskip("PySide6.QtWidgets", exc_type=ImportError)
    from swapmaster.application.measurement_service import MeasurementService
    from swapmaster.application.measurement_workspace import ProjectMeasurementWorkspace
    from swapmaster.application.project_workspace import ProjectWorkspace
    from swapmaster.application.swap_project_service import SwapProjectService
    from swapmaster.infrastructure.persistence.sqlite import (
        SQLiteDatabase,
        SQLiteMeasurementRepository,
    )
    from swapmaster.infrastructure.persistence.sqlite_projects import (
        SQLiteSwapProjectRepository,
    )
    from swapmaster.ui.measurement_panel import MeasurementPanel

    application = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    database = SQLiteDatabase(tmp_path / "panel.sqlite3")
    try:
        projects = ProjectWorkspace(
            SwapProjectService(SQLiteSwapProjectRepository(database.connection))
        )
        projects.create_project("Projeto UI")
        measurements = MeasurementService(SQLiteMeasurementRepository(database.connection))
        panel = MeasurementPanel(ProjectMeasurementWorkspace(projects, measurements))
        panel.set_project_enabled(True)
        panel.description.setText("Largura do compartimento")
        panel.value.setText("700,5")
        panel.unit.setCurrentText("mm")
        panel.uncertainty.setText("0,5")
        panel.evidence.setCurrentText("Medido")
        panel.source.setText("Medição manual")
        panel._record()
        application.processEvents()

        assert panel.measurement_list.count() == 1
        assert "700,5 mm" in panel.measurement_list.item(0).text()
        assert any(
            "Veículo" in panel.missing_list.item(i).text()
            for i in range(panel.missing_list.count())
        )
        panel.measurement_list.setCurrentRow(0)
        application.processEvents()
        assert "Revisão 1" in panel.history_view.toPlainText()
        assert "Origem: Medido" in panel.history_view.toPlainText()
        assert "Medição manual" in panel.history_view.toPlainText()
        panel.close()
    finally:
        database.close()
