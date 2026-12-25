"""Deterministic, explicitly fictional demonstration project creation."""

from __future__ import annotations

from dataclasses import dataclass

from swapmaster.application.measurement_workspace import ProjectMeasurementWorkspace
from swapmaster.application.project_workspace import ProjectWorkspace
from swapmaster.domain.project import SwapProject

EXAMPLE_NAME = "EXEMPLO INVENTADO — não é um carro real"
EXAMPLE_MARKER = "SWAPMASTER_EXEMPLO_INVENTADO_V1"
INVENTED_NOTE = "dados inventados para demonstração; não representam um veículo real"


@dataclass(frozen=True, slots=True)
class ExampleProjectResult:
    project: SwapProject
    reused: bool


def create_or_open_example_project(
    projects: ProjectWorkspace,
    measurements: ProjectMeasurementWorkspace,
) -> ExampleProjectResult:
    """Create the fictional example once; subsequent calls reopen the marked project."""
    existing_names = {item.name for item in projects.list_projects()}
    for item in projects.list_projects():
        candidate = projects.open_project(item.identifier)
        if EXAMPLE_MARKER in candidate.notes:
            _ensure_example_measurements(projects, measurements)
            current = projects.current_project
            if current is None:
                raise RuntimeError("O projeto de exemplo deixou de estar aberto.")
            return ExampleProjectResult(current, reused=True)

    name = EXAMPLE_NAME
    suffix = 2
    while name in existing_names:
        name = f"{EXAMPLE_NAME} ({suffix})"
        suffix += 1

    projects.create_project(name)
    projects.update_draft(
        name=name,
        notes=(
            f"{EXAMPLE_MARKER}\n"
            "Projeto exclusivamente demonstrativo. Todos os nomes e valores deste "
            "projeto são fictícios e servem apenas para mostrar como o SwapMaster AI "
            "funciona. Não descrevem qualquer carro, motor ou caixa real.\n"
            f"{INVENTED_NOTE}."
        ),
    )
    projects.update_catalog_records(
        vehicle={
            "manufacturer": "Marca Exemplo",
            "model": "Modelo Inventado",
            "year": "2025",
            "evidence": "Estimado",
            "source": INVENTED_NOTE,
            "notes": INVENTED_NOTE,
        },
        power_unit={
            "manufacturer": "Fabricante Fictício",
            "model": "Motor Demonstração X",
            "propulsion": "Combustão",
            "evidence": "Estimado",
            "source": INVENTED_NOTE,
            "notes": INVENTED_NOTE,
        },
        transmission={
            "manufacturer": "Oficina Imaginária",
            "model": "Caixa Inventada Z",
            "evidence": "Estimado",
            "source": INVENTED_NOTE,
            "notes": INVENTED_NOTE,
        },
    )
    projects.save_current()
    _ensure_example_measurements(projects, measurements)
    current = projects.current_project
    if current is None:
        raise RuntimeError("Não foi possível manter o projeto de exemplo aberto.")
    return ExampleProjectResult(current, reused=False)


def _ensure_example_measurements(
    projects: ProjectWorkspace,
    measurements: ProjectMeasurementWorkspace,
) -> None:
    project = projects.current_project
    if project is None:
        raise ValueError("Abra primeiro o projeto de exemplo.")
    examples = (
        ("Comprimento ilustrativo do compartimento", "999", "mm"),
        ("Massa ilustrativa do motor", "123", "kg"),
        ("Binário ilustrativo do motor", "88", "Nm"),
    )
    suffixes = (
        "comprimento_ilustrativo_do_compartimento",
        "massa_ilustrativa_do_motor",
        "binario_ilustrativo_do_motor",
    )
    for (description, value, unit), suffix in zip(examples, suffixes, strict=True):
        expected_path = f"project.{project.identifier}.measurements.{suffix}"
        if expected_path in project.measurement_field_paths:
            try:
                measurements.get_history(expected_path)
                continue
            except ValueError:
                pass
        measurements.record_measurement(
            description=description,
            value=value,
            unit=unit,
            evidence="Estimado",
            source_or_method=INVENTED_NOTE,
            notes=INVENTED_NOTE,
        )
        project = projects.current_project
        if project is None:
            raise RuntimeError("O projeto de exemplo deixou de estar aberto.")
