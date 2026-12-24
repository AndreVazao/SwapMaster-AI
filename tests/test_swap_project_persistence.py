from dataclasses import replace
from datetime import UTC, datetime

import pytest

from swapmaster.application.swap_project_service import SwapProjectService
from swapmaster.domain.catalog import (
    InterfaceKind,
    MechanicalInterface,
    MountingPoint,
    PowerUnit,
    PropulsionType,
    Transmission,
    VehiclePlatform,
)
from swapmaster.domain.dimensions import Envelope3D
from swapmaster.domain.evidence import Evidence, EvidenceLevel
from swapmaster.domain.project import SwapProject
from swapmaster.infrastructure.persistence.project_json import (
    export_swap_projects,
    import_swap_projects,
)
from swapmaster.infrastructure.persistence.sqlite import RepositoryConflictError, SQLiteDatabase
from swapmaster.infrastructure.persistence.sqlite_projects import SQLiteSwapProjectRepository

CONFIRMED = Evidence(EvidenceLevel.CONFIRMED, source="Workshop measurement sheet")
UNKNOWN = Evidence(EvidenceLevel.UNKNOWN)


def make_project(identifier: str = "project-001") -> SwapProject:
    vehicle = VehiclePlatform(
        "vehicle-01", "Example", "Platform", 1998, CONFIRMED,
        Envelope3D(1800.0, 900.0, 800.0, CONFIRMED),
        (MountingPoint("left", 10.0, 20.0, 30.0, "vehicle-datum", CONFIRMED),),
        (MechanicalInterface(InterfaceKind.ENGINE_MOUNT, "MOUNT-A", CONFIRMED),),
    )
    power_unit = PowerUnit(
        "engine-01", "Example", "Motor", PropulsionType.COMBUSTION, CONFIRMED,
        Envelope3D(700.0, 600.0, 650.0, CONFIRMED), 180.0, 120.0, 250.0,
        (MechanicalInterface(InterfaceKind.BELLHOUSING, "PATTERN-A", UNKNOWN),),
    )
    transmission = Transmission("gearbox-01", "Example", "Gearbox", CONFIRMED)
    timestamp = datetime(2026, 12, 24, 10, 0, tzinfo=UTC)
    return SwapProject(
        name="Project test", vehicle=vehicle, power_unit=power_unit,
        transmission=transmission, notes="Original notes",
        measurement_field_paths=("vehicle.engine_bay.length",),
        identifier=identifier, created_at=timestamp, updated_at=timestamp,
    )


def make_service(tmp_path):
    database = SQLiteDatabase(tmp_path / "projects.sqlite")
    repository = SQLiteSwapProjectRepository(database.connection)
    return database, repository, SwapProjectService(repository)


def test_project_create_reopen_and_preserve_nested_evidence_and_unknowns(tmp_path):
    database, repository, service = make_service(tmp_path)
    original = make_project()
    service.create(original)
    database.close()
    reopened = SQLiteDatabase(tmp_path / "projects.sqlite")
    loaded = SQLiteSwapProjectRepository(reopened.connection).get(original.identifier)
    assert loaded == original
    assert loaded is not None
    assert loaded.power_unit is not None
    assert loaded.power_unit.interfaces[0].evidence.level is EvidenceLevel.UNKNOWN
    assert loaded.vehicle is not None
    assert loaded.vehicle.mounting_points[0].evidence == CONFIRMED
    assert loaded.power_unit.interfaces[0].evidence == UNKNOWN
    reopened.close()


def test_service_lists_and_updates_projects(tmp_path):
    database, _, service = make_service(tmp_path)
    original = make_project()
    service.create(original)
    updated = service.update(replace(original, name="Updated project", notes="Updated notes"))
    assert updated.name == "Updated project"
    assert updated.created_at == original.created_at
    assert updated.updated_at >= original.updated_at
    assert service.get(original.identifier) == updated
    assert service.list_projects() == (updated,)
    database.close()


def test_project_json_is_deterministic_and_round_trips_full_models():
    first = make_project("project-b")
    second = make_project("project-a")
    encoded = export_swap_projects((first, second))
    assert encoded == export_swap_projects((second, first))
    assert import_swap_projects(encoded) == (second, first)


def test_import_conflict_does_not_overwrite_existing_project(tmp_path):
    database, _, service = make_service(tmp_path)
    existing = make_project()
    service.create(existing)
    incoming = replace(existing, name="Should not replace")
    payload = export_swap_projects((incoming,))
    with pytest.raises(RepositoryConflictError, match="never overwrites"):
        service.import_json(payload)
    assert service.get(existing.identifier) == existing
    database.close()


def test_invalid_project_json_is_rejected():
    with pytest.raises(ValueError, match="Invalid swap project JSON"):
        import_swap_projects("{not json")
    with pytest.raises(ValueError, match="Duplicate JSON object key"):
        import_swap_projects('{"format":"swapmaster.swap-projects","format":"x","schema_version":1,"projects":[]}')


def test_project_without_power_unit_or_transmission_is_valid(tmp_path):
    database, _, service = make_service(tmp_path)
    project = SwapProject(name="Incomplete project", identifier="empty-01")
    service.create(project)
    assert service.get("empty-01") == project
    assert service.list_projects() == (project,)
    database.close()


def test_import_batch_is_atomic_when_one_identifier_conflicts(tmp_path):
    database, _, service = make_service(tmp_path)
    existing = make_project("existing")
    service.create(existing)
    incoming = (make_project("new-project"), make_project("existing"))
    with pytest.raises(RepositoryConflictError):
        service.import_json(export_swap_projects(incoming))
    assert service.get("new-project") is None
    database.close()



def test_backup_and_validated_restore_include_swap_projects(tmp_path):
    source_path = tmp_path / "source.sqlite"
    backup_path = tmp_path / "backup.sqlite"
    restored_path = tmp_path / "restored.sqlite"
    database = SQLiteDatabase(source_path)
    repository = SQLiteSwapProjectRepository(database.connection)
    project = make_project()
    repository.create(project)
    database.backup_to(backup_path)
    database.close()
    SQLiteDatabase.restore_from(backup_path, restored_path)
    restored = SQLiteDatabase(restored_path)
    assert SQLiteSwapProjectRepository(restored.connection).get(project.identifier) == project
    restored.close()
