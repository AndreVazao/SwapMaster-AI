"""Conservative AABB interference screening between explicitly placed components."""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from math import isfinite, sqrt

from swapmaster.domain.coordinate_transform import CoordinateTransform, Vector3
from swapmaster.domain.dimensions import Envelope3D
from swapmaster.domain.evidence import EvidenceLevel

Bounds3 = tuple[Vector3, Vector3]


class CollisionStatus(StrEnum):
    INSUFFICIENT_DATA = "insufficient_data"
    FRAME_MISMATCH = "frame_mismatch"
    INTERFERENCE = "interference"
    CLEARANCE_INSUFFICIENT = "clearance_insufficient"
    REVIEW_REQUIRED = "review_required"
    PRELIMINARY_CLEAR = "preliminary_clear"


@dataclass(frozen=True, slots=True)
class PlacedComponent:
    """Component envelope and explicit transform into an assembly frame."""

    identifier: str
    envelope: Envelope3D
    transform: CoordinateTransform
    uncertainty_budget_mm: Vector3 | None = None

    def __post_init__(self) -> None:
        if not self.identifier.strip():
            raise ValueError("Component identifier must be non-empty.")
        if self.uncertainty_budget_mm is not None and any(
            not isfinite(value) or value < 0 for value in self.uncertainty_budget_mm
        ):
            raise ValueError("uncertainty_budget_mm must contain finite non-negative values.")


@dataclass(frozen=True, slots=True)
class CollisionAssessment:
    status: CollisionStatus
    first_component: str
    second_component: str
    frame: str
    first_bounds_mm: Bounds3 | None
    second_bounds_mm: Bounds3 | None
    minimum_distance_mm: float | None
    required_clearance_mm: float
    reasons: tuple[str, ...]


def _bounds(component: PlacedComponent) -> Bounds3:
    half = (
        component.envelope.length_mm / 2.0,
        component.envelope.width_mm / 2.0,
        component.envelope.height_mm / 2.0,
    )
    rotation = component.transform.rotation
    extents: Vector3 = (
        sum(abs(rotation[0][i]) * half[i] for i in range(3)),
        sum(abs(rotation[1][i]) * half[i] for i in range(3)),
        sum(abs(rotation[2][i]) * half[i] for i in range(3)),
    )
    center = component.transform.translation_mm
    uncertainty = component.uncertainty_budget_mm or (0.0, 0.0, 0.0)
    return (
        (
            center[0] - extents[0] - uncertainty[0],
            center[1] - extents[1] - uncertainty[1],
            center[2] - extents[2] - uncertainty[2],
        ),
        (
            center[0] + extents[0] + uncertainty[0],
            center[1] + extents[1] + uncertainty[1],
            center[2] + extents[2] + uncertainty[2],
        ),
    )


def assess_component_pair(
    first: PlacedComponent | None,
    second: PlacedComponent | None,
    *,
    required_clearance_mm: float = 0.0,
) -> CollisionAssessment:
    """Compare two transformed conservative AABBs; no mesh collision is performed."""
    if not isfinite(required_clearance_mm) or required_clearance_mm < 0:
        raise ValueError("required_clearance_mm must be finite and non-negative.")
    if first is None or second is None:
        return CollisionAssessment(
            CollisionStatus.INSUFFICIENT_DATA,
            first.identifier if first else "",
            second.identifier if second else "",
            "",
            None,
            None,
            None,
            required_clearance_mm,
            ("Both placed components are required.",),
        )
    frame = first.transform.target_frame
    if frame != second.transform.target_frame:
        return CollisionAssessment(
            CollisionStatus.FRAME_MISMATCH,
            first.identifier,
            second.identifier,
            frame,
            None,
            None,
            None,
            required_clearance_mm,
            ("Both component transforms must target the same assembly frame.",),
        )
    first_bounds = _bounds(first)
    second_bounds = _bounds(second)
    axis_gaps = tuple(
        max(
            0.0,
            second_bounds[0][axis] - first_bounds[1][axis],
            first_bounds[0][axis] - second_bounds[1][axis],
        )
        for axis in range(3)
    )
    distance = sqrt(sum(gap * gap for gap in axis_gaps))
    overlaps = tuple(
        min(first_bounds[1][axis], second_bounds[1][axis])
        - max(first_bounds[0][axis], second_bounds[0][axis])
        for axis in range(3)
    )
    reasons = (
        "Collision screening uses conservative transformed axis-aligned bounding boxes.",
        "AABB overlap may report false positives; it does not calculate mesh-level collision.",
        "Movement, angular uncertainty, thermal growth, service access and "
        "safety are not assessed.",
    )
    if all(overlap > 0.0 for overlap in overlaps):
        return CollisionAssessment(
            CollisionStatus.INTERFERENCE,
            first.identifier,
            second.identifier,
            frame,
            first_bounds,
            second_bounds,
            0.0,
            required_clearance_mm,
            (*reasons, "The component bounding boxes overlap on all three axes."),
        )
    if distance < required_clearance_mm:
        return CollisionAssessment(
            CollisionStatus.CLEARANCE_INSUFFICIENT,
            first.identifier,
            second.identifier,
            frame,
            first_bounds,
            second_bounds,
            distance,
            required_clearance_mm,
            (
                *reasons,
                "Minimum uncertainty-expanded AABB separation is below the "
                "requested clearance.",
            ),
        )
    evidence_review = (
        first.envelope.evidence.level is not EvidenceLevel.CONFIRMED
        or second.envelope.evidence.level is not EvidenceLevel.CONFIRMED
        or first.transform.evidence.requires_review
        or second.transform.evidence.requires_review
        or first.uncertainty_budget_mm is None
        or second.uncertainty_budget_mm is None
    )
    status = (
        CollisionStatus.REVIEW_REQUIRED
        if evidence_review
        else CollisionStatus.PRELIMINARY_CLEAR
    )
    uncertainty_note = (
        "Axis-wise uncertainty budgets are supplied and applied to both component bounds."
        if first.uncertainty_budget_mm is not None and second.uncertainty_budget_mm is not None
        else "One or both component uncertainty budgets are missing; nominal "
        "bounds are used and review is required."
    )
    return CollisionAssessment(
        status,
        first.identifier,
        second.identifier,
        frame,
        first_bounds,
        second_bounds,
        distance,
        required_clearance_mm,
        (
            *reasons,
            uncertainty_note,
            "No AABB interference detected; not mesh-level or engineering "
            "clearance approval.",
        ),
    )
