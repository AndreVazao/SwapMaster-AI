"""Deterministic, strict JSON interchange for complete swap projects."""

from __future__ import annotations

import json
from datetime import datetime
from math import isfinite
from typing import NoReturn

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

FORMAT_NAME = "swapmaster.swap-projects"
SCHEMA_VERSION = 1


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON object key: {key!r}.")
        result[key] = value
    return result


def _reject_constant(value: str) -> NoReturn:
    raise ValueError(f"Non-finite JSON number is not allowed: {value}.")


def _keys(value: object, expected: set[str], label: str) -> dict[str, object]:
    if not isinstance(value, dict) or set(value) != expected:
        raise ValueError(f"{label} must contain exactly these keys: {sorted(expected)}.")
    return value


def _text(value: object, label: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{label} must be text.")
    return value


def _optional_text(value: object, label: str) -> str | None:
    if value is not None and not isinstance(value, str):
        raise ValueError(f"{label} must be text or null.")
    return value


def _number(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        raise ValueError(f"{label} must be a finite number.")
    return float(value)


def _optional_number(value: object, label: str) -> float | None:
    if value is None:
        return None
    return _number(value, label)


def _evidence_to_dict(item: Evidence) -> dict[str, object]:
    return {
        "level": item.level.value,
        "source": item.source,
        "method": item.method,
        "notes": item.notes,
    }


def _evidence_from_dict(value: object, label: str) -> Evidence:
    data = _keys(value, {"level", "source", "method", "notes"}, label)
    return Evidence(
        EvidenceLevel(_text(data["level"], f"{label}.level")),
        _optional_text(data["source"], f"{label}.source"),
        _optional_text(data["method"], f"{label}.method"),
        _optional_text(data["notes"], f"{label}.notes"),
    )


def _envelope_to_dict(item: Envelope3D | None) -> object:
    if item is None:
        return None
    return {
        "length_mm": item.length_mm, "width_mm": item.width_mm,
        "height_mm": item.height_mm, "evidence": _evidence_to_dict(item.evidence),
    }


def _envelope_from_dict(value: object, label: str) -> Envelope3D | None:
    if value is None:
        return None
    data = _keys(value, {"length_mm", "width_mm", "height_mm", "evidence"}, label)
    return Envelope3D(
        _number(data["length_mm"], f"{label}.length_mm"),
        _number(data["width_mm"], f"{label}.width_mm"),
        _number(data["height_mm"], f"{label}.height_mm"),
        _evidence_from_dict(data["evidence"], f"{label}.evidence"),
    )


def _interface_to_dict(item: MechanicalInterface) -> dict[str, object]:
    return {
        "kind": item.kind.value,
        "identifier": item.identifier,
        "evidence": _evidence_to_dict(item.evidence),
    }


def _interface_from_dict(value: object, label: str) -> MechanicalInterface:
    data = _keys(value, {"kind", "identifier", "evidence"}, label)
    return MechanicalInterface(
        InterfaceKind(_text(data["kind"], f"{label}.kind")),
        _text(data["identifier"], f"{label}.identifier"),
        _evidence_from_dict(data["evidence"], f"{label}.evidence"),
    )


def _interfaces_from_dict(value: object, label: str) -> tuple[MechanicalInterface, ...]:
    if not isinstance(value, list):
        raise ValueError(f"{label} must be an array.")
    return tuple(
        _interface_from_dict(item, f"{label}[{index}]")
        for index, item in enumerate(value)
    )


def _vehicle_to_dict(item: VehiclePlatform | None) -> object:
    if item is None:
        return None
    return {
        "identifier": item.identifier, "manufacturer": item.manufacturer, "model": item.model,
        "model_year": item.model_year, "evidence": _evidence_to_dict(item.evidence),
        "engine_bay": _envelope_to_dict(item.engine_bay),
        "mounting_points": [
            {"identifier": point.identifier, "x_mm": point.x_mm, "y_mm": point.y_mm,
             "z_mm": point.z_mm, "coordinate_frame": point.coordinate_frame,
             "evidence": _evidence_to_dict(point.evidence)}
            for point in item.mounting_points
        ],
        "interfaces": [_interface_to_dict(value) for value in item.interfaces],
    }


def _vehicle_from_dict(value: object) -> VehiclePlatform | None:
    if value is None:
        return None
    data = _keys(value, {"identifier", "manufacturer", "model", "model_year", "evidence",
                         "engine_bay", "mounting_points", "interfaces"}, "vehicle")
    raw_points = data["mounting_points"]
    if not isinstance(raw_points, list):
        raise ValueError("vehicle.mounting_points must be an array.")
    points = []
    for index, raw in enumerate(raw_points):
        label = f"vehicle.mounting_points[{index}]"
        point = _keys(raw, {"identifier", "x_mm", "y_mm", "z_mm", "coordinate_frame",
                            "evidence"}, label)
        points.append(MountingPoint(
            _text(point["identifier"], f"{label}.identifier"),
            _number(point["x_mm"], f"{label}.x_mm"),
            _number(point["y_mm"], f"{label}.y_mm"),
            _number(point["z_mm"], f"{label}.z_mm"),
            _text(point["coordinate_frame"], f"{label}.coordinate_frame"),
            _evidence_from_dict(point["evidence"], f"{label}.evidence"),
        ))
    year = data["model_year"]
    if type(year) is not int:
        raise ValueError("vehicle.model_year must be an integer.")
    return VehiclePlatform(
        _text(data["identifier"], "vehicle.identifier"),
        _text(data["manufacturer"], "vehicle.manufacturer"),
        _text(data["model"], "vehicle.model"), year,
        _evidence_from_dict(data["evidence"], "vehicle.evidence"),
        _envelope_from_dict(data["engine_bay"], "vehicle.engine_bay"),
        tuple(points), _interfaces_from_dict(data["interfaces"], "vehicle.interfaces"),
    )


def _power_unit_to_dict(item: PowerUnit | None) -> object:
    if item is None:
        return None
    return {
        "identifier": item.identifier, "manufacturer": item.manufacturer, "model": item.model,
        "propulsion": item.propulsion.value, "evidence": _evidence_to_dict(item.evidence),
        "envelope": _envelope_to_dict(item.envelope), "mass_kg": item.mass_kg,
        "power_kw": item.power_kw, "torque_nm": item.torque_nm,
        "interfaces": [_interface_to_dict(value) for value in item.interfaces],
    }


def _power_unit_from_dict(value: object) -> PowerUnit | None:
    if value is None:
        return None
    data = _keys(value, {"identifier", "manufacturer", "model", "propulsion", "evidence",
                         "envelope", "mass_kg", "power_kw", "torque_nm", "interfaces"},
                 "power_unit")
    return PowerUnit(
        _text(data["identifier"], "power_unit.identifier"),
        _text(data["manufacturer"], "power_unit.manufacturer"),
        _text(data["model"], "power_unit.model"),
        PropulsionType(_text(data["propulsion"], "power_unit.propulsion")),
        _evidence_from_dict(data["evidence"], "power_unit.evidence"),
        _envelope_from_dict(data["envelope"], "power_unit.envelope"),
        _optional_number(data["mass_kg"], "power_unit.mass_kg"),
        _optional_number(data["power_kw"], "power_unit.power_kw"),
        _optional_number(data["torque_nm"], "power_unit.torque_nm"),
        _interfaces_from_dict(data["interfaces"], "power_unit.interfaces"),
    )


def _transmission_to_dict(item: Transmission | None) -> object:
    if item is None:
        return None
    return {
        "identifier": item.identifier, "manufacturer": item.manufacturer, "model": item.model,
        "evidence": _evidence_to_dict(item.evidence), "envelope": _envelope_to_dict(item.envelope),
        "mass_kg": item.mass_kg, "input_torque_limit_nm": item.input_torque_limit_nm,
        "interfaces": [_interface_to_dict(value) for value in item.interfaces],
    }


def _transmission_from_dict(value: object) -> Transmission | None:
    if value is None:
        return None
    data = _keys(value, {"identifier", "manufacturer", "model", "evidence", "envelope",
                         "mass_kg", "input_torque_limit_nm", "interfaces"}, "transmission")
    return Transmission(
        _text(data["identifier"], "transmission.identifier"),
        _text(data["manufacturer"], "transmission.manufacturer"),
        _text(data["model"], "transmission.model"),
        _evidence_from_dict(data["evidence"], "transmission.evidence"),
        _envelope_from_dict(data["envelope"], "transmission.envelope"),
        _optional_number(data["mass_kg"], "transmission.mass_kg"),
        _optional_number(data["input_torque_limit_nm"], "transmission.input_torque_limit_nm"),
        _interfaces_from_dict(data["interfaces"], "transmission.interfaces"),
    )


def _project_to_dict(item: SwapProject) -> dict[str, object]:
    return {
        "identifier": item.identifier, "name": item.name, "vehicle": _vehicle_to_dict(item.vehicle),
        "power_unit": _power_unit_to_dict(item.power_unit),
        "transmission": _transmission_to_dict(item.transmission), "notes": item.notes,
        "measurement_field_paths": list(item.measurement_field_paths),
        "created_at": item.created_at.isoformat(), "updated_at": item.updated_at.isoformat(),
    }


def export_swap_projects(projects: tuple[SwapProject, ...] | list[SwapProject]) -> str:
    """Return canonical JSON: stable ordering, keys and formatting."""
    ordered = tuple(sorted(projects, key=lambda item: item.identifier))
    identifiers = tuple(item.identifier for item in ordered)
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("Export contains duplicate project identifiers.")
    document = {"format": FORMAT_NAME, "schema_version": SCHEMA_VERSION,
                "projects": [_project_to_dict(item) for item in ordered]}
    encoded = json.dumps(
        document, ensure_ascii=False, allow_nan=False, indent=2, sort_keys=True
    )
    return encoded + "\n"


def import_swap_projects(payload: str) -> tuple[SwapProject, ...]:
    """Strictly validate schema, duplicate keys, timestamps and nested domain records."""
    if not isinstance(payload, str):
        raise ValueError("JSON payload must be text.")
    try:
        root = _keys(json.loads(payload, object_pairs_hook=_unique_object,
                                parse_constant=_reject_constant),
                     {"format", "schema_version", "projects"}, "Document")
        if root["format"] != FORMAT_NAME:
            raise ValueError("Unrecognized swap project export format.")
        if type(root["schema_version"]) is not int or root["schema_version"] != SCHEMA_VERSION:
            raise ValueError(
                f"Unsupported swap project schema version: {root['schema_version']!r}."
            )
        raw_projects = root["projects"]
        if not isinstance(raw_projects, list):
            raise ValueError("projects must be an array.")
        projects = []
        seen: set[str] = set()
        expected = {"identifier", "name", "vehicle", "power_unit", "transmission", "notes",
                    "measurement_field_paths", "created_at", "updated_at"}
        for index, raw in enumerate(raw_projects):
            label = f"projects[{index}]"
            data = _keys(raw, expected, label)
            identifier = _text(data["identifier"], f"{label}.identifier")
            if identifier in seen:
                raise ValueError(f"Duplicate project identifier: {identifier!r}.")
            seen.add(identifier)
            paths = data["measurement_field_paths"]
            if not isinstance(paths, list) or any(not isinstance(path, str) for path in paths):
                raise ValueError(f"{label}.measurement_field_paths must be an array of strings.")
            created = _text(data["created_at"], f"{label}.created_at")
            updated = _text(data["updated_at"], f"{label}.updated_at")
            projects.append(SwapProject(
                name=_text(data["name"], f"{label}.name"),
                vehicle=_vehicle_from_dict(data["vehicle"]),
                power_unit=_power_unit_from_dict(data["power_unit"]),
                transmission=_transmission_from_dict(data["transmission"]),
                notes=_text(data["notes"], f"{label}.notes"),
                measurement_field_paths=tuple(paths),
                identifier=identifier,
                created_at=datetime.fromisoformat(created),
                updated_at=datetime.fromisoformat(updated),
            ))
        return tuple(sorted(projects, key=lambda item: item.identifier))
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid swap project JSON: {error.msg}.") from error
    except (KeyError, TypeError, OverflowError) as error:
        raise ValueError(f"Invalid swap project export: {error}.") from error
    except ValueError as error:
        if str(error).startswith("Invalid swap project"):
            raise
        raise ValueError(f"Invalid swap project export: {error}") from error
