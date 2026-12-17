"""Tests for integrated powertrain assembly packaging screening."""
import pytest

from swapmaster.domain.assembly_packaging import (
    AssemblyPackagingStatus,
    assess_powertrain_assembly,
)
from swapmaster.domain.collision import PlacedComponent
from swapmaster.domain.coordinate_transform import CoordinateTransform
from swapmaster.domain.dimensions import Envelope3D
from swapmaster.domain.evidence import Evidence, EvidenceLevel
from swapmaster.domain.placement import PackagingVolume

CONFIRMED = Evidence(EvidenceLevel.CONFIRMED, method="surveyed datum")
IDENTITY = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def component(identifier, center, frame="vehicle", evidence=CONFIRMED):
    return PlacedComponent(
        identifier,
        Envelope3D(10.0, 10.0, 10.0, evidence),
        CoordinateTransform("local", frame, IDENTITY, center, CONFIRMED),
        (0.0, 0.0, 0.0),
    )


def volume(
    evidence=EvidenceLevel.CONFIRMED, boundary_uncertainty=(0.0, 0.0, 0.0)
):
    return PackagingVolume(
        "vehicle",
        (-50.0, -50.0, -50.0),
        (50.0, 50.0, 50.0),
        evidence,
        boundary_uncertainty,
    )


def test_integrated_assembly_fits_and_components_are_clear():
    result = assess_powertrain_assembly(
        (component("engine", (0.0, 0.0, 0.0)), component("gearbox", (20.0, 0.0, 0.0))),
        volume(),
        required_clearance_mm=5.0,
    )
    assert result.status is AssemblyPackagingStatus.PRELIMINARY_PACKAGED
    assert len(result.component_results) == 2
    assert len(result.collision_results) == 1


def test_integrated_screen_reports_component_interference():
    result = assess_powertrain_assembly(
        (component("engine", (0.0, 0.0, 0.0)), component("gearbox", (4.0, 0.0, 0.0))),
        volume(),
    )
    assert result.status is AssemblyPackagingStatus.INTERFERENCE


def test_integrated_screen_reports_outside_volume():
    result = assess_powertrain_assembly((component("engine", (48.0, 0.0, 0.0)),), volume())
    assert result.status is AssemblyPackagingStatus.OUTSIDE_VOLUME


def test_integrated_screen_reports_clearance_shortfall():
    result = assess_powertrain_assembly(
        (component("engine", (45.0, 0.0, 0.0)),),
        volume(),
        required_clearance_mm=5.0,
    )
    assert result.status is AssemblyPackagingStatus.CLEARANCE_INSUFFICIENT


def test_nonconfirmed_volume_or_component_requires_review():
    uncertain_volume = volume(EvidenceLevel.DOCUMENTED)
    volume_review = assess_powertrain_assembly((component("engine", (0, 0, 0)),), uncertain_volume)
    assert volume_review.status is AssemblyPackagingStatus.REVIEW_REQUIRED
    uncertain_component = Evidence(EvidenceLevel.ESTIMATED, notes="rough envelope")
    component_review = assess_powertrain_assembly(
        (component("engine", (0, 0, 0), evidence=uncertain_component),), volume()
    )
    assert component_review.status is AssemblyPackagingStatus.REVIEW_REQUIRED


def test_frame_mismatch_and_missing_inputs_block():
    mismatch = assess_powertrain_assembly(
        (component("engine", (0, 0, 0), frame="other"),), volume()
    )
    assert mismatch.status is AssemblyPackagingStatus.FRAME_MISMATCH
    missing = assess_powertrain_assembly((), volume())
    assert missing.status is AssemblyPackagingStatus.INSUFFICIENT_DATA


def test_invalid_clearance_is_rejected_by_placement_gate():
    with pytest.raises(ValueError, match="required_clearance"):
        assess_powertrain_assembly(
            (component("engine", (0, 0, 0)),),
            volume(),
            required_clearance_mm=-1,
        )
