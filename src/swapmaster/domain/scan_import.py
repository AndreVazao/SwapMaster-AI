"""Strict CSV point-cloud import with explicit frame, unit and uncertainty metadata."""
from __future__ import annotations

import csv
from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum
from io import StringIO
from math import isfinite

from swapmaster.domain.evidence import Evidence, EvidenceLevel


class ScanLengthUnit(StrEnum):
    MILLIMETRE = "mm"
    CENTIMETRE = "cm"
    METRE = "m"
    INCH = "in"


class ScanImportStatus(StrEnum):
    READY_FOR_ENGINEERING_REVIEW = "ready_for_engineering_review"
    REVIEW_REQUIRED = "review_required_uncertainty_missing"


class ScanImportError(ValueError):
    """Raised when point-cloud CSV content cannot be imported safely."""


@dataclass(frozen=True, slots=True)
class ScanPoint:
    point_id: str
    coordinates_mm: tuple[float, float, float]
    uncertainty_mm: tuple[float, float, float] | None = None

    def __post_init__(self) -> None:
        if not self.point_id.strip():
            raise ValueError("Point ID must be non-empty.")
        if not all(isfinite(value) for value in self.coordinates_mm):
            raise ValueError("Point coordinates must be finite.")
        if self.uncertainty_mm is not None and any(
            not isfinite(value) or value < 0 for value in self.uncertainty_mm
        ):
            raise ValueError("Point uncertainty must be finite and non-negative.")


@dataclass(frozen=True, slots=True)
class ScanDataset:
    source_name: str
    coordinate_frame: str
    source_unit: ScanLengthUnit
    points: tuple[ScanPoint, ...]
    status: ScanImportStatus
    evidence: Evidence
    notes: tuple[str, ...]


_UNIT_TO_MM = {
    ScanLengthUnit.MILLIMETRE: 1.0,
    ScanLengthUnit.CENTIMETRE: 10.0,
    ScanLengthUnit.METRE: 1000.0,
    ScanLengthUnit.INCH: 25.4,
}


def _header_name(value: str) -> str:
    name = value.strip().lower().replace(" ", "_")
    for suffix in ("_mm", "_cm", "_in", "_m"):
        if name.endswith(suffix):
            name = name[: -len(suffix)]
            break
    return name


def _header_unit(value: str) -> str | None:
    name = value.strip().lower().replace(" ", "_")
    for suffix in ("_mm", "_cm", "_in", "_m"):
        if name.endswith(suffix):
            return suffix[1:]
    return None


def _float_cell(value: str, line_number: int, field: str) -> float:
    try:
        parsed = float(value.strip())
    except ValueError as exc:
        raise ScanImportError(f"Line {line_number}: invalid numeric value for {field}.") from exc
    if not isfinite(parsed):
        raise ScanImportError(f"Line {line_number}: {field} must be finite.")
    return parsed


