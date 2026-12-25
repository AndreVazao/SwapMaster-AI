from __future__ import annotations

# ruff: noqa: I001

import os
from pathlib import Path
from typing import cast

import pytest

from swapmaster.application.measurement_workspace import ProjectMeasurementWorkspace
from swapmaster.application.project_workspace import ProjectWorkspace
from swapmaster.application.preliminary_assessment import (
    PreliminaryAssessmentStatus,
    ProjectPreliminaryAssessmentWorkspace,
    assess_project,
)
from swapmaster.domain.catalog import (
    InterfaceKind,
    MechanicalInterface,
    PowerUnit,
    PropulsionType,
    Transmission,
    VehiclePlatform,
)
from swapmaster.domain.dimensions import Envelope3D
from swapmaster.domain.evidence import Evidence, EvidenceLevel
from swapmaster.domain.project import SwapProject


CONFIRMED = Evidence(EvidenceLevel.CONFIRMED, source="documento de ensaio validado")
DOCUMENTED = Evidence(EvidenceLevel.DOCUMENTED, source="documento técnico")
UNKNOWN = Evidence(EvidenceLevel.UNKNOWN)


class NoMeasurements:
    def list_measurements(self) -> tuple[()]:
        return ()

    def get_history(self, field_path: str) -> object:
        raise AssertionError(f"Não era esperado histórico para {field_path}")


class ProjectSource:
    def __init__(self, project: SwapProject | None) -> None:
        self.current_project = project


def complete_project(evidence: Evidence = CONFIRMED) -> SwapProject:
    vehicle = VehiclePlatform(
        "vehicle-test",
        "Fabricante teste",
        "Plataforma teste",
        2020,
        evidence,
        engine_bay=Envelope3D(800.0, 700.0, 600.0, evidence),
    )
    engine = PowerUnit(
        "engine-test",
        "Fabricante teste",
        "Motor teste",
        PropulsionType.COMBUSTION,
        evidence,
        envelope=Envelope3D(700.0, 600.0, 500.0, evidence),
        torque_nm=200.0,
        interfaces=(
            MechanicalInterface(
                InterfaceKind.BELLHOUSING, "interface-teste", evidence
            ),
        ),
    )
    transmission = Transmission(
        "gearbox-test",
        "Fabricante teste",
        "Caixa teste",
        evidence,
        input_torque_limit_nm=250.0,
        interfaces=(
            MechanicalInterface(
                InterfaceKind.BELLHOUSING, "interface-teste", evidence
            ),
        ),
    )
    return SwapProject(
        name="Projeto de ensaio",
        vehicle=vehicle,
        power_unit=engine,
        transmission=transmission,
    )


def test_empty_project_is_insufficient_with_plain_portuguese_reasons() -> None:
    result = assess_project(
        SwapProject(name="Projeto vazio"),
        cast(ProjectMeasurementWorkspace, NoMeasurements()),
    )
    assert result.status is PreliminaryAssessmentStatus.INSUFFICIENT_DATA
    joined = " ".join(result.reasons)
    assert "Veículo: registo em falta" in joined
    assert "Motor: registo em falta" in joined
    assert "Caixa: registo em falta" in joined
    assert "Dados insuficientes" == result.status.value
    assert "unknown" not in joined
    assert "confirmed" not in joined


def test_three_records_without_dimensions_or_interfaces_are_insufficient() -> None:
    vehicle = VehiclePlatform("v", "Marca", "Modelo", 2020, DOCUMENTED)
    engine = PowerUnit("e", "Marca", "Motor", PropulsionType.COMBUSTION, DOCUMENTED)
    gearbox = Transmission("t", "Marca", "Caixa", DOCUMENTED)
    project = SwapProject(
        name="Registos sem dimensões",
        vehicle=vehicle,
        power_unit=engine,
        transmission=gearbox,
    )
    result = assess_project(project, cast(ProjectMeasurementWorkspace, NoMeasurements()))
    assert result.status is PreliminaryAssessmentStatus.INSUFFICIENT_DATA
    joined = " ".join(result.reasons)
    assert "dimensões declaradas do espaço do compartimento do veículo" in joined
    assert "dimensões externas declaradas do motor" in joined
    assert "interface do lado do motor" in joined
    assert "interface do lado da caixa" in joined
    assert "não se presumem dimensões nem interfaces" in joined


def test_unknown_evidence_is_named_in_portuguese_and_requires_review() -> None:
    project = complete_project(UNKNOWN)
    result = assess_project(project, cast(ProjectMeasurementWorkspace, NoMeasurements()))
    assert result.status is PreliminaryAssessmentStatus.ENGINEERING_REVIEW
    joined = " ".join(result.reasons)
    assert "Veículo: tem origem desconhecida" in joined
    assert "Motor: tem origem desconhecida" in joined
    assert "Caixa: tem origem desconhecida" in joined
    assert "unknown" not in joined
    assert "confirmed" not in joined


def test_complete_dimensions_still_require_review_for_unassessed_criteria() -> None:
    project = complete_project()
    result = assess_project(project, cast(ProjectMeasurementWorkspace, NoMeasurements()))
    assert result.status is PreliminaryAssessmentStatus.ENGINEERING_REVIEW
    joined = " ".join(result.reasons)
    assert "geometria dos pontos de fixação" in joined
    assert "posição instalada da caixa" in joined
    assert "volume de acondicionamento" in joined
    assert result.status is not PreliminaryAssessmentStatus.PRELIMINARY_CANDIDATE


def test_workspace_without_open_project_is_insufficient() -> None:
    workspace = ProjectPreliminaryAssessmentWorkspace(
        cast(ProjectWorkspace, ProjectSource(None)),
        cast(ProjectMeasurementWorkspace, NoMeasurements()),
    )
    result = workspace.evaluate()
    assert result.status is PreliminaryAssessmentStatus.INSUFFICIENT_DATA
    assert "Abra um projeto" in result.reasons[0]


def test_main_window_displays_portuguese_preliminary_assessment_panel(
    tmp_path: Path,
) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QtWidgets = pytest.importorskip("PySide6.QtWidgets", exc_type=ImportError)
    from swapmaster.application.measurement_service import MeasurementService
    from swapmaster.application.measurement_workspace import ProjectMeasurementWorkspace
    from swapmaster.application.swap_project_service import SwapProjectService
    from swapmaster.infrastructure.persistence.sqlite import (
        SQLiteDatabase,
        SQLiteMeasurementRepository,
    )
    from swapmaster.infrastructure.persistence.sqlite_projects import (
        SQLiteSwapProjectRepository,
    )
    from swapmaster.ui.main_window import MainWindow

    application = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    database = SQLiteDatabase(tmp_path / "assessment-window.sqlite3")
    try:
        projects = ProjectWorkspace(
            SwapProjectService(SQLiteSwapProjectRepository(database.connection))
        )
        projects.create_project("Projeto vazio")
        measurement_service = MeasurementService(
            SQLiteMeasurementRepository(database.connection)
        )
        measurement_workspace = ProjectMeasurementWorkspace(
            projects, measurement_service
        )
        window = MainWindow(projects, measurement_workspace)
        window.show()
        application.processEvents()

        assert window.assessment_panel is not None
        assert window.assessment_panel.result_label.text() == "Dados insuficientes"
        assert window.assessment_panel.findChild(
            QtWidgets.QListWidget, "razoesPrimeiraAvaliacao"
        ) is not None
        assert "Não prova segurança, legalidade" in window.assessment_panel.disclaimer.text()
        assert window.findChild(QtWidgets.QLabel, "avisoSeguranca") is not None
        window.close()
    finally:
        database.close()
