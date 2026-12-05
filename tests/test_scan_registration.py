"""Tests for applying rigid registration to imported scan datasets."""
from math import isclose

import pytest

from swapmaster.domain.evidence import Evidence, EvidenceLevel
from swapmaster.domain.point_registration import PointCorrespondence
from swapmaster.domain.scan_import import ScanLengthUnit, import_scan_csv
from swapmaster.domain.scan_registration import register_scan_dataset

CONFIRMED = Evidence(EvidenceLevel.CONFIRMED, method="surveyed reference points")


def make_dataset():
    return import_scan_csv(
        "id,x,y,z,ux,uy,uz\n"
        "A,0,0,0,0.1,0.2,0.3\n"
        "B,10,0,0,0.1,0.2,0.3\n"
        "C,0,10,0,0.1,0.2,0.3\n"
        "D,0,0,10,0.1,0.2,0.3\n"
        "E,2,3,4,0.1,0.2,0.3\n",
        source_name="test scan",
        coordinate_frame="scan",
        unit=ScanLengthUnit.MILLIMETRE,
    )


def make_correspondences(data=None):
    points = (data or make_dataset()).points[:4]
    return tuple(
        PointCorrespondence(
            point.point_id,
            point.coordinates_mm,
            (-point.coordinates_mm[1] + 8.0,
             point.coordinates_mm[0] - 3.0,
             point.coordinates_mm[2] + 5.0),
            CONFIRMED,
        )
        for point in points
    )


def test_registers_entire_dataset_and_preserves_ids_and_uncertainty():
    result = register_scan_dataset(make_dataset(), make_correspondences(), "vehicle")
    assert result.transformed_point_count == 5
    assert result.dataset.coordinate_frame == "vehicle"
    assert result.dataset.status.value == "review_required_uncertainty_missing"
    assert result.review_required
    assert tuple(p.point_id for p in result.dataset.points) == ("A", "B", "C", "D", "E")
    mapped = result.dataset.points[4]
    assert all(
        isclose(a, b, abs_tol=1e-8)
        for a, b in zip(mapped.coordinates_mm, (5.0, -1.0, 9.0), strict=True)
    )
    assert mapped.uncertainty_mm is not None
    assert all(value >= 0 for value in mapped.uncertainty_mm)


def test_rejects_source_coordinates_that_do_not_match_dataset():
    pairs = list(make_correspondences())
    first = pairs[0]
    pairs[0] = PointCorrespondence(
        first.point_id, (99.0, 0.0, 0.0), first.target_mm, first.evidence
    )
    with pytest.raises(ValueError, match="do not match"):
        register_scan_dataset(make_dataset(), tuple(pairs), "vehicle")


def test_rejects_missing_ids_and_same_target_frame():
    data = make_dataset()
    with pytest.raises(ValueError, match="missing"):
        register_scan_dataset(
            data,
            (*make_correspondences(data)[:3],
             PointCorrespondence("missing", (1, 1, 1), (1, 1, 1), CONFIRMED)),
            "vehicle",
        )
    with pytest.raises(ValueError, match="differ"):
        register_scan_dataset(data, make_correspondences(data), "scan")


def test_dataset_without_uncertainty_stays_review_required():
    raw = import_scan_csv(
        "0,0,0\n10,0,0\n0,10,0\n0,0,10\n",
        source_name="legacy scan",
        coordinate_frame="raw",
        unit=ScanLengthUnit.MILLIMETRE,
    )
    refs = tuple(
        PointCorrespondence(
            point.point_id,
            point.coordinates_mm,
            (point.coordinates_mm[0] + 1, point.coordinates_mm[1] + 2,
             point.coordinates_mm[2] + 3),
            CONFIRMED,
        )
        for point in raw.points
    )
    result = register_scan_dataset(raw, refs, "datum")
    assert all(point.uncertainty_mm is None for point in result.dataset.points)
    assert result.review_required
