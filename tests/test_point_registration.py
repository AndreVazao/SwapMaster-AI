"""Tests for measured point registration and residual reporting."""
from math import isclose

import pytest

from swapmaster.domain.evidence import Evidence, EvidenceLevel
from swapmaster.domain.point_registration import (
    PointCorrespondence,
    RegistrationStatus,
    register_measured_points,
)

CONFIRMED = Evidence(EvidenceLevel.CONFIRMED, method="caliper and datum survey")


def pairs_for_transform(points):
    # Source points are transformed by +90 degrees about Z and translated.
    return tuple(
        PointCorrespondence(
            f"P{i}", point, (-point[1] + 8.0, point[0] - 3.0, point[2] + 5.0), CONFIRMED
        )
        for i, point in enumerate(points)
    )


def test_exact_registration_recovers_known_rotation_and_translation():
    source = ((0.0, 0.0, 0.0), (100.0, 0.0, 0.0), (0.0, 80.0, 0.0),
              (0.0, 0.0, 60.0), (25.0, 20.0, 10.0))
    result = register_measured_points(pairs_for_transform(source), "scan", "vehicle")
    assert result.status is RegistrationStatus.WITHIN_RESIDUAL_LIMITS
    assert result.rms_residual_mm < 1e-8
    assert result.maximum_residual_mm < 1e-8
    mapped = result.transform.apply((2.0, 4.0, 6.0))
    assert all(isclose(a, b, abs_tol=1e-8) for a, b in zip(mapped, (4.0, -1.0, 11.0), strict=True))
    assert result.review_required


def test_registration_reports_noisy_residuals_and_limit_exceedance():
    points = (
        PointCorrespondence("a", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), CONFIRMED),
        PointCorrespondence("b", (10.0, 0.0, 0.0), (10.0, 0.0, 0.0), CONFIRMED),
        PointCorrespondence("c", (0.0, 10.0, 0.0), (0.0, 10.0, 0.0), CONFIRMED),
        PointCorrespondence("d", (0.0, 0.0, 10.0), (0.0, 0.0, 10.0), CONFIRMED),
        PointCorrespondence("e", (4.0, 3.0, 2.0), (4.5, 3.0, 2.0), CONFIRMED),
    )
    result = register_measured_points(
        points,
        "raw",
        "registered",
        rms_limit_mm=0.01,
        maximum_limit_mm=0.01,
    )
    assert result.status is RegistrationStatus.EXCEEDS_RESIDUAL_LIMITS
    assert len(result.residuals) == 5
    assert result.maximum_residual_mm > 0.01


def test_minimum_points_and_duplicate_ids_rejected():
    with pytest.raises(ValueError, match="At least three"):
        register_measured_points(pairs_for_transform(((0, 0, 0), (1, 0, 0))), "a", "b")
    points = pairs_for_transform(((0, 0, 0), (10, 0, 0), (0, 10, 0)))
    duplicate = (
        *points[:2],
        PointCorrespondence(
            "P0", points[2].source_mm, points[2].target_mm, CONFIRMED
        ),
    )
    with pytest.raises(ValueError, match="unique"):
        register_measured_points(duplicate, "a", "b")


def test_collinear_points_are_rejected():
    points = pairs_for_transform(((0, 0, 0), (5, 0, 0), (10, 0, 0), (15, 0, 0)))
    with pytest.raises(ValueError, match="collinear"):
        register_measured_points(points, "a", "b")


def test_invalid_residual_limits_rejected():
    points = pairs_for_transform(((0, 0, 0), (10, 0, 0), (0, 10, 0)))
    with pytest.raises(ValueError, match="rms_limit"):
        register_measured_points(points, "a", "b", rms_limit_mm=0)
    with pytest.raises(ValueError, match="maximum_limit"):
        register_measured_points(points, "a", "b", maximum_limit_mm=float("nan"))


def test_nonconfirmed_evidence_remains_review_required():
    base = pairs_for_transform(((0, 0, 0), (10, 0, 0), (0, 10, 0), (0, 0, 10)))
    uncertain = PointCorrespondence(
        base[0].point_id, base[0].source_mm, base[0].target_mm,
        Evidence(EvidenceLevel.DOCUMENTED, source="manual drawing"),
    )
    result = register_measured_points((uncertain, *base[1:]), "source", "target")
    assert result.transform.evidence.level is EvidenceLevel.ESTIMATED
    assert result.review_required
    assert result.status is RegistrationStatus.WITHIN_RESIDUAL_LIMITS
