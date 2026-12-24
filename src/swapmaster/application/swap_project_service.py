"""Application use cases for swap-project lifecycle and JSON interchange."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import Protocol

from swapmaster.domain.project import SwapProject
from swapmaster.infrastructure.persistence.project_json import (
    export_swap_projects,
    import_swap_projects,
)


class SwapProjectRepository(Protocol):
    """Persistence contract consumed by the swap-project application service."""

    def create(self, project: SwapProject) -> None: ...
    def update(self, project: SwapProject) -> None: ...
    def get(self, identifier: str) -> SwapProject | None: ...
    def list_projects(self) -> tuple[SwapProject, ...]: ...
    def import_projects(self, projects: tuple[SwapProject, ...]) -> None: ...


class SwapProjectService:
    """Expose project operations without coupling the future UI to SQLite."""

    def __init__(self, repository: SwapProjectRepository) -> None:
        self._repository = repository

    def create(self, project: SwapProject) -> SwapProject:
        self._repository.create(project)
        return project

    def get(self, identifier: str) -> SwapProject | None:
        if not identifier.strip():
            raise ValueError("Project identifier cannot be empty.")
        return self._repository.get(identifier)

    def list_projects(self) -> tuple[SwapProject, ...]:
        return self._repository.list_projects()

    def update(self, project: SwapProject) -> SwapProject:
        existing = self._repository.get(project.identifier)
        if existing is None:
            raise ValueError(f"Project {project.identifier!r} does not exist.")
        if project.created_at != existing.created_at:
            raise ValueError("Project creation timestamp is immutable.")
        updated = replace(project, updated_at=datetime.now(UTC))
        self._repository.update(updated)
        return updated

    def export_json(self) -> str:
        return export_swap_projects(self._repository.list_projects())

    def import_json(self, payload: str) -> tuple[SwapProject, ...]:
        projects = import_swap_projects(payload)
        if projects:
            self._repository.import_projects(projects)
        return projects
