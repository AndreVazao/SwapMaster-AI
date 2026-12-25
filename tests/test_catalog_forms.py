# ruff: noqa: I001
from __future__ import annotations

import pytest
from pathlib import Path

from swapmaster.application.catalog_forms import build_catalog_records
from swapmaster.application.project_workspace import ProjectWorkspace
from swapmaster.application.swap_project_service import SwapProjectService
from swapmaster.domain.catalog import PropulsionType
from swapmaster.domain.evidence import EvidenceLevel
from swapmaster.infrastructure.persistence.sqlite import SQLiteDatabase
from swapmaster.infrastructure.persistence.sqlite_projects import SQLiteSwapProjectRepository


EMPTY = {"evidence": "Desconhecido", "source": "", "notes": ""}


def data(**values: str) -> dict[str, str]:
    return {**EMPTY, **values}


@pytest.fixture
def workspace(tmp_path: Path):
    database = SQLiteDatabase(tmp_path / "catalogue.sqlite3")
    service = SwapProjectService(SQLiteSwapProjectRepository(database.connection))
    yield ProjectWorkspace(service)
    database.close()


def test_save_and_reopen_all_three_records_with_evidence(workspace: ProjectWorkspace) -> None:
    project = workspace.create_project("Projeto com registos")
    workspace.update_catalog_records(
        vehicle=data(manufacturer="Marca V", model="Modelo V", year="2001",
                     evidence="Documentado", source="Ficha técnica", notes="Ano indicado"),
        power_unit=data(manufacturer="Marca M", model="Modelo M", propulsion="Combustão",
                        mass="120,5", power="95,2", torque="180",
                        evidence="Medido", source="Balança e banco dinamométrico"),
        transmission=data(manufacturer="Marca C", model="Modelo C", mass="42",
                          torque="220", evidence="Desconhecido", source=""),
    )
    saved = workspace.save_current()
    workspace.open_project(project.identifier)
    loaded = workspace.current_project
    assert loaded == saved
    assert loaded is not None
    assert loaded.vehicle is not None
    assert loaded.vehicle.evidence.source == "Ficha técnica"
    assert loaded.power_unit is not None
    assert loaded.power_unit.mass_kg == 120.5
    assert loaded.power_unit.evidence.level is EvidenceLevel.CONFIRMED
    assert loaded.power_unit.evidence.method == "Balança e banco dinamométrico"
    assert loaded.transmission is not None
    assert loaded.transmission.evidence.level is EvidenceLevel.UNKNOWN
    assert loaded.transmission.evidence.source is None


def test_project_with_only_vehicle_is_valid(workspace: ProjectWorkspace) -> None:
    workspace.create_project("Só veículo")
    workspace.update_catalog_records(
        vehicle=data(manufacturer="Marca", model="Modelo", year="1999"),
        power_unit=EMPTY, transmission=EMPTY,
    )
    saved = workspace.save_current()
    assert saved.vehicle is not None
    assert saved.power_unit is None
    assert saved.transmission is None


def test_partial_record_is_rejected_without_changing_saved_project(
    workspace: ProjectWorkspace,
) -> None:
    project = workspace.create_project("Guardado")
    workspace.update_catalog_records(
        vehicle=data(manufacturer="Marca", model="Modelo", year="2000"),
        power_unit=EMPTY, transmission=EMPTY,
    )
    saved = workspace.save_current()
    with pytest.raises(ValueError, match="Motor incompleto: falta modelo"):
        workspace.update_catalog_records(
            vehicle=data(manufacturer="Outra", model="Outra", year="2001"),
            power_unit=data(manufacturer="Marca motor", propulsion="Elétrico"),
            transmission=EMPTY,
        )
    workspace.open_project(project.identifier)
    assert workspace.current_project == saved


def test_measured_evidence_requires_source_or_method() -> None:
    with pytest.raises(ValueError, match="fonte ou o método"):
        build_catalog_records(
            data(manufacturer="Marca", model="Modelo", year="2000", evidence="Medido"),
            EMPTY, EMPTY,
        )


def test_unknown_evidence_is_preserved_without_source() -> None:
    vehicle, _, _ = build_catalog_records(
        data(manufacturer="Marca", model="Modelo", year="2000",
             evidence="Desconhecido", source=""),
        EMPTY, EMPTY,
    )
    assert vehicle is not None
    assert vehicle.evidence.level is EvidenceLevel.UNKNOWN
    assert vehicle.evidence.source is None
    assert vehicle.evidence.method is None


def test_decimal_comma_is_accepted() -> None:
    _, motor, _ = build_catalog_records(
        EMPTY,
        data(manufacturer="Marca", model="Motor", propulsion="Elétrico",
             mass="12,5", power="1,5", torque="22,75"),
        EMPTY,
    )
    assert motor is not None
    assert motor.mass_kg == 12.5
    assert motor.power_kw == 1.5
    assert motor.torque_nm == 22.75


def test_invalid_numbers_and_year_are_rejected_in_portuguese() -> None:
    with pytest.raises(ValueError, match="número inteiro válido"):
        build_catalog_records(
            data(manufacturer="Marca", model="Modelo", year="20x0"), EMPTY, EMPTY
        )
    with pytest.raises(ValueError, match="superior a zero"):
        build_catalog_records(
            EMPTY,
            data(manufacturer="Marca", model="Motor", propulsion="Combustão", power="-1"),
            EMPTY,
        )
    with pytest.raises(ValueError, match="número válido"):
        build_catalog_records(
            EMPTY,
            data(manufacturer="Marca", model="Motor", propulsion="Combustão", mass="texto"),
            EMPTY,
        )


def test_blank_forms_mean_missing_records() -> None:
    assert build_catalog_records(EMPTY, EMPTY, EMPTY) == (None, None, None)


def test_identifiers_are_generated_and_not_form_fields() -> None:
    vehicle, motor, gearbox = build_catalog_records(
        data(manufacturer="V", model="V1", year="2000"),
        data(manufacturer="M", model="M1", propulsion="Híbrido"),
        data(manufacturer="C", model="C1"),
    )
    assert vehicle is not None and vehicle.identifier
    assert motor is not None and motor.identifier
    assert gearbox is not None and gearbox.identifier
    assert len({vehicle.identifier, motor.identifier, gearbox.identifier}) == 3
    assert motor.propulsion is PropulsionType.HYBRID


def test_selecting_evidence_alone_starts_a_record_and_requires_identity() -> None:
    with pytest.raises(ValueError, match="Veículo incompleto: falta marca, modelo, ano"):
        build_catalog_records(
            data(evidence="Documentado"), EMPTY, EMPTY
        )


def test_estimated_evidence_and_notes_are_preserved() -> None:
    vehicle, _, _ = build_catalog_records(
        data(manufacturer="Marca", model="Modelo", year="2000",
             evidence="Estimado", notes="Ano aproximado"),
        EMPTY, EMPTY,
    )
    assert vehicle is not None
    assert vehicle.evidence.level is EvidenceLevel.ESTIMATED
    assert vehicle.evidence.notes == "Ano aproximado"


