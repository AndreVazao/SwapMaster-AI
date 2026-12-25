from __future__ import annotations

import os
from pathlib import Path

from swapmaster.application.example_project import (
    EXAMPLE_MARKER,
    EXAMPLE_NAME,
    INVENTED_NOTE,
    create_or_open_example_project,
)
from swapmaster.application.measurement_service import MeasurementService
from swapmaster.application.measurement_workspace import ProjectMeasurementWorkspace
from swapmaster.application.preliminary_assessment import (
    PreliminaryAssessmentStatus,
    ProjectPreliminaryAssessmentWorkspace,
)
from swapmaster.application.project_workspace import ProjectWorkspace
from swapmaster.application.swap_project_service import SwapProjectService
from swapmaster.domain.evidence import EvidenceLevel
from swapmaster.infrastructure.persistence.sqlite import (
    SQLiteDatabase,
    SQLiteMeasurementRepository,
)
from swapmaster.infrastructure.persistence.sqlite_projects import SQLiteSwapProjectRepository


def build_workspaces(path: Path):
    database = SQLiteDatabase(path)
    projects = ProjectWorkspace(
        SwapProjectService(SQLiteSwapProjectRepository(database.connection))
    )
    measurements = MeasurementService(SQLiteMeasurementRepository(database.connection))
    return database, projects, measurements, ProjectMeasurementWorkspace(projects, measurements)


def test_invented_example_persists_and_reopens_with_explicit_markers(
    tmp_path: Path,
) -> None:
    path = tmp_path / "example.sqlite3"
    database, projects, _, measurement_workspace = build_workspaces(path)
    result = create_or_open_example_project(projects, measurement_workspace)
    project = result.project

    assert not result.reused
    assert project.name.startswith(EXAMPLE_NAME)
    assert EXAMPLE_MARKER in project.notes
    assert "fictícios" in project.notes
    assert project.vehicle is not None
    assert project.power_unit is not None
    assert project.transmission is not None
    for record in (project.vehicle, project.power_unit, project.transmission):
        assert record.evidence.level is EvidenceLevel.ESTIMATED
        assert INVENTED_NOTE in (record.evidence.source or "")
        assert INVENTED_NOTE in (record.evidence.notes or "")

    listed = measurement_workspace.list_measurements()
    assert len(listed) == 3
    assert all(item.evidence_label == "Estimado" for item in listed)
    for item in listed:
        history = measurement_workspace.get_history(item.field_path)
        assert history.current.evidence.level is EvidenceLevel.ESTIMATED
        assert INVENTED_NOTE in (history.current.evidence.notes or "")
        assert INVENTED_NOTE in (history.current.evidence.source or "")

    identifier = project.identifier
    database.close()

    reopened_db, reopened_projects, _, reopened_measurements = build_workspaces(path)
    try:
        restored = reopened_projects.open_project(identifier)
        assert EXAMPLE_MARKER in restored.notes
        assert restored.name.startswith(EXAMPLE_NAME)
        assert restored.vehicle is not None
        assert restored.vehicle.evidence.level is EvidenceLevel.ESTIMATED
        restored_history = reopened_measurements.list_measurements()
        assert len(restored_history) == 3
        assert all(item.evidence_label == "Estimado" for item in restored_history)
    finally:
        reopened_db.close()


def test_creating_example_twice_reopens_same_project_without_duplicate_measurements(
    tmp_path: Path,
) -> None:
    database, projects, _, measurements = build_workspaces(tmp_path / "twice.sqlite3")
    try:
        first = create_or_open_example_project(projects, measurements)
        second = create_or_open_example_project(projects, measurements)

        assert first.project.identifier == second.project.identifier
        assert not first.reused
        assert second.reused
        examples = [
            item for item in projects.list_projects() if EXAMPLE_MARKER in (
                projects.open_project(item.identifier).notes
            )
        ]
        assert len(examples) == 1
        assert len(measurements.list_measurements()) == 3
        assert all(item.revisions == 1 for item in measurements.list_measurements())
    finally:
        database.close()


def test_existing_projects_are_not_modified_or_overwritten(tmp_path: Path) -> None:
    database, projects, _, measurements = build_workspaces(tmp_path / "existing.sqlite3")
    try:
        original = projects.create_project("Projeto real do utilizador")
        projects.update_draft(name=original.name, notes="Notas originais intactas.")
        original = projects.save_current()

        created = create_or_open_example_project(projects, measurements)
        restored_original = projects.open_project(original.identifier)

        assert restored_original == original
        assert restored_original.name == "Projeto real do utilizador"
        assert restored_original.notes == "Notas originais intactas."
        assert created.project.identifier != original.identifier
        assert len(projects.list_projects()) == 2
    finally:
        database.close()


def test_invented_example_assessment_never_promotes_estimates_to_candidate(
    tmp_path: Path,
) -> None:
    database, projects, _, measurements = build_workspaces(tmp_path / "assessment.sqlite3")
    try:
        example = create_or_open_example_project(projects, measurements).project
        assessment = ProjectPreliminaryAssessmentWorkspace(projects, measurements).evaluate()

        assert assessment.status is PreliminaryAssessmentStatus.INSUFFICIENT_DATA
        reasons = " ".join(assessment.reasons)
        assert "origem estimada e requer confirmação" in reasons
        assert "Falta dimensões declaradas do espaço do compartimento do veículo." in reasons
        assert "Falta dimensões externas declaradas do motor." in reasons
        assert assessment.measurement_count == 3
        assert assessment.measurement_revisions == 3
        assert assessment.status is not PreliminaryAssessmentStatus.PRELIMINARY_CANDIDATE
        assert EXAMPLE_MARKER in example.notes
    finally:
        database.close()


def test_main_window_exposes_portuguese_invented_example_action(tmp_path: Path) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    import pytest

    QtWidgets = pytest.importorskip("PySide6.QtWidgets", exc_type=ImportError)
    from swapmaster.ui.main_window import MainWindow

    application = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    database, projects, _, measurements = build_workspaces(tmp_path / "window.sqlite3")
    try:
        window = MainWindow(projects, measurements)
        assert window.example_button is not None
        assert window.example_button.text() == "Criar projeto de exemplo (inventado)"
        window.example_button.click()
        application.processEvents()
        assert projects.current_project is not None
        assert EXAMPLE_MARKER in projects.current_project.notes
        assert window.assessment_panel is not None
        assert window.assessment_panel.result_label.text() == "Dados insuficientes"
        assert window.findChild(QtWidgets.QLabel, "avisoSeguranca") is not None
        window.close()
    finally:
        database.close()