def import_scan_csv(
    csv_text: str,
    *,
    source_name: str,
    coordinate_frame: str,
    unit: ScanLengthUnit,
    max_points: int = 500_000,
) -> ScanDataset:
    """Import XYZ CSV text, convert to millimetres and preserve optional uncertainty.

    Accepted headers include X/Y/Z or X_MM/Y_MM/Z_MM, optional ID/POINT_ID,
    and either scalar uncertainty or axis-wise uncertainty fields. Headerless
    input is strictly three numeric coordinate columns. No registration,
    calibration, filtering or outlier rejection is performed.
    """
    if not source_name.strip():
        raise ScanImportError("source_name must be non-empty.")
    if not coordinate_frame.strip():
        raise ScanImportError("coordinate_frame must be non-empty.")
    if not isinstance(unit, ScanLengthUnit):
        raise ScanImportError("unit must be an explicit ScanLengthUnit.")
    if not isinstance(max_points, int) or isinstance(max_points, bool) or max_points < 1:
        raise ScanImportError("max_points must be a positive integer.")
    reader = csv.reader(StringIO(csv_text))
    first_row: list[str] | None = None
    first_line = 0
    for row in reader:
        if row and any(cell.strip() for cell in row):
            first_row = row
            first_line = reader.line_num
            break
    if first_row is None:
        raise ScanImportError("CSV contains no data rows.")
    first_names = [_header_name(cell) for cell in first_row]
    header_detected = all(name in first_names for name in ("x", "y", "z"))
    if header_detected:
        if len(first_names) != len(set(first_names)):
            raise ScanImportError("CSV header contains duplicate column names.")
        declared_units = {
            suffix
            for raw, name in zip(first_row, first_names, strict=True)
            if name in {
                "x", "y", "z", "u", "uncertainty", "sigma",
                "ux", "uy", "uz", "uncertainty_x", "uncertainty_y",
                "uncertainty_z", "sigma_x", "sigma_y", "sigma_z",
            }
            for suffix in (_header_unit(raw),)
            if suffix is not None
        }
        if declared_units and declared_units != {unit.value}:
            raise ScanImportError(
                "Coordinate or uncertainty header units disagree with the explicit unit argument."
            )
        x_index = first_names.index("x")
        y_index = first_names.index("y")
        z_index = first_names.index("z")
        id_index = next(
            (i for i, name in enumerate(first_names) if name in {"id", "point_id"}),
            None,
        )
        scalar_uncertainty_index = next(
            (i for i, name in enumerate(first_names) if name in {"uncertainty", "sigma", "u"}),
            None,
        )
        uncertainty_indices: tuple[int | None, int | None, int | None] = (
            next(
                (
                    i for i, name in enumerate(first_names)
                    if name in {"ux", "uncertainty_x", "sigma_x"}
                ),
                None,
            ),
            next(
                (
                    i for i, name in enumerate(first_names)
                    if name in {"uy", "uncertainty_y", "sigma_y"}
                ),
                None,
            ),
            next(
                (
                    i for i, name in enumerate(first_names)
                    if name in {"uz", "uncertainty_z", "sigma_z"}
                ),
                None,
            ),
        )
        if any(index is not None for index in uncertainty_indices) and not all(
            index is not None for index in uncertainty_indices
        ):
            raise ScanImportError("Header must provide all three axis-wise uncertainty columns.")
    else:
        x_index, y_index, z_index = 0, 1, 2
        id_index = None
        scalar_uncertainty_index = None
        uncertainty_indices = (None, None, None)
    factor = _UNIT_TO_MM[unit]
    points: list[ScanPoint] = []
    identifiers: set[str] = set()

    def data_rows() -> Iterator[tuple[list[str], int]]:
        if not header_detected:
            yield first_row, first_line
        for data_row in reader:
            if data_row and any(cell.strip() for cell in data_row):
                yield data_row, reader.line_num

    for row, row_index in data_rows():
        if len(points) >= max_points:
            raise ScanImportError(f"Point count exceeds configured limit ({max_points}).")
        required_indices = (x_index, y_index, z_index)
        if max(required_indices) >= len(row):
            raise ScanImportError(f"Line {row_index}: row is missing coordinate columns.")
        raw_id = row[id_index].strip() if id_index is not None and id_index < len(row) else ""
        point_id = raw_id or f"P{len(points) + 1:06d}"
        if point_id in identifiers:
            raise ScanImportError(f"Line {row_index}: duplicate point ID {point_id!r}.")
        identifiers.add(point_id)
        coords: tuple[float, float, float] = (
            _float_cell(row[x_index], row_index, "x") * factor,
            _float_cell(row[y_index], row_index, "y") * factor,
            _float_cell(row[z_index], row_index, "z") * factor,
        )
        uncertainty: tuple[float, float, float] | None = None
        if scalar_uncertainty_index is not None:
            if scalar_uncertainty_index >= len(row):
                raise ScanImportError(f"Line {row_index}: uncertainty cell is missing.")
            scalar = _float_cell(row[scalar_uncertainty_index], row_index, "uncertainty") * factor
            if scalar < 0:
                raise ScanImportError(f"Line {row_index}: uncertainty must be non-negative.")
            uncertainty = (scalar, scalar, scalar)
        elif all(index is not None for index in uncertainty_indices):
            indexes = tuple(index for index in uncertainty_indices if index is not None)
            if max(indexes) >= len(row):
                raise ScanImportError(f"Line {row_index}: uncertainty cells are missing.")
            values: tuple[float, float, float] = (
                _float_cell(row[indexes[0]], row_index, "ux") * factor,
                _float_cell(row[indexes[1]], row_index, "uy") * factor,
                _float_cell(row[indexes[2]], row_index, "uz") * factor,
            )
            if any(value < 0 for value in values):
                raise ScanImportError(f"Line {row_index}: uncertainty must be non-negative.")
            uncertainty = values
        points.append(ScanPoint(point_id, coords, uncertainty))
    if not points:
        raise ScanImportError("CSV contains a header but no point records.")
    uncertainty_complete = all(point.uncertainty_mm is not None for point in points)
    status = (
        ScanImportStatus.READY_FOR_ENGINEERING_REVIEW
        if uncertainty_complete
        else ScanImportStatus.REVIEW_REQUIRED
    )
    evidence = Evidence(
        EvidenceLevel.DOCUMENTED,
        source=source_name,
        method="CSV point-cloud import; unit conversion to millimetres",
        notes="Import does not calibrate, register, filter or validate the physical scan.",
    )
    notes = (
        "Coordinates are stored in millimetres with an explicit named frame.",
        "Import preserves optional uncertainty but does not estimate missing uncertainty.",
        "No scan calibration, registration, filtering or outlier rejection is performed.",
    )
    return ScanDataset(
        source_name,
        coordinate_frame,
        unit,
        tuple(points),
        status,
        evidence,
        notes,
    )
