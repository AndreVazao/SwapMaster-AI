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


@dataclass(frozen=True, slots=True)
class PackagingVolume:
    """Explicit min/max bounds in a named frame, dimensions in millimetres."""

    frame: str
    minimum_mm: Vector3
    maximum_mm: Vector3
    evidence_level: EvidenceLevel

    def __post_init__(self) -> None:
        if not self.frame.strip():
            raise ValueError("Packaging frame must be non-empty.")
        for axis, minimum, maximum in zip(
            ("x", "y", "z"), self.minimum_mm, self.maximum_mm, strict=True
        ):
            if not isfinite(minimum) or not isfinite(maximum) or minimum >= maximum:
                raise ValueError(f"Packaging bounds on {axis} must be finite and increasing.")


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
) -> PlacementAssessment:
    """Screen a centred envelope transformed into an explicit packaging volume.

    The envelope is assumed centred at the source-frame origin. Rotation and
    translation must be supplied; this function does not infer a placement.
    Rotated envelopes are conservatively reduced to an axis-aligned bounding box.
    """
    if not isfinite(required_clearance_mm) or required_clearance_mm < 0:
        raise ValueError("required_clearance_mm must be finite and non-negative.")
    if envelope is None or transform is None or available_volume is None:
        return PlacementAssessment(
            PlacementStatus.INSUFFICIENT_DATA,
            available_volume.frame if available_volume is not None else "",
            None,
            None,
            required_clearance_mm,
            ("Envelope, explicit placement transform and available packaging bounds "
                "are required.",),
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
    clearances = (
        bounds[0][0] - available_volume.minimum_mm[0],
        available_volume.maximum_mm[0] - bounds[1][0],
        bounds[0][1] - available_volume.minimum_mm[1],
        available_volume.maximum_mm[1] - bounds[1][1],
        bounds[0][2] - available_volume.minimum_mm[2],
        available_volume.maximum_mm[2] - bounds[1][2],
    )
    reasons = (
        "Envelope is assumed centred on the source-frame origin.",
        "Rotated geometry is screened using a conservative axis-aligned bounding box.",
        "Placement, datum, measurement uncertainty and real-world clearances "
        "require engineering review.",
    )
    if any(value < 0 for value in clearances):
        return PlacementAssessment(
            PlacementStatus.OUTSIDE_VOLUME,
            available_volume.frame,
            bounds,
            clearances,
            required_clearance_mm,
            (*reasons, "The transformed bounding box extends outside the available volume."),
        )
    if any(value < required_clearance_mm for value in clearances):
        return PlacementAssessment(
            PlacementStatus.CLEARANCE_INSUFFICIENT,
            available_volume.frame,
            bounds,
            clearances,
            required_clearance_mm,
            (*reasons, "One or more boundary clearances are below the requested screening value."),
        )
    review = (
        envelope.evidence.level is not EvidenceLevel.CONFIRMED
        or transform.evidence.requires_review
        or available_volume.evidence_level is not EvidenceLevel.CONFIRMED
    )
    status = PlacementStatus.MATCH_REQUIRES_REVIEW if review else PlacementStatus.PRELIMINARY_FIT
    return PlacementAssessment(
        status,
        available_volume.frame,
        bounds,
        clearances,
        required_clearance_mm,
        (
            *reasons,
            "Preliminary envelope fit only; this does not establish collision-free "
            "installation or safety.",
        ),
    )
