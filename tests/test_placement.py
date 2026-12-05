"""Tests for explicit-transform envelope packaging screening."""
import pytest

from swapmaster.domain.coordinate_transform import CoordinateTransform
from swapmaster.domain.dimensions import Envelope3D
from swapmaster.domain.evidence import Evidence, EvidenceLevel
from swapmaster.domain.placement import (
    PackagingVolume,
    PlacementStatus,
    assess_envelope_placement,
)

CONFIRMED = Evidence(EvidenceLevel.CONFIRMED, method="surveyed datum")
IDENTITY = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
ROT_Z_90 = ((0.0, -1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0))


def volume(
    bounds_min=(-50.0, -50.0, -50.0),
    bounds_max=(50.0, 50.0, 50.0),
    frame="vehicle",
    evidence=EvidenceLevel.CONFIRMED,
):
    return PackagingVolume(
        frame,
        bounds_min,
        bounds_max,
        evidence,
        boundary_uncertainty_mm=(0.0, 0.0, 0.0),
    )


def transform(
    rotation=IDENTITY,
    translation=(0.0, 0.0, 0.0),
    target="vehicle",
    evidence=CONFIRMED,
):
    return CoordinateTransform("unit", target, rotation, translation, evidence)


def test_centered_envelope_fits_with_clearance():
    result = assess_envelope_placement(
        Envelope3D(20.0, 10.0, 8.0, CONFIRMED),
        transform(),
        volume(),
        required_clearance_mm=5.0,
        uncertainty_budget_mm=(0.0, 0.0, 0.0),
    )
    assert result.status is PlacementStatus.PRELIMINARY_FIT
    assert result.boundary_clearances_mm == (40.0, 40.0, 45.0, 45.0, 46.0, 46.0)


def test_rotated_envelope_extents_are_transformed_conservatively():
    result = assess_envelope_placement(
        Envelope3D(20.0, 10.0, 8.0, CONFIRMED),
        transform(ROT_Z_90),
        volume(),
        uncertainty_budget_mm=(0.0, 0.0, 0.0),
    )
    assert result.status is PlacementStatus.PRELIMINARY_FIT
    assert result.transformed_bounds_mm == ((-5.0, -10.0, -4.0), (5.0, 10.0, 4.0))


def test_outside_volume_and_clearance_failure_are_distinct():
    envelope = Envelope3D(20.0, 10.0, 8.0, CONFIRMED)
    outside = assess_envelope_placement(
        envelope, transform(translation=(45.0, 0.0, 0.0)), volume()
    )
    assert outside.status is PlacementStatus.OUTSIDE_VOLUME
    clearance = assess_envelope_placement(
        envelope,
        transform(translation=(40.0, 0.0, 0.0)),
        volume(),
        required_clearance_mm=5.0,
        uncertainty_budget_mm=(0.0, 0.0, 0.0),
    )
    assert clearance.status is PlacementStatus.CLEARANCE_INSUFFICIENT


def test_frame_mismatch_and_missing_inputs_block():
    frame_mismatch = assess_envelope_placement(
        Envelope3D(10.0, 10.0, 10.0, CONFIRMED),
        transform(target="other"),
        volume(),
    )
    assert frame_mismatch.status is PlacementStatus.FRAME_MISMATCH
    missing = assess_envelope_placement(None, None, volume())
    assert missing.status is PlacementStatus.INSUFFICIENT_DATA


def test_nonconfirmed_evidence_requires_review_even_when_fit():
    envelope = Envelope3D(
        10.0, 10.0, 10.0, Evidence(EvidenceLevel.DOCUMENTED, source="drawing")
    )
    result = assess_envelope_placement(
        envelope, transform(), volume(), uncertainty_budget_mm=(0.0, 0.0, 0.0)
    )
    assert result.status is PlacementStatus.MATCH_REQUIRES_REVIEW


def test_invalid_clearance_and_bounds_rejected():
    with pytest.raises(ValueError, match="required_clearance"):
        assess_envelope_placement(
            Envelope3D(1, 1, 1, CONFIRMED),
            transform(),
            volume(),
            required_clearance_mm=-1,
        )
    with pytest.raises(ValueError, match="finite and increasing"):
        PackagingVolume(
            "vehicle",
            (0.0, 0.0, 0.0),
            (0.0, 10.0, 10.0),
            EvidenceLevel.CONFIRMED,
        )


def test_uncertainty_budget_reduces_reported_boundary_clearances():
    uncertain_volume = PackagingVolume(
        "vehicle",
        (-50.0, -50.0, -50.0),
        (50.0, 50.0, 50.0),
        EvidenceLevel.CONFIRMED,
        boundary_uncertainty_mm=(1.0, 2.0, 3.0),
    )
    result = assess_envelope_placement(
        Envelope3D(10.0, 10.0, 10.0, CONFIRMED),
        transform(),
        uncertain_volume,
        required_clearance_mm=40.0,
        uncertainty_budget_mm=(2.0, 1.0, 1.0),
    )
    assert result.status is PlacementStatus.PRELIMINARY_FIT
    assert result.boundary_clearances_mm == (42.0, 42.0, 42.0, 42.0, 41.0, 41.0)


def test_missing_uncertainty_budgets_keep_nominal_result_review_required():
    result = assess_envelope_placement(
        Envelope3D(10.0, 10.0, 10.0, CONFIRMED), transform(), volume()
    )
    assert result.status is PlacementStatus.MATCH_REQUIRES_REVIEW
    assert result.boundary_clearances_mm == (45.0, 45.0, 45.0, 45.0, 45.0, 45.0)
