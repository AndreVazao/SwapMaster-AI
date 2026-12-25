"""Testable presentation logic for the desktop project workspace."""

from __future__ import annotations

from dataclasses import dataclass, replace

from swapmaster.application.catalog_forms import build_catalog_records
from swapmaster.application.swap_project_service import SwapProjectService
from swapmaster.domain.project import SwapProject


@dataclass(frozen=True, slots=True)
class ProjectListItem:
    """Small immutable projection used by the desktop project list."""

    identifier: str
    name: str
    updated_at: str


class ProjectWorkspace:
    """Coordinates project UI actions without depending on Qt or SQLite."""

    def __init__(self, service: SwapProjectService) -> None:
        self._service = service
        self._current: SwapProject | None = None

    @property
    def current_project(self) -> SwapProject | None:
        return self._current

    @property
    def has_open_project(self) -> bool:
        return self._current is not None

    def list_projects(self) -> tuple[ProjectListItem, ...]:
        return tuple(
            ProjectListItem(
                identifier=project.identifier,
                name=project.name,
                updated_at=project.updated_at.astimezone().strftime("%d/%m/%Y %H:%M"),
            )
            for project in self._service.list_projects()
        )

    def create_project(self, name: str) -> SwapProject:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Indique um nome para o projeto.")
        try:
            project = self._service.create(SwapProject(name=clean_name))
        except Exception as error:
            raise RuntimeError(f"Não foi possível criar o projeto: {error}") from error
        self._current = project
        return project

    def open_project(self, identifier: str) -> SwapProject:
        try:
            project = self._service.get(identifier)
        except Exception as error:
            raise RuntimeError(f"Não foi possível abrir o projeto: {error}") from error
        if project is None:
            raise ValueError("O projeto selecionado já não existe.")
        self._current = project
        return project

    def update_draft(self, *, name: str, notes: str) -> SwapProject:
        if self._current is None:
            raise ValueError("Abra ou crie primeiro um projeto.")
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("O nome do projeto é obrigatório.")
        self._current = replace(self._current, name=clean_name, notes=notes)
        return self._current

    def update_catalog_records(
        self,
        *,
        vehicle: dict[str, str],
        power_unit: dict[str, str],
        transmission: dict[str, str],
    ) -> SwapProject:
        """Validate all catalogue forms atomically before changing the draft."""
        if self._current is None:
            raise ValueError("Abra ou crie primeiro um projeto.")
        vehicle_record, power_record, transmission_record = build_catalog_records(
            vehicle, power_unit, transmission
        )
        self._current = replace(
            self._current,
            vehicle=vehicle_record,
            power_unit=power_record,
            transmission=transmission_record,
        )
        return self._current

    def link_measurement_field_path(self, field_path: str) -> SwapProject:
        """Associate a generated measurement path with the open project draft."""
        if self._current is None:
            raise ValueError("Abra primeiro um projeto.")
        clean_path = field_path.strip()
        if not clean_path:
            raise ValueError("O caminho interno da medição não pode estar vazio.")
        if clean_path not in self._current.measurement_field_paths:
            self._current = replace(
                self._current,
                measurement_field_paths=(
                    *self._current.measurement_field_paths, clean_path
                ),
            )
        return self._current

    def save_current(self) -> SwapProject:
        if self._current is None:
            raise ValueError("Não existe nenhum projeto aberto para guardar.")
        try:
            self._current = self._service.update(self._current)
        except Exception as error:
            raise RuntimeError(f"Não foi possível guardar o projeto: {error}") from error
        return self._current
