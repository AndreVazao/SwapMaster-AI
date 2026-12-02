"""Apply measured rigid registration to an imported point-cloud dataset."""
from __future__ import annotations

from dataclasses import dataclass, replace
from math import isfinite
from typing import cast

from swapmaster.domain.coordinate_transform import Vector3
from swapmaster.domain.point_registration import (
    PointCorrespondence,
    RegistrationAssessment,
    register_measured_points,
)
from swapmaster.domain.scan_import import ScanDataset, ScanImportStatus, ScanPoint


@dataclass(frozen=True, slots=True)
class ScanRegistrationResult:
    dataset: ScanDataset
    assessment: RegistrationAssessment
    transformed_point_count: int
    review_required: bool = True


def register_scan_dataset(
    dataset: ScanDataset,
    correspondences: tuple[PointCorrespondence, ...],
    target_frame: str,
    *,
    rms_limit_mm: float = 1.0,
    maximum_limit_mm: float = 2.0,
) -> ScanRegistrationResult:
    """Apply a no-scale rigid fit to every point using explicit measured pairs."""
    if not target_frame.strip() or target_frame == dataset.coordinate_frame:
        raise ValueError("target_frame must be non-empty and differ from the source frame.")
    point_map = {point.point_id: point for point in dataset.points}
    if len(point_map) != len(dataset.points):
        raise ValueError("Dataset point IDs must be unique.")
    if len(correspondences) < 3:
        raise ValueError("At least three point correspondences are required.")
    for item in correspondences:
        source = point_map.get(item.point_id)
        if source is None:
            raise ValueError(f"Correspondence point {item.point_id!r} is missing from dataset.")
        if source.coordinates_mm != item.source_mm:
            raise ValueError(
                f"Correspondence source coordinates for {item.point_id!r} "
                "do not match the imported dataset."
            )

    assessment = register_measured_points(
        correspondences,
        dataset.coordinate_frame,
        target_frame,
        rms_limit_mm,
        maximum_limit_mm,
    )
    rotation = assessment.transform.rotation
    transformed: list[ScanPoint] = []
    for point in dataset.points:
        coordinates = assessment.transform.apply(point.coordinates_mm)
        uncertainty = None
        if point.uncertainty_mm is not None:
            uncertainty = cast(
                Vector3,
                tuple(
                    sum(
                        abs(rotation[row][column]) * point.uncertainty_mm[column]
                        for column in range(3)
                    )
                    for row in range(3)
                ),
            )
            if not all(isfinite(value) for value in uncertainty):
                raise ValueError("Transformed point uncertainty is not finite.")
        transformed.append(
            replace(point, coordinates_mm=coordinates, uncertainty_mm=uncertainty)
        )

    notes = (
        *dataset.notes,
        "Rigid frame registration applied from explicit measured point correspondences.",
        f"Registration residual RMS: {assessment.rms_residual_mm:.6g} mm.",
        f"Registration maximum residual: {assessment.maximum_residual_mm:.6g} mm.",
        "Axis-wise uncertainty propagated conservatively using the absolute rotation matrix.",
        "Registration residuals do not certify physical datum or scan accuracy.",
        "Human review remains mandatory; no outlier rejection or scale correction is performed.",
    )
    registered = replace(
        dataset,
        coordinate_frame=target_frame,
        points=tuple(transformed),
        status=ScanImportStatus.REVIEW_REQUIRED,
        evidence=assessment.transform.evidence,
        notes=notes,
    )
    return ScanRegistrationResult(registered, assessment, len(transformed), True)
