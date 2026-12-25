from __future__ import annotations

from pathlib import Path

import pytest

from swapmaster.application.measurement_service import MeasurementService
from swapmaster.application.measurement_workspace import ProjectMeasurementWorkspace
from swapmaster.application.project_workspace import ProjectWorkspace
from swapmaster.application.swap_project_service import SwapProjectService
from swapmaster.infrastructure.persistence.sqlite import (
    SQLiteDatabase,
    SQLiteMeasurementRepository,
)
from swapmaster.infrastructure.persistence.sqlite_projects import SQLiteSwapProjectRepository


@pytest.fixture
def services(tmp_path: Path):
    database_path = tmp_path / "measurements.sqlite3"
    database = SQLiteDatabase(database_path)
    projects = ProjectWorkspace(
        SwapProjectService(SQLiteSwapProjectRepository(database.connection))
    )
    measurements = MeasurementService(SQLiteMeasurementRepository(database.connection))
    projects.create_project("Projeto de medições")
    workspace = ProjectMeasurementWorkspace(projects, measurements)
    yield database_path, database, projects, measurements, workspace
    database.close()


def measured(**overrides: str) -> dict[str, str]:
    return {
        "description": "Comprimento do compartimento do motor",
        "value": "520,5",
        "unit": "mm",
        "uncertainty": "0,5",
        "evidence": "Medido",
        "source_or_method": "Fita métrica calibrada",
        "notes": "Medição de referência",
        **overrides,
    }


def test_measurement_is_saved_and_history_survives_database_reopen(services) -> None:
    path, database, projects, measurements, workspace = services
    history = workspace.record_measurement(**measured())
    field_path = history.field_path
    assert history.current.value == 520.5
    assert projects.current_project is not None
    assert field_path in projects.current_project.measurement_field_paths
    database.close()

    reopened = SQLiteDatabase(path)
    try:
        project_service = SwapProjectService(SQLiteSwapProjectRepository(reopened.connection))
        project_workspace = ProjectWorkspace(project_service)
        project_workspace.open_project(projects.current_project.identifier)
        measurement_service = MeasurementService(
            SQLiteMeasurementRepository(reopened.connection)
        )
        measurement_workspace = ProjectMeasurementWorkspace(
            project_workspace, measurement_service
        )
        restored = measurement_workspace.get_history(field_path)
        assert len(restored.revisions) == 1
        assert restored.current.value == 520.5
        assert restored.current.evidence.method == "Fita métrica calibrada"
        assert restored.current.uncertainty == 0.5
    finally:
        reopened.close()


def test_correction_appends_revision_and_preserves_original(services) -> None:
    _, _, _, _, workspace = services
    first = workspace.record_measurement(**measured())
    second = workspace.record_measurement(**measured(value="521,0", notes="Valor corrigido"))
    assert first.revisions[0].value == 520.5
    assert len(second.revisions) == 2
    assert second.revisions[0] == first.revisions[0]
    assert second.revisions[1].value == 521.0
    assert second.revisions[1].revision == 2


def test_decimal_comma_is_accepted_for_value_and_uncertainty(services) -> None:
    _, _, _, _, workspace = services
    history = workspace.record_measurement(**measured(value="1,25", uncertainty="0,05"))
    assert history.current.value == 1.25
    assert history.current.uncertainty == 0.05


def test_invalid_measurement_is_rejected_in_portuguese_without_overwriting(services) -> None:
    _, _, _, _, workspace = services
    original = workspace.record_measurement(**measured())
    with pytest.raises(ValueError, match="número válido"):
        workspace.record_measurement(**measured(value="texto"))
    with pytest.raises(ValueError, match="não negativo"):
        workspace.record_measurement(**measured(uncertainty="-1"))
    current = workspace.get_history(original.field_path)
    assert current == original


def test_measured_requires_source_and_unknown_cannot_claim_a_value(services) -> None:
    _, _, _, _, workspace = services
    with pytest.raises(ValueError, match="fonte ou o método"):
        workspace.record_measurement(**measured(source_or_method=""))
    with pytest.raises(ValueError, match="desconhecida"):
        workspace.record_measurement(
            **measured(value="1", uncertainty="", evidence="Desconhecido",
                       source_or_method="")
        )


def test_list_and_missing_items_use_only_project_linked_paths(services) -> None:
    _, _, _, _, workspace = services
    history = workspace.record_measurement(**measured())
    items = workspace.list_measurements()
    assert len(items) == 1
    assert items[0].field_path == history.field_path
    assert items[0].revisions == 1
    gaps = workspace.missing_items()
    assert any("Veículo" in item.description for item in gaps)
    assert any("Motor" in item.description for item in gaps)
    assert any("Caixa" in item.description for item in gaps)


def test_empty_project_reports_missing_data_without_inventing_dimensions(services) -> None:
    _, _, _, _, workspace = services
    gaps = workspace.missing_items()
    descriptions = " ".join(item.description for item in gaps)
    assert any("Veículo" in item.description for item in gaps)
    assert "não define uma lista" in descriptions
    assert "não são presumidas dimensões nem interfaces" in descriptions


def test_unknown_measurement_is_recorded_without_value_or_source(services) -> None:
    _, _, _, _, workspace = services
    history = workspace.record_measurement(
        description="Distância entre interfaces",
        value="",
        unit="mm",
        uncertainty="",
        evidence="Desconhecido",
        source_or_method="",
    )
    assert history.current.value is None
    assert history.current.evidence.level.value == "unknown"
    assert any("origem desconhecida" in item.description for item in workspace.missing_items())


def test_existing_measurement_unit_cannot_be_changed(services) -> None:
    _, _, _, _, workspace = services
    workspace.record_measurement(**measured())
    with pytest.raises(ValueError, match="unidade desta medição não pode ser alterada"):
        workspace.record_measurement(**measured(unit="kg"))
