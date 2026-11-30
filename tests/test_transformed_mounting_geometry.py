"""Tests for explicit-transform mounting point comparison."""
from swapmaster.domain.catalog import MountingPoint
from swapmaster.domain.coordinate_transform import CoordinateTransform
from swapmaster.domain.evidence import Evidence, EvidenceLevel
from swapmaster.domain.mounting_geometry import (
    MountingGeometryStatus,
    assess_transformed_mounting_geometry,
)

CONFIRMED = Evidence(EvidenceLevel.CONFIRMED, method="surveyed datum")
IDENTITY = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
ROT_Z_90 = ((0.0, -1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0))


def point(identifier, coords, frame, evidence=CONFIRMED):
    return MountingPoint(identifier, coords[0], coords[1], coords[2], frame, evidence)


def test_compare_mounting_points_after_explicit_transform():
    source = (point("A", (0.0, 0.0, 0.0), "engine"), point("B", (10.0, 0.0, 0.0), "engine"))
    target = (point("A", (5.0, 2.0, 0.0), "vehicle"), point("B", (5.0, 12.0, 0.0), "vehicle"))
    transform = CoordinateTransform("engine", "vehicle", ROT_Z_90, (5.0, 2.0, 0.0), CONFIRMED)
    result = assess_transformed_mounting_geometry(source, target, transform, tolerance_mm=0.01)
    assert result.status is MountingGeometryStatus.PRELIMINARY_GEOMETRY_MATCH


def test_transform_frame_mismatch_blocks_comparison():
    source = (point("A", (0.0, 0.0, 0.0), "other"),)
    target = (point("A", (0.0, 0.0, 0.0), "vehicle"),)
    transform = CoordinateTransform("engine", "vehicle", IDENTITY, (0.0, 0.0, 0.0), CONFIRMED)
    result = assess_transformed_mounting_geometry(source, target, transform)
    assert result.status is MountingGeometryStatus.DATUM_MISMATCH


def test_transform_or_point_evidence_requires_review():
    source = (point("A", (0.0, 0.0, 0.0), "engine"),)
    target = (point("A", (0.0, 0.0, 0.0), "vehicle"),)
    estimated = Evidence(EvidenceLevel.ESTIMATED, notes="rough transform")
    transform = CoordinateTransform("engine", "vehicle", IDENTITY, (0.0, 0.0, 0.0), estimated)
    result = assess_transformed_mounting_geometry(source, target, transform)
    assert result.status is MountingGeometryStatus.MATCH_REQUIRES_REVIEW


def test_transformed_geometry_mismatch_reported():
    source = (point("A", (0.0, 0.0, 0.0), "engine"),)
    target = (point("A", (2.0, 0.0, 0.0), "vehicle"),)
    transform = CoordinateTransform("engine", "vehicle", IDENTITY, (0.0, 0.0, 0.0), CONFIRMED)
    result = assess_transformed_mounting_geometry(source, target, transform, tolerance_mm=1.0)
    assert result.status is MountingGeometryStatus.GEOMETRY_MISMATCH


def test_missing_transform_blocks_transformed_comparison():
    result = assess_transformed_mounting_geometry((), (), None)
    assert result.status is MountingGeometryStatus.INSUFFICIENT_DATA
