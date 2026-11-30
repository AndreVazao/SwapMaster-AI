"""Conservative placement and clearance screening for axis-aligned packaging volumes."""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from math import isfinite

from swapmaster.domain.coordinate_transform import CoordinateTransform, Vector3
from swapmaster.domain.dimensions import Envelope3D
from swapmaster.domain.evidence import EvidenceLevel


class PlacementStatus(StrEnum):
    INSUFFICIENT_DATA = "insufficient_data"
    FRAME_MISMATCH = "frame_mismatch"
    OUTSIDE_VOLUME = "outside_volume"
    CLEARANCE_INSUFFICIENT = "clearance_insufficient"
    MATCH_REQUIRES_REVIEW = "match_requires_review"
    PRELIMINARY_FIT = "preliminary_fit"


def _validate_uncertainty(values: Vector3 | None, name: str) -> None:
    if values is not None and any(not isfinite(value) or value < 0 for value in values):
        raise ValueError(f"{name} must contain finite non-negative values.")


@dataclass(frozen=True, slots=True)
class PackagingVolume:
    """Explicit min/max bounds and optional axis-wise boundary uncertainty in mm."""

    frame: str
    minimum_mm: Vector3
    maximum_mm: Vector3
    evidence_level: EvidenceLevel
    boundary_uncertainty_mm: Vector3 | None = None

    def __post_init__(self) -> None:
        if not self.frame.strip():
            raise ValueError("Packaging frame must be non-empty.")
        for axis, minimum, maximum in zip(
            ("x", "y", "z"), self.minimum_mm, self.maximum_mm, strict=True
        ):
            if not isfinite(minimum) or not isfinite(maximum) or minimum >= maximum:
                raise ValueError(f"Packaging bounds on {axis} must be finite and increasing.")
        _validate_uncertainty(self.boundary_uncertainty_mm, "boundary_uncertainty_mm")


@dataclass(frozen=True, slots=True)
class PlacementAssessment:
    status: PlacementStatus
    frame: str
    transformed_bounds_mm: tuple[Vector3, Vector3] | None
    boundary_clearances_mm: tuple[float, float, float, float, float, float] | None
    required_clearance_mm: float
    reasons: tuple[str, ...]


