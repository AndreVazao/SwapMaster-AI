"""Scale calibration for imported point-cloud datasets using measured reference lengths."""
from __future__ import annotations

from dataclasses import dataclass, replace
from math import hypot, isfinite, sqrt
from typing import cast

from swapmaster.domain.coordinate_transform import Vector3
from swapmaster.domain.scan_import import ScanDataset, ScanImportStatus, ScanPoint


@dataclass(frozen=True, slots=True)
class ScanScaleReference:
    """Known physical distance between two identified points, in millimetres."""

    first_point_id: str
    second_point_id: str
    known_distance_mm: float

    def __post_init__(self) -> None:
        if not self.first_point_id.strip() or not self.second_point_id.strip():
            raise ValueError("Reference point IDs must be non-empty.")
        if self.first_point_id == self.second_point_id:
            raise ValueError("Reference points must be distinct.")
        if not isfinite(self.known_distance_mm) or self.known_distance_mm <= 0:
            raise ValueError("Known reference distance must be finite and positive.")


@dataclass(frozen=True, slots=True)
class ScanCalibrationResult:
    dataset: ScanDataset
    scale_factor: float
    reference_scale_factors: tuple[float, ...]
    maximum_relative_scale_deviation: float
    origin_mm: Vector3
    review_required: bool
    reasons: tuple[str, ...]


def calibrate_scan_scale(
    dataset: ScanDataset,
    references: tuple[ScanScaleReference, ...],
    *,
    origin_mm: Vector3 = (0.0, 0.0, 0.0),
    maximum_relative_deviation: float = 0.005,
) -> ScanCalibrationResult:
    """Apply a uniform scale from at least two references, about an explicit origin.

    Existing point uncertainty is scaled and combined by root-sum-square with a
    conservative per-axis scale-spread contribution. This is not metrology certification.
    """
    if len(origin_mm) != 3 or not all(isfinite(value) for value in origin_mm):
        raise ValueError("origin_mm must contain three finite coordinates.")
    if not isfinite(maximum_relative_deviation) or maximum_relative_deviation < 0:
        raise ValueError("maximum_relative_deviation must be finite and non-negative.")
    if len(references) < 2:
        raise ValueError("At least two independent scale references are required.")
    point_map = {point.point_id: point for point in dataset.points}
    pair_keys: set[frozenset[str]] = set()
    factors: list[float] = []
    for reference in references:
        pair = frozenset((reference.first_point_id, reference.second_point_id))
        if pair in pair_keys:
            raise ValueError("Scale reference point pairs must be unique.")
        pair_keys.add(pair)
        try:
            first = point_map[reference.first_point_id].coordinates_mm
            second = point_map[reference.second_point_id].coordinates_mm
        except KeyError as exc:
            raise ValueError(f"Scale reference point {exc.args[0]!r} is missing.") from exc
        measured = hypot(*(first[index] - second[index] for index in range(3)))
        if measured <= 1e-12:
            raise ValueError("Measured reference distance must be greater than zero.")
        factors.append(reference.known_distance_mm / measured)
    scale = sum(factors) / len(factors)
    if not isfinite(scale) or scale <= 0:
        raise ValueError("Calculated scale factor is invalid.")
    relative_deviation = max(abs(value - scale) for value in factors) / scale
    if relative_deviation > maximum_relative_deviation:
        raise ValueError("Scale references disagree beyond maximum_relative_deviation.")

    calibrated: list[ScanPoint] = []
    for point in dataset.points:
        offsets = tuple(point.coordinates_mm[index] - origin_mm[index] for index in range(3))
        coordinates = cast(
            Vector3,
            tuple(origin_mm[index] + offsets[index] * scale for index in range(3)),
        )
        uncertainty = None
        if point.uncertainty_mm is not None:
            uncertainty = cast(
                Vector3,
                tuple(
                    sqrt(
                        (point.uncertainty_mm[index] * scale) ** 2
                        + (abs(offsets[index]) * relative_deviation) ** 2
                    )
                    for index in range(3)
                ),
            )
        calibrated.append(replace(point, coordinates_mm=coordinates, uncertainty_mm=uncertainty))
    notes = (
        *dataset.notes,
        "Uniform scan scale calibrated from explicit known reference lengths.",
        "Coordinates scaled about the declared calibration origin.",
        "Uncertainty combines scaled input uncertainty with a conservative "
        "scale-spread contribution.",
        "Calibration remains review-required; reference traceability and scan "
        "acquisition accuracy are not certified.",
    )
    calibrated_dataset = replace(
        dataset,
        points=tuple(calibrated),
        status=ScanImportStatus.REVIEW_REQUIRED,
        notes=notes,
    )
    return ScanCalibrationResult(
        calibrated_dataset,
        scale,
        tuple(factors),
        relative_deviation,
        origin_mm,
        True,
        (
            "At least two explicit reference lengths estimate one uniform scale.",
            "Scale disagreement is checked against the configured relative deviation limit.",
            "Human verification of reference traceability, acquisition method and "
            "physical datum is required.",
            "No rotation, translation, non-uniform distortion, mesh repair or "
            "outlier rejection is performed.",
        ),
    )
