from __future__ import annotations

from pathlib import Path

import pytest

from swapmaster.application.project_workspace import ProjectWorkspace
from swapmaster.application.swap_project_service import SwapProjectService
from swapmaster.infrastructure.persistence.sqlite import SQLiteDatabase
from swapmaster.infrastructure.persistence.sqlite_projects import SQLiteSwapProjectRepository


@pytest.fixture
def workspace(tmp_path: Path):
    database = SQLiteDatabase(tmp_path / "workspace.sqlite3")
    service = SwapProjectService(SQLiteSwapProjectRepository(database.connection))
    yield ProjectWorkspace(service)
    database.close()


def test_create_list_open_and_save_project(workspace: ProjectWorkspace) -> None:
    created = workspace.create_project("  Conversão futura  ")
    assert created.name == "Conversão futura"
    assert len(workspace.list_projects()) == 1

    workspace.update_draft(name="Projeto revisto", notes="Notas guardadas.")
    saved = workspace.save_current()
    assert saved.name == "Projeto revisto"

    workspace.open_project(saved.identifier)
    assert workspace.current_project is not None
    assert workspace.current_project.name == "Projeto revisto"
    assert workspace.current_project.notes == "Notas guardadas."


def test_blank_project_name_is_rejected_without_losing_current_project(
    workspace: ProjectWorkspace,
) -> None:
    created = workspace.create_project("Projeto válido")
    with pytest.raises(ValueError, match="nome"):
        workspace.update_draft(name="  ", notes="não deve substituir")
    assert workspace.current_project == created


def test_empty_name_and_missing_project_are_clear_errors(workspace: ProjectWorkspace) -> None:
    with pytest.raises(ValueError, match="nome"):
        workspace.create_project("  ")
    with pytest.raises(ValueError, match="não existe"):
        workspace.open_project("missing-id")


def test_saved_project_survives_workspace_recreation(tmp_path: Path) -> None:
    path = tmp_path / "persistent.sqlite3"
    database = SQLiteDatabase(path)
    workspace = ProjectWorkspace(
        SwapProjectService(SQLiteSwapProjectRepository(database.connection))
    )
    project = workspace.create_project("Persistente")
    database.close()

    reopened = SQLiteDatabase(path)
    second = ProjectWorkspace(
        SwapProjectService(SQLiteSwapProjectRepository(reopened.connection))
    )
    assert second.open_project(project.identifier).name == "Persistente"
    reopened.close()
