"""Tests for end-to-end swap candidate screening service."""
import pytest

from swapmaster.domain.catalog import (
    InterfaceKind,
    MechanicalInterface,
    MountingPoint,
    PowerUnit,
    PropulsionType,
    Transmission,
    VehiclePlatform,
)
from swapmaster.domain.collision import PlacedComponent
from swapmaster.domain.coordinate_transform import CoordinateTransform
from swapmaster.domain.dimensions import Envelope3D
from swapmaster.domain.evidence import Evidence, EvidenceLevel
from swapmaster.domain.placement import PackagingVolume
from swapmaster.domain.swap_candidate import SwapCandidateStatus, assess_swap_candidate

CONFIRMED = Evidence(EvidenceLevel.CONFIRMED, source="verified engineering data")
IDENTITY = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def make_vehicle_and_powertrain():
    vehicle_mounts = (
        MountingPoint("M1", 10.0, 0.0, 0.0, "vehicle", CONFIRMED),
        MountingPoint("M2", 0.0, 10.0, 0.0, "vehicle", CONFIRMED),
        MountingPoint("M3", 0.0, 0.0, 10.0, "vehicle", CONFIRMED),
    )
    engine_mounts = (
        MountingPoint("M1", 0.0, 0.0, 0.0, "engine", CONFIRMED),
        MountingPoint("M2", -10.0, 10.0, 0.0, "engine", CONFIRMED),
        MountingPoint("M3", -10.0, 0.0, 10.0, "engine", CONFIRMED),
    )
    vehicle = VehiclePlatform(
        "vehicle-1",
        "Maker",
        "Model",
        2020,
        CONFIRMED,
        engine_bay=Envelope3D(100.0, 100.0, 100.0, CONFIRMED),
        mounting_points=vehicle_mounts,
    )
    engine = PowerUnit(
        "engine-1",
        "Maker",
        "Engine",
        PropulsionType.COMBUSTION,
        CONFIRMED,
        envelope=Envelope3D(20.0, 20.0, 20.0, CONFIRMED),
        torque_nm=100.0,
        interfaces=(MechanicalInterface(InterfaceKind.BELLHOUSING, "pattern-A", CONFIRMED),),
    )
    gearbox = Transmission(
        "gearbox-1",
        "Maker",
        "Gearbox",
        CONFIRMED,
        envelope=Envelope3D(15.0, 15.0, 15.0, CONFIRMED),
        input_torque_limit_nm=150.0,
        interfaces=(MechanicalInterface(InterfaceKind.BELLHOUSING, "pattern-A", CONFIRMED),),
    )
    volume = PackagingVolume(
        "vehicle",
        (-50.0, -50.0, -50.0),
        (50.0, 50.0, 50.0),
        EvidenceLevel.CONFIRMED,
        (0.0, 0.0, 0.0),
    )
    placed = (
        PlacedComponent(
            engine.identifier,
            engine.envelope,
            CoordinateTransform("engine", "vehicle", IDENTITY, (0.0, 0.0, 0.0), CONFIRMED),
            (0.0, 0.0, 0.0),
        ),
        PlacedComponent(
            gearbox.identifier,
            gearbox.envelope,
            CoordinateTransform("gearbox", "vehicle", IDENTITY, (25.0, 0.0, 0.0), CONFIRMED),
            (0.0, 0.0, 0.0),
        ),
    )
    mount_transform = CoordinateTransform(
        "engine", "vehicle", IDENTITY, (10.0, 0.0, 0.0), CONFIRMED
    )
    return vehicle, engine, gearbox, volume, placed, engine_mounts, mount_transform


def test_candidate_integrates_compatibility_mounts_and_packaging_review():
    (
        vehicle,
        engine,
        gearbox,
        volume,
        placed,
        engine_mounts,
        mount_transform,
    ) = make_vehicle_and_powertrain()
    result = assess_swap_candidate(
        vehicle,
        engine,
        gearbox,
        placed,
        volume,
        engine_mounts,
        mount_transform,
        clearance_mm=1.0
    )
    assert result.status is SwapCandidateStatus.ENGINEERING_REVIEW_REQUIRED
    assert result.packaging.status.value == "preliminary_packaged"
    assert result.mounting_geometry.status.value == "preliminary_geometry_match"
    assert result.compatibility.status.value == "engineering_review_required"


def test_candidate_blocks_when_explicit_engine_or_transmission_placement_missing():
    (
        vehicle,
        engine,
        gearbox,
        volume,
        placed,
        engine_mounts,
        mount_transform,
    ) = make_vehicle_and_powertrain()
    missing_engine = (placed[1],)
    result = assess_swap_candidate(
        vehicle, engine, gearbox, missing_engine, volume, engine_mounts, mount_transform
    )
    assert result.status is SwapCandidateStatus.INSUFFICIENT_DATA
    assert any("engine-1" in reason for reason in result.reasons)


def test_candidate_incompatible_when_engine_bay_dimensions_fail():
    (
        vehicle,
        engine,
        gearbox,
        volume,
        placed,
        engine_mounts,
        mount_transform,
    ) = make_vehicle_and_powertrain()
    too_small_vehicle = VehiclePlatform(
        vehicle.identifier,
        vehicle.manufacturer,
        vehicle.model,
        vehicle.model_year,
        vehicle.evidence,
        engine_bay=Envelope3D(5.0, 5.0, 5.0, CONFIRMED),
        mounting_points=vehicle.mounting_points,
    )
    result = assess_swap_candidate(
        too_small_vehicle, engine, gearbox, placed, volume, engine_mounts, mount_transform
    )
    assert result.status is SwapCandidateStatus.INCOMPATIBLE


def test_candidate_insufficient_when_mounting_data_missing():
    vehicle, engine, gearbox, volume, placed, _, _ = make_vehicle_and_powertrain()
    result = assess_swap_candidate(vehicle, engine, gearbox, placed, volume)
    assert result.status is SwapCandidateStatus.INSUFFICIENT_DATA


def test_invalid_clearance_rejected():
    (
        vehicle,
        engine,
        gearbox,
        volume,
        placed,
        engine_mounts,
        mount_transform,
    ) = make_vehicle_and_powertrain()
    with pytest.raises(ValueError, match="clearance_mm"):
        assess_swap_candidate(
            vehicle,
            engine,
            gearbox,
            placed,
            volume,
            engine_mounts,
            mount_transform,
            clearance_mm=-1
        )


def test_candidate_rejects_placed_envelope_that_differs_from_catalogue():
    vehicle, engine, gearbox, volume, placed, engine_mounts, mount_transform = (
        make_vehicle_and_powertrain()
    )
    wrong_engine = PlacedComponent(
        engine.identifier,
        Envelope3D(30.0, 20.0, 20.0, CONFIRMED),
        placed[0].transform,
        (0.0, 0.0, 0.0),
    )
    result = assess_swap_candidate(
        vehicle,
        engine,
        gearbox,
        (wrong_engine, placed[1]),
        volume,
        engine_mounts,
        mount_transform,
    )
    assert result.status is SwapCandidateStatus.INSUFFICIENT_DATA
    assert any("engine-1" in reason for reason in result.reasons)
