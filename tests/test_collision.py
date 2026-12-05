"""Tests for pairwise placed-component collision screening."""
import pytest

from swapmaster.domain.collision import (
    CollisionStatus,
    PlacedComponent,
    assess_component_pair,
)
from swapmaster.domain.coordinate_transform import CoordinateTransform
from swapmaster.domain.dimensions import Envelope3D
from swapmaster.domain.evidence import Evidence, EvidenceLevel

CONFIRMED = Evidence(EvidenceLevel.CONFIRMED, method="surveyed datum")
IDENTITY = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def component(
    identifier, center, frame="assembly", evidence=CONFIRMED, uncertainty=(0.0, 0.0, 0.0)
):
    envelope = Envelope3D(10.0, 10.0, 10.0, evidence)
    transform = CoordinateTransform("local", frame, IDENTITY, center, CONFIRMED)
    return PlacedComponent(identifier, envelope, transform, (0.0, 0.0, 0.0))


def test_overlapping_components_report_interference():
    result = assess_component_pair(
        component("engine", (0.0, 0.0, 0.0)),
        component("gearbox", (4.0, 0.0, 0.0)),
    )
    assert result.status is CollisionStatus.INTERFERENCE
    assert result.minimum_distance_mm == 0.0


def test_separated_components_report_clearance_distance():
    result = assess_component_pair(
        component("engine", (0.0, 0.0, 0.0)),
        component("gearbox", (15.0, 0.0, 0.0)),
        required_clearance_mm=4.0,
    )
    assert result.status is CollisionStatus.PRELIMINARY_CLEAR
    assert result.minimum_distance_mm == 5.0


def test_clearance_shortfall_is_distinct_from_interference():
    result = assess_component_pair(
        component("engine", (0.0, 0.0, 0.0)),
        component("gearbox", (12.0, 0.0, 0.0)),
        required_clearance_mm=3.0,
    )
    assert result.status is CollisionStatus.CLEARANCE_INSUFFICIENT
    assert result.minimum_distance_mm == 2.0


def test_frame_mismatch_and_missing_component_block():
    mismatch = assess_component_pair(
        component("engine", (0.0, 0.0, 0.0)),
        component("gearbox", (20.0, 0.0, 0.0), frame="other"),
    )
    assert mismatch.status is CollisionStatus.FRAME_MISMATCH
    missing = assess_component_pair(None, component("gearbox", (20.0, 0.0, 0.0)))
    assert missing.status is CollisionStatus.INSUFFICIENT_DATA


def test_unconfirmed_component_evidence_requires_review_when_clear():
    uncertain = Evidence(EvidenceLevel.DOCUMENTED, source="technical drawing")
    result = assess_component_pair(
        component("engine", (0.0, 0.0, 0.0), evidence=uncertain),
        component("gearbox", (20.0, 0.0, 0.0)),
    )
    assert result.status is CollisionStatus.REVIEW_REQUIRED


def test_invalid_clearance_and_blank_component_id_rejected():
    with pytest.raises(ValueError, match="required_clearance"):
        assess_component_pair(
            component("engine", (0, 0, 0)),
            component("gearbox", (20, 0, 0)),
            required_clearance_mm=-1,
        )
    with pytest.raises(ValueError, match="identifier"):
        PlacedComponent(
            " ",
            Envelope3D(1, 1, 1, CONFIRMED),
            CoordinateTransform("local", "assembly", IDENTITY, (0, 0, 0), CONFIRMED),
        )