def assess_envelope_placement(
    envelope: Envelope3D | None,
    transform: CoordinateTransform | None,
    available_volume: PackagingVolume | None,
    *,
    required_clearance_mm: float = 0.0,
    uncertainty_budget_mm: Vector3 | None = None,
) -> PlacementAssessment:
    """Screen a centred envelope using explicit transforms and uncertainty budgets.

    The envelope is centred on its source-frame origin. Rotated geometry is
    reduced to an axis-aligned bounding box. If uncertainty budgets are missing,
    reported clearances are nominal and the positive outcome requires review.
    """
    if not isfinite(required_clearance_mm) or required_clearance_mm < 0:
        raise ValueError("required_clearance_mm must be finite and non-negative.")
    _validate_uncertainty(uncertainty_budget_mm, "uncertainty_budget_mm")
    if envelope is None or transform is None or available_volume is None:
        return PlacementAssessment(
            PlacementStatus.INSUFFICIENT_DATA,
            available_volume.frame if available_volume is not None else "",
            None,
            None,
            required_clearance_mm,
            ("Envelope, explicit placement transform and available packaging "
                "bounds are required.",),
        )
    if transform.target_frame != available_volume.frame:
        return PlacementAssessment(
            PlacementStatus.FRAME_MISMATCH,
            available_volume.frame,
            None,
            None,
            required_clearance_mm,
            ("Transform target frame does not match the packaging volume frame.",),
        )
    half = (
        envelope.length_mm / 2.0,
        envelope.width_mm / 2.0,
        envelope.height_mm / 2.0,
    )
    rotation = transform.rotation
    extents: Vector3 = (
        sum(abs(rotation[0][col]) * half[col] for col in range(3)),
        sum(abs(rotation[1][col]) * half[col] for col in range(3)),
        sum(abs(rotation[2][col]) * half[col] for col in range(3)),
    )
    center = transform.translation_mm
    bounds: tuple[Vector3, Vector3] = (
        (
            center[0] - extents[0],
            center[1] - extents[1],
            center[2] - extents[2],
        ),
        (
            center[0] + extents[0],
            center[1] + extents[1],
            center[2] + extents[2],
        ),
    )
    nominal_clearances = (
        bounds[0][0] - available_volume.minimum_mm[0],
        available_volume.maximum_mm[0] - bounds[1][0],
        bounds[0][1] - available_volume.minimum_mm[1],
        available_volume.maximum_mm[1] - bounds[1][1],
        bounds[0][2] - available_volume.minimum_mm[2],
        available_volume.maximum_mm[2] - bounds[1][2],
    )
    if (
        uncertainty_budget_mm is not None
        and available_volume.boundary_uncertainty_mm is not None
    ):
        uncertainty_complete = True
        combined = tuple(
            uncertainty_budget_mm[axis]
            + available_volume.boundary_uncertainty_mm[axis]
            for axis in range(3)
        )
        clearances = (
            nominal_clearances[0] - combined[0],
            nominal_clearances[1] - combined[0],
            nominal_clearances[2] - combined[1],
            nominal_clearances[3] - combined[1],
            nominal_clearances[4] - combined[2],
            nominal_clearances[5] - combined[2],
        )
    else:
        uncertainty_complete = False
        clearances = nominal_clearances
    reasons = (
        "Envelope is assumed centred on the source-frame origin.",
        "Rotated geometry is screened using a conservative axis-aligned bounding box.",
        "Angular uncertainty, flexible parts, dynamic movement and thermal "
        "growth are not propagated.",
    )
    if any(value < 0 for value in nominal_clearances):
        return PlacementAssessment(
            PlacementStatus.OUTSIDE_VOLUME,
            available_volume.frame,
            bounds,
            clearances,
            required_clearance_mm,
            (*reasons, "Nominal transformed bounding box extends outside the available volume."),
        )
    if uncertainty_complete and any(value < 0 for value in clearances):
        return PlacementAssessment(
            PlacementStatus.OUTSIDE_VOLUME,
            available_volume.frame,
            bounds,
            clearances,
            required_clearance_mm,
            (*reasons, "The combined uncertainty envelope exceeds an available volume boundary."),
        )
    if any(value < required_clearance_mm for value in nominal_clearances):
        return PlacementAssessment(
            PlacementStatus.CLEARANCE_INSUFFICIENT,
            available_volume.frame,
            bounds,
            clearances,
            required_clearance_mm,
            (*reasons, "Nominal boundary clearance is below the requested screening value."),
        )
    if uncertainty_complete and any(value < required_clearance_mm for value in clearances):
        return PlacementAssessment(
            PlacementStatus.CLEARANCE_INSUFFICIENT,
            available_volume.frame,
            bounds,
            clearances,
            required_clearance_mm,
            (*reasons, "Uncertainty-adjusted boundary clearance is below the requested value."),
        )
    evidence_review = (
        envelope.evidence.level is not EvidenceLevel.CONFIRMED
        or transform.evidence.requires_review
        or available_volume.evidence_level is not EvidenceLevel.CONFIRMED
        or not uncertainty_complete
    )
    status = (
        PlacementStatus.MATCH_REQUIRES_REVIEW
        if evidence_review
        else PlacementStatus.PRELIMINARY_FIT
    )
    uncertainty_note = (
        "Uncertainty budgets are complete and applied conservatively."
        if uncertainty_complete
        else "Uncertainty budgets are incomplete; displayed clearances are "
        "nominal and review is required."
    )
    return PlacementAssessment(
        status,
        available_volume.frame,
        bounds,
        clearances,
        required_clearance_mm,
        (
            *reasons,
            uncertainty_note,
            "Preliminary envelope fit is not engineering or safety approval.",
        ),
    )
