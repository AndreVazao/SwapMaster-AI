"""Transactional SQLite repository for swap projects."""

from __future__ import annotations

import sqlite3
from datetime import datetime

from swapmaster.domain.project import SwapProject
from swapmaster.infrastructure.persistence.project_json import (
    export_swap_projects,
    import_swap_projects,
)
from swapmaster.infrastructure.persistence.sqlite import RepositoryConflictError


class SQLiteSwapProjectRepository:
    """Store versioned project records without exposing SQL to application callers."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def create(self, project: SwapProject) -> None:
        """Insert a new project; an existing identifier is always a conflict."""
        try:
            self._connection.execute("BEGIN IMMEDIATE")
            self._connection.execute(
                """INSERT INTO swap_projects
                (project_id, name, created_at, updated_at, payload) VALUES (?, ?, ?, ?, ?)""",
                (project.identifier, project.name, project.created_at.isoformat(),
                 project.updated_at.isoformat(), export_swap_projects((project,))),
            )
            self._connection.commit()
        except sqlite3.IntegrityError as error:
            self._connection.rollback()
            raise RepositoryConflictError(
                f"Project {project.identifier!r} already exists."
            ) from error
        except Exception:
            self._connection.rollback()
            raise

    def update(self, project: SwapProject) -> None:
        """Update an existing project, preserving its original creation timestamp."""
        try:
            self._connection.execute("BEGIN IMMEDIATE")
            row = self._connection.execute(
                "SELECT created_at, updated_at FROM swap_projects WHERE project_id = ?",
                (project.identifier,),
            ).fetchone()
            if row is None:
                raise RepositoryConflictError(f"Project {project.identifier!r} does not exist.")
            if str(row["created_at"]) != project.created_at.isoformat():
                raise RepositoryConflictError("Project creation timestamp is immutable.")
            stored_updated_at = datetime.fromisoformat(str(row["updated_at"]))
            if project.updated_at < stored_updated_at:
                raise RepositoryConflictError("Project update timestamp cannot move backwards.")
            self._connection.execute(
                """UPDATE swap_projects SET name = ?, updated_at = ?, payload = ?
                WHERE project_id = ?""",
                (project.name, project.updated_at.isoformat(),
                 export_swap_projects((project,)), project.identifier),
            )
            self._connection.commit()
        except Exception:
            self._connection.rollback()
            raise

    def get(self, identifier: str) -> SwapProject | None:
        row = self._connection.execute(
            "SELECT payload FROM swap_projects WHERE project_id = ?", (identifier,)
        ).fetchone()
        if row is None:
            return None
        projects = import_swap_projects(str(row["payload"]))
        if len(projects) != 1 or projects[0].identifier != identifier:
            raise RuntimeError("Stored project payload does not match its database key.")
        return projects[0]

    def list_projects(self) -> tuple[SwapProject, ...]:
        rows = self._connection.execute(
            "SELECT payload FROM swap_projects ORDER BY updated_at DESC, project_id ASC"
        ).fetchall()
        projects = []
        for row in rows:
            decoded = import_swap_projects(str(row["payload"]))
            if len(decoded) != 1:
                raise RuntimeError("Stored project payload must contain exactly one project.")
            projects.append(decoded[0])
        return tuple(projects)

    def import_projects(self, projects: tuple[SwapProject, ...]) -> None:
        """Insert a whole import batch atomically; any identifier collision aborts all rows."""
        if not projects:
            raise ValueError("At least one project is required.")
        identifiers = tuple(item.identifier for item in projects)
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("Import contains duplicate project identifiers.")
        try:
            self._connection.execute("BEGIN IMMEDIATE")
            for identifier in identifiers:
                if self._connection.execute(
                    "SELECT 1 FROM swap_projects WHERE project_id = ?", (identifier,)
                ).fetchone() is not None:
                    raise RepositoryConflictError(
                        f"Project {identifier!r} already exists; import never overwrites."
                    )
            for project in projects:
                self._connection.execute(
                    """INSERT INTO swap_projects
                    (project_id, name, created_at, updated_at, payload) VALUES (?, ?, ?, ?, ?)""",
                    (project.identifier, project.name, project.created_at.isoformat(),
                     project.updated_at.isoformat(), export_swap_projects((project,))),
                )
            self._connection.commit()
        except Exception:
            self._connection.rollback()
            raise
