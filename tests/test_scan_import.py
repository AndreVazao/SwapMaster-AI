"""Tests for strict point-cloud CSV import."""
import pytest

from swapmaster.domain.scan_import import (
    ScanImportError,
    ScanImportStatus,
    ScanLengthUnit,
    import_scan_csv,
)


def test_header_csv_converts_inches_and_axis_uncertainty():
    data = "point_id,x_in,y_in,z_in,ux,uy,uz\nA,1,2,3,0.1,0.2,0.3\nB,4,5,6,0.1,0.2,0.3"
    result = import_scan_csv(
        data, source_name="scan.csv", coordinate_frame="scan-frame", unit=ScanLengthUnit.INCH
    )
    assert result.status is ScanImportStatus.READY_FOR_ENGINEERING_REVIEW
    assert result.points[0].coordinates_mm == pytest.approx((25.4, 50.8, 76.2))
    assert result.points[0].uncertainty_mm == pytest.approx((2.54, 5.08, 7.62))
    assert result.points[1].point_id == "B"


def test_headerless_xyz_generates_ids_and_missing_uncertainty_requires_review():
    result = import_scan_csv(
        "0,0,0\n1,2,3\n",
        source_name="cloud.csv",
        coordinate_frame="scan",
        unit=ScanLengthUnit.MILLIMETRE,
    )
    assert result.status is ScanImportStatus.REVIEW_REQUIRED
    assert result.points[0].point_id == "P000001"
    assert result.points[1].coordinates_mm == (1.0, 2.0, 3.0)


def test_scalar_uncertainty_and_metric_conversion():
    result = import_scan_csv(
        "x_m,y_m,z_m,u_m\n1,2,3,0.01\n",
        source_name="metric.csv",
        coordinate_frame="scan",
        unit=ScanLengthUnit.METRE,
    )
    assert result.points[0].coordinates_mm == (1000.0, 2000.0, 3000.0)
    assert result.points[0].uncertainty_mm == (10.0, 10.0, 10.0)
    assert result.status is ScanImportStatus.READY_FOR_ENGINEERING_REVIEW


def test_duplicate_ids_invalid_numbers_and_negative_uncertainty_rejected():
    with pytest.raises(ScanImportError, match="duplicate point ID"):
        import_scan_csv(
            "id,x,y,z\nA,1,2,3\nA,4,5,6",
            source_name="dup.csv",
            coordinate_frame="scan",
            unit=ScanLengthUnit.MILLIMETRE,
        )
    with pytest.raises(ScanImportError, match="invalid numeric"):
        import_scan_csv(
            "x,y,z\nq,2,3",
            source_name="bad.csv",
            coordinate_frame="scan",
            unit=ScanLengthUnit.MILLIMETRE,
        )
    with pytest.raises(ScanImportError, match="non-negative"):
        import_scan_csv(
            "x,y,z,u\n1,2,3,-0.5",
            source_name="negative.csv",
            coordinate_frame="scan",
            unit=ScanLengthUnit.MILLIMETRE,
        )


def test_partial_axis_uncertainty_and_bad_header_rejected():
    with pytest.raises(ScanImportError, match="all three"):
        import_scan_csv(
            "x,y,z,ux\n1,2,3,0.1",
            source_name="partial.csv",
            coordinate_frame="scan",
            unit=ScanLengthUnit.MILLIMETRE,
        )
    with pytest.raises(ScanImportError, match="coordinate columns"):
        import_scan_csv(
            "x,y\n1,2",
            source_name="short.csv",
            coordinate_frame="scan",
            unit=ScanLengthUnit.MILLIMETRE,
        )


def test_empty_input_and_point_limit_rejected():
    with pytest.raises(ScanImportError, match="no data"):
        import_scan_csv(
            " \n",
            source_name="empty.csv",
            coordinate_frame="scan",
            unit=ScanLengthUnit.MILLIMETRE,
        )
    with pytest.raises(ScanImportError, match="configured limit"):
        import_scan_csv(
            "0,0,0\n1,1,1",
            source_name="limit.csv",
            coordinate_frame="scan",
            unit=ScanLengthUnit.MILLIMETRE,
            max_points=1,
        )


def test_frame_source_and_unit_are_required_and_validated():
    with pytest.raises(ScanImportError, match="coordinate_frame"):
        import_scan_csv(
            "0,0,0",
            source_name="frame.csv",
            coordinate_frame=" ",
            unit=ScanLengthUnit.MILLIMETRE,
        )
    with pytest.raises(ScanImportError, match="source_name"):
        import_scan_csv(
            "0,0,0",
            source_name=" ",
            coordinate_frame="scan",
            unit=ScanLengthUnit.MILLIMETRE,
        )
    with pytest.raises(ScanImportError, match="unit"):
        import_scan_csv(
            "0,0,0",
            source_name="unit.csv",
            coordinate_frame="scan",
            unit="mm",
        )


def test_coordinate_header_unit_must_match_explicit_unit():
    with pytest.raises(ScanImportError, match="disagree"):
        import_scan_csv(
            "x_in,y_in,z_in\n1,2,3",
            source_name="mislabeled.csv",
            coordinate_frame="scan",
            unit=ScanLengthUnit.MILLIMETRE,
        )


def test_missing_uncertainty_cells_rejected():
    with pytest.raises(ScanImportError, match="uncertainty cells"):
        import_scan_csv(
            "x,y,z,ux,uy,uz\n1,2,3",
            source_name="missing-uncertainty.csv",
            coordinate_frame="scan",
            unit=ScanLengthUnit.MILLIMETRE,
        )


def test_streaming_parser_skips_blank_rows_and_preserves_line_numbers():
    result = import_scan_csv(
        "x_mm,y_mm,z_mm\n\n1,2,3\n\n4,5,6\n",
        source_name="blank-rows.csv",
        coordinate_frame="scan",
        unit=ScanLengthUnit.MILLIMETRE,
    )
    assert len(result.points) == 2
    assert result.points[1].coordinates_mm == (4.0, 5.0, 6.0)


def test_uncertainty_header_unit_must_match_coordinate_unit():
    with pytest.raises(ScanImportError, match="disagree"):
        import_scan_csv(
            "x_in,y_in,z_in,ux_mm,uy_mm,uz_mm\n1,2,3,1,1,1",
            source_name="mixed-unit-uncertainty.csv",
            coordinate_frame="scan",
            unit=ScanLengthUnit.INCH,
        )
