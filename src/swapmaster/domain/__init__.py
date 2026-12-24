"""Core domain models and deterministic engineering rules."""

from swapmaster.domain.assembly_packaging import (
    AssemblyPackagingAssessment,
    AssemblyPackagingStatus,
    ComponentPlacementResult,
    assess_powertrain_assembly,
)
from swapmaster.domain.catalog import (
    InterfaceAssessment,
    InterfaceKind,
    InterfaceStatus,
    MechanicalInterface,
    MountingPoint,
    PowerUnit,
    PropulsionType,
    Transmission,
    VehiclePlatform,
    assess_interface_compatibility,
)
from swapmaster.domain.collision import (
    CollisionAssessment,
    CollisionStatus,
    PlacedComponent,
    assess_component_pair,
)
from swapmaster.domain.compatibility import (
    CompatibilityAssessment,
    CompatibilityStatus,
    CriterionAssessment,
    CriterionStatus,
    assess_powertrain_candidate,
)
from swapmaster.domain.coordinate_transform import CoordinateTransform
from swapmaster.domain.dimensions import Envelope3D
from swapmaster.domain.evidence import Evidence, EvidenceLevel
from swapmaster.domain.fitment import FitmentAssessment, FitmentStatus, assess_envelope
from swapmaster.domain.measurement import (
    DataReadiness,
    DataReadinessAssessment,
    EngineeringDatum,
    MeasurementHistory,
    MeasurementUnit,
    assess_required_measurements,
)
from swapmaster.domain.mesh_import import (
    MeshDataset,
    MeshImportError,
    import_ascii_ply_mesh,
    import_obj_mesh,
)
from swapmaster.domain.mounting_geometry import (
    MountingGeometryAssessment,
    MountingGeometryStatus,
    assess_mounting_geometry,
    assess_transformed_mounting_geometry,
)
from swapmaster.domain.placement import (
    PackagingVolume,
    PlacementAssessment,
    PlacementStatus,
    assess_envelope_placement,
)
from swapmaster.domain.point_registration import (
    PointCorrespondence,
    PointResidual,
    RegistrationAssessment,
    RegistrationStatus,
    register_measured_points,
)
from swapmaster.domain.project import SwapProject
from swapmaster.domain.scan_calibration import (
    ScanCalibrationResult,
    ScanScaleReference,
    calibrate_scan_scale,
)
from swapmaster.domain.scan_import import (
    ScanDataset,
    ScanImportError,
    ScanImportStatus,
    ScanLengthUnit,
    ScanPoint,
    import_scan_csv,
)
from swapmaster.domain.scan_registration import ScanRegistrationResult, register_scan_dataset
from swapmaster.domain.swap_candidate import (
    SwapCandidateAssessment,
    SwapCandidateStatus,
    assess_swap_candidate,
)

__all__ = [
    "SwapProject",
    "CoordinateTransform",
    "ScanCalibrationResult",
    "ScanScaleReference",
    "calibrate_scan_scale",
    "ScanRegistrationResult",
    "register_scan_dataset",
    "ScanDataset",
    "ScanImportError",
    "ScanImportStatus",
    "ScanLengthUnit",
    "ScanPoint",
    "import_scan_csv",
    "SwapCandidateAssessment",
    "SwapCandidateStatus",
    "assess_swap_candidate",
    "AssemblyPackagingAssessment",
    "AssemblyPackagingStatus",
    "ComponentPlacementResult",
    "assess_powertrain_assembly",
    "CollisionAssessment",
    "CollisionStatus",
    "PlacedComponent",
    "assess_component_pair",
    "PackagingVolume",
    "PlacementAssessment",
    "PlacementStatus",
    "assess_envelope_placement",
    "PointCorrespondence",
    "PointResidual",
    "RegistrationAssessment",
    "RegistrationStatus",
    "register_measured_points",
    "CompatibilityAssessment",
    "CompatibilityStatus",
    "CriterionAssessment",
    "CriterionStatus",
    "DataReadiness",
    "DataReadinessAssessment",
    "EngineeringDatum",
    "Envelope3D",
    "Evidence",
    "EvidenceLevel",
    "FitmentAssessment",
    "FitmentStatus",
    "InterfaceAssessment",
    "InterfaceKind",
    "InterfaceStatus",
    "MeasurementHistory",
    "MeasurementUnit",
    "MechanicalInterface",
    "MeshDataset",
    "MeshImportError",
    "import_ascii_ply_mesh",
    "import_obj_mesh",
    "MountingGeometryAssessment",
    "MountingGeometryStatus",
    "MountingPoint",
    "PowerUnit",
    "PropulsionType",
    "Transmission",
    "VehiclePlatform",
    "assess_envelope",
    "assess_required_measurements",
    "assess_interface_compatibility",
    "assess_mounting_geometry",
    "assess_transformed_mounting_geometry",
    "assess_powertrain_candidate",
]
