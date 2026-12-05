"""Integrated engine/gearbox/auxiliary assembly packaging assessment."""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from swapmaster.domain.collision import (
    CollisionAssessment,
    CollisionStatus,
    PlacedComponent,
    assess_component_pair,
)
from swapmaster.domain.placement import (
    PackagingVolume,
    PlacementAssessment,
    PlacementStatus,
    assess_envelope_placement,
)


class AssemblyPackagingStatus(StrEnum):
    INSUFFICIENT_DATA = "insufficient_data"
    FRAME_MISMATCH = "frame_mismatch"
    OUTSIDE_VOLUME = "outside_volume"
    INTERFERENCE = "interference"
    CLEARANCE_INSUFFICIENT = "clearance_insufficient"
    REVIEW_REQUIRED = "review_required"
    PRELIMINARY_PACKAGED = "preliminary_packaged"


@dataclass(frozen=True, slots=True)
class ComponentPlacementResult:
    component_id: str
    assessment: PlacementAssessment


@dataclass(frozen=True, slots=True)
class AssemblyPackagingAssessment:
    status: AssemblyPackagingStatus
    assembly_frame: str
    component_results: tuple[ComponentPlacementResult, ...]
    collision_results: tuple[CollisionAssessment, ...]
    required_clearance_mm: float
    reasons: tuple[str, ...]


def assess_powertrain_assembly(
    components: tuple[PlacedComponent, ...] | None,
    available_volume: PackagingVolume | None,
    *,
    required_clearance_mm: float = 0.0,
) -> AssemblyPackagingAssessment:
    """Integrate component placement and pairwise AABB checks into one screening.

    Every component must have an explicit transform into the same packaging
    volume frame. Missing placements are not inferred or optimised.
    """
    if components is None or available_volume is None or not components:
        return AssemblyPackagingAssessment(
            AssemblyPackagingStatus.INSUFFICIENT_DATA,
            available_volume.frame if available_volume else "",
            (),
            (),
            required_clearance_mm,
            ("A non-empty component set and explicit packaging volume are required.",),
        )
    placement_results = tuple(
        ComponentPlacementResult(
            component.identifier,
            assess_envelope_placement(
                component.envelope,
                component.transform,
                available_volume,
                required_clearance_mm=required_clearance_mm,
                uncertainty_budget_mm=component.uncertainty_budget_mm,
            ),
        )
        for component in components
    )
    collision_results = tuple(
        assess_component_pair(
            components[first],
            components[second],
            required_clearance_mm=required_clearance_mm,
        )
        for first in range(len(components))
        for second in range(first + 1, len(components))
    )
    placement_statuses = tuple(item.assessment.status for item in placement_results)
    collision_statuses = tuple(item.status for item in collision_results)
    if (
        PlacementStatus.FRAME_MISMATCH in placement_statuses
        or CollisionStatus.FRAME_MISMATCH in collision_statuses
    ):
        status = AssemblyPackagingStatus.FRAME_MISMATCH
    elif PlacementStatus.OUTSIDE_VOLUME in placement_statuses:
        status = AssemblyPackagingStatus.OUTSIDE_VOLUME
    elif CollisionStatus.INTERFERENCE in collision_statuses:
        status = AssemblyPackagingStatus.INTERFERENCE
    elif (
        PlacementStatus.CLEARANCE_INSUFFICIENT in placement_statuses
        or CollisionStatus.CLEARANCE_INSUFFICIENT in collision_statuses
    ):
        status = AssemblyPackagingStatus.CLEARANCE_INSUFFICIENT
    elif (
        PlacementStatus.MATCH_REQUIRES_REVIEW in placement_statuses
        or CollisionStatus.REVIEW_REQUIRED in collision_statuses
    ):
        status = AssemblyPackagingStatus.REVIEW_REQUIRED
    else:
        status = AssemblyPackagingStatus.PRELIMINARY_PACKAGED
    reasons = (
        "Assembly screening combines individual envelope bounds and pairwise "
        "conservative AABB checks.",
        "Transforms are supplied explicitly; no engine, gearbox or auxiliary "
        "placement is inferred.",
        "A preliminary packaged result is not fitment, structural, dynamic, "
        "thermal, safety or legal approval.",
    )
    return AssemblyPackagingAssessment(
        status,
        available_volume.frame,
        placement_results,
        collision_results,
        required_clearance_mm,
        reasons,
    )
