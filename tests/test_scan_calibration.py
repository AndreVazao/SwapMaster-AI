"""Tests for explicit reference-length scan scale calibration."""
import pytest

from swapmaster.domain.evidence import Evidence, EvidenceLevel
from swapmaster.domain.scan_calibration import ScanScaleReference, calibrate_scan_scale
from swapmaster.domain.scan_import import ScanDataset, ScanImportStatus, ScanLengthUnit, ScanPoint

DATASET = ScanDataset(
    "scan.csv",
    "scanner",
    ScanLengthUnit.MILLIMETRE,
    (
        ScanPoint("A", (0.0, 0.0, 0.0), (0.1, 0.1, 0.1)),
        ScanPoint("B", (99.0, 0.0, 0.0), (0.1, 0.1, 0.1)),
        ScanPoint("C", (0.0, 49.5, 0.0), None),
    ),
    ScanImportStatus.REVIEW_REQUIRED,
    Evidence(EvidenceLevel.DOCUMENTED, source="scan.csv"),
    ("Imported CSV points.",),
)


def references():
    return (
        ScanScaleReference("A", "B", 100.0),
        ScanScaleReference("A", "C", 50.0),
    )


def test_calibrates_uniform_scale_about_explicit_origin():
    result = calibrate_scan_scale(DATASET, references())
    assert result.scale_factor == pytest.approx(100.0 / 99.0)
    assert result.dataset.points[1].coordinates_mm[0] == pytest.approx(100.0)
    assert result.dataset.points[2].coordinates_mm[1] == pytest.approx(50.0)
    assert result.review_required is True
    assert result.dataset.status is ScanImportStatus.REVIEW_REQUIRED


def test_origin_and_uncertainty_are_transformed():
    result = calibrate_scan_scale(DATASET, references(), origin_mm=(10.0, 0.0, 0.0))
    assert result.dataset.points[0].coordinates_mm[0] == pytest.approx(
        10.0 - 10.0 * 100.0 / 99.0
    )
    assert result.dataset.points[1].uncertainty_mm is not None
    assert result.dataset.points[1].uncertainty_mm[0] >= 0.1


def test_rejects_insufficient_missing_duplicate_and_inconsistent_references():
    with pytest.raises(ValueError, match="At least two"):
        calibrate_scan_scale(DATASET, (ScanScaleReference("A", "B", 100.0),))
    with pytest.raises(ValueError, match="missing"):
        calibrate_scan_scale(
            DATASET,
            (ScanScaleReference("A", "B", 100.0), ScanScaleReference("A", "MISSING", 50.0)),
        )
    with pytest.raises(ValueError, match="unique"):
        calibrate_scan_scale(
            DATASET,
            (ScanScaleReference("A", "B", 100.0), ScanScaleReference("B", "A", 100.0)),
        )
    with pytest.raises(ValueError, match="disagree"):
        calibrate_scan_scale(
            DATASET,
            (ScanScaleReference("A", "B", 100.0), ScanScaleReference("A", "C", 80.0)),
        )


def test_rejects_invalid_limits_and_reference_lengths():
    with pytest.raises(ValueError, match="finite and non-negative"):
        calibrate_scan_scale(DATASET, (), maximum_relative_deviation=-1.0)
    with pytest.raises(ValueError, match="positive"):
        ScanScaleReference("A", "B", 0.0)
