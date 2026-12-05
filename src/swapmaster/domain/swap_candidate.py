"""Integrated swap candidate screening across compatibility and packaging services."""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from math import isfinite

from swapmaster.domain.assembly_packaging import (
    AssemblyPackagingAssessment,
    AssemblyPackagingStatus,
    assess_powertrain_assembly,
)
from swapmaster.domain.catalog import (
    MountingPoint,
    PowerUnit,
    Transmission,
    VehiclePlatform,
)
from swapmaster.domain.collision import PlacedComponent
from swapmaster.domain.compatibility import (
    CompatibilityAssessment,
    CompatibilityStatus,
    assess_powertrain_candidate,
)
from swapmaster.domain.coordinate_transform import CoordinateTransform
from swapmaster.domain.mounting_geometry import (
    MountingGeometryAssessment,
    MountingGeometryStatus,
    assess_transformed_mounting_geometry,
)
from swapmaster.domain.placement import PackagingVolume


class SwapCandidateStatus(StrEnum):
    INSUFFICIENT_DATA = "insufficient_data"
    INCOMPATIBLE = "incompatible"
    ENGINEERING_REVIEW_REQUIRED = "engineering_review_required"
    PRELIMINARY_CANDIDATE = "preliminary_candidate"


@dataclass(frozen=True, slots=True)
class SwapCandidateAssessment:
    status: SwapCandidateStatus
    compatibility: CompatibilityAssessment
    packaging: AssemblyPackagingAssessment
    mounting_geometry: MountingGeometryAssessment
    reasons: tuple[str, ...]


def assess_swap_candidate(
    vehicle: VehiclePlatform,
    power_unit: PowerUnit,
    transmission: Transmission,
    placed_components: tuple[PlacedComponent, ...] | None,
    packaging_volume: PackagingVolume | None,
    power_unit_mounting_points: tuple[MountingPoint, ...] | None = None,
    mounting_transform: CoordinateTransform | None = None,
    *,
    clearance_mm: float = 0.0,
    mounting_tolerance_mm: float = 1.0,
) -> SwapCandidateAssessment:
    """Combine candidate compatibility, explicit installation packaging and mounts.

    The engine and transmission components must be explicitly placed by their
    catalogue identifiers. Their transforms are never inferred or optimised.
    """
    if not isfinite(clearance_mm) or clearance_mm < 0:
        raise ValueError("clearance_mm must be finite and non-negative.")
    if not isfinite(mounting_tolerance_mm) or mounting_tolerance_mm < 0:
        raise ValueError("mounting_tolerance_mm must be finite and non-negative.")
    compatibility = assess_powertrain_candidate(
        vehicle, power_unit, transmission, clearance_mm
    )
    packaging = assess_powertrain_assembly(
        placed_components,
        packaging_volume,
        required_clearance_mm=clearance_mm,
    )
    mounting_geometry = assess_transformed_mounting_geometry(
        power_unit_mounting_points,
        vehicle.mounting_points,
        mounting_transform,
        tolerance_mm=mounting_tolerance_mm,
    )
    required_ids = {power_unit.identifier, transmission.identifier}
    provided_components = placed_components or ()
    provided_ids = {item.identifier for item in provided_components}
    missing_component_ids = tuple(sorted(required_ids - provided_ids))
    duplicate_component_ids = tuple(
        sorted(
            identifier
            for identifier in provided_ids
            if sum(item.identifier == identifier for item in provided_components) > 1
        )
    )
    component_by_id = {item.identifier: item for item in provided_components}
    envelope_mismatches = tuple(
        identifier
        for identifier, catalogue_envelope in (
            (power_unit.identifier, power_unit.envelope),
            (transmission.identifier, transmission.envelope),
        )
        if catalogue_envelope is None
        or identifier not in component_by_id
        or component_by_id[identifier].envelope != catalogue_envelope
    )
    reasons: tuple[str, ...] = (
        "Candidate screening combines compatibility, installed packaging and "
        "transformed mounting-point geometry.",
        "The engine and transmission require explicit placements by catalogue identifier.",
        "Unassessed compatibility criteria and non-confirmed evidence retain "
        "engineering-review gates.",
        "A preliminary candidate is not fitment, structural, dynamic, safety, "
        "legal or manufacturing approval.",
    )
    if (
        compatibility.status is CompatibilityStatus.INCOMPATIBLE
        or packaging.status
        in {
            AssemblyPackagingStatus.OUTSIDE_VOLUME,
            AssemblyPackagingStatus.INTERFERENCE,
        }
        or mounting_geometry.status is MountingGeometryStatus.GEOMETRY_MISMATCH
    ):
        status = SwapCandidateStatus.INCOMPATIBLE
    elif (
        compatibility.status is CompatibilityStatus.INSUFFICIENT_DATA
        or packaging.status in {
            AssemblyPackagingStatus.INSUFFICIENT_DATA,
            AssemblyPackagingStatus.FRAME_MISMATCH,
        }
        or mounting_geometry.status
        in {
            MountingGeometryStatus.INSUFFICIENT_DATA,
            MountingGeometryStatus.DATUM_MISMATCH,
            MountingGeometryStatus.POINT_COUNT_MISMATCH,
            MountingGeometryStatus.IDENTIFIER_MISMATCH,
        }
        or missing_component_ids
        or duplicate_component_ids
        or envelope_mismatches
    ):
        status = SwapCandidateStatus.INSUFFICIENT_DATA
    elif (
        compatibility.status is CompatibilityStatus.ENGINEERING_REVIEW_REQUIRED
        or packaging.status
        in {
            AssemblyPackagingStatus.CLEARANCE_INSUFFICIENT,
            AssemblyPackagingStatus.REVIEW_REQUIRED,
        }
        or mounting_geometry.status is MountingGeometryStatus.MATCH_REQUIRES_REVIEW
    ):
        status = SwapCandidateStatus.ENGINEERING_REVIEW_REQUIRED
    else:
        status = SwapCandidateStatus.PRELIMINARY_CANDIDATE
    if missing_component_ids:
        reasons = (
            *reasons,
            "Missing explicitly placed catalogue components: " + ", ".join(missing_component_ids),
        )
    if duplicate_component_ids:
        reasons = (
            *reasons,
            "Duplicate placed component identifiers: " + ", ".join(duplicate_component_ids),
        )
    if envelope_mismatches:
        reasons = (
            *reasons,
            "Placed envelope does not match catalogue envelope or catalogue envelope is missing: "
            + ", ".join(envelope_mismatches),
        )
    return SwapCandidateAssessment(status, compatibility, packaging, mounting_geometry, reasons)
