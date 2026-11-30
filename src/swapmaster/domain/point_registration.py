"""Measured point-correspondence rigid registration with explicit residual reporting.

This implementation uses Davenport's quaternion method and a Jacobi eigensolver
for a symmetric 4x4 matrix. It intentionally has no numerical-library dependency.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from math import isfinite, sqrt
from typing import cast

from swapmaster.domain.coordinate_transform import CoordinateTransform, Matrix3, Vector3
from swapmaster.domain.evidence import Evidence, EvidenceLevel


class RegistrationStatus(StrEnum):
    """Residual outcome; even a within-limit result requires human review."""

    WITHIN_RESIDUAL_LIMITS = "within_residual_limits_review_required"
    EXCEEDS_RESIDUAL_LIMITS = "exceeds_residual_limits"
    REVIEW_REQUIRED = "review_required_insufficient_evidence"


@dataclass(frozen=True, slots=True)
class PointCorrespondence:
    """Named measured point coordinates in two distinct frames, in millimetres."""

    point_id: str
    source_mm: Vector3
    target_mm: Vector3
    evidence: Evidence

    def __post_init__(self) -> None:
        if not self.point_id.strip():
            raise ValueError("point_id cannot be blank.")
        for label, point in (("source_mm", self.source_mm), ("target_mm", self.target_mm)):
            if len(point) != 3 or not all(isfinite(value) for value in point):
                raise ValueError(f"{label} must contain three finite coordinates.")


@dataclass(frozen=True, slots=True)
class PointResidual:
    point_id: str
    residual_mm: float


@dataclass(frozen=True, slots=True)
class RegistrationAssessment:
    transform: CoordinateTransform
    residuals: tuple[PointResidual, ...]
    rms_residual_mm: float
    maximum_residual_mm: float
    rms_limit_mm: float
    maximum_limit_mm: float
    status: RegistrationStatus
    reasons: tuple[str, ...]
    review_required: bool = True


def _dot(a: Vector3, b: Vector3) -> float:
    return sum(a[i] * b[i] for i in range(3))


def _subtract(a: Vector3, b: Vector3) -> Vector3:
    return cast(Vector3, tuple(a[i] - b[i] for i in range(3)))


def _cross(a: Vector3, b: Vector3) -> Vector3:
    return cast(Vector3, (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ))


def _norm(vector: Vector3) -> float:
    return sqrt(_dot(vector, vector))


def _largest_eigenvector_symmetric(matrix: list[list[float]]) -> tuple[float, ...]:
    """Jacobi diagonalization; return unit eigenvector of largest eigenvalue."""
    size = 4
    a = [row[:] for row in matrix]
    v = [[1.0 if i == j else 0.0 for j in range(size)] for i in range(size)]
    for _ in range(100):
        p, q = 0, 1
        largest = abs(a[p][q])
        for i in range(size):
            for j in range(i + 1, size):
                if abs(a[i][j]) > largest:
                    largest, p, q = abs(a[i][j]), i, j
        if largest < 1e-14:
            break
        app, aqq, apq = a[p][p], a[q][q], a[p][q]
        tau = (aqq - app) / (2.0 * apq)
        t = (1.0 if tau >= 0 else -1.0) / (abs(tau) + sqrt(1.0 + tau * tau))
        c = 1.0 / sqrt(1.0 + t * t)
        s = t * c
        for k in range(size):
            if k not in (p, q):
                akp, akq = a[k][p], a[k][q]
                a[k][p] = a[p][k] = c * akp - s * akq
                a[k][q] = a[q][k] = s * akp + c * akq
        a[p][p] = app - t * apq
        a[q][q] = aqq + t * apq
        a[p][q] = a[q][p] = 0.0
        for k in range(size):
            vkp, vkq = v[k][p], v[k][q]
            v[k][p] = c * vkp - s * vkq
            v[k][q] = s * vkp + c * vkq
    index = max(range(size), key=lambda i: a[i][i])
    eigenvector = tuple(v[row][index] for row in range(size))
    magnitude = sqrt(sum(value * value for value in eigenvector))
    if magnitude == 0.0 or not isfinite(magnitude):
        raise ValueError("Rigid registration eigensolver failed to produce a valid quaternion.")
    return tuple(value / magnitude for value in eigenvector)


def _quaternion_rotation(q: tuple[float, ...]) -> Matrix3:
    w, x, y, z = q
    return cast(Matrix3, (
        (1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
        (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
        (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)),
    ))


def register_measured_points(
    correspondences: tuple[PointCorrespondence, ...],
    source_frame: str,
    target_frame: str,
    rms_limit_mm: float = 1.0,
    maximum_limit_mm: float = 2.0,
) -> RegistrationAssessment:
    """Fit a no-scale rigid transform and report per-point residuals.

    A minimum of three non-collinear correspondences is required. Thresholds
    assess fit quality only. Registration never grants engineering approval.
    """
    if not source_frame.strip() or not target_frame.strip() or source_frame == target_frame:
        raise ValueError("Registration requires distinct, non-empty frame names.")
    if not isfinite(rms_limit_mm) or rms_limit_mm <= 0:
        raise ValueError("rms_limit_mm must be finite and positive.")
    if not isfinite(maximum_limit_mm) or maximum_limit_mm <= 0:
        raise ValueError("maximum_limit_mm must be finite and positive.")
    if len(correspondences) < 3:
        raise ValueError("At least three point correspondences are required.")
    identifiers = [item.point_id for item in correspondences]
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("Correspondence point IDs must be unique.")

    source_points = tuple(item.source_mm for item in correspondences)
    target_points = tuple(item.target_mm for item in correspondences)
    count = len(correspondences)
    source_center = cast(Vector3, tuple(sum(p[i] for p in source_points) / count for i in range(3)))
    target_center = cast(Vector3, tuple(sum(p[i] for p in target_points) / count for i in range(3)))
    source_centered = tuple(_subtract(p, source_center) for p in source_points)
    target_centered = tuple(_subtract(p, target_center) for p in target_points)

    # Reject source layouts without a stable plane: all points collinear or coincident.
    baseline = max(source_centered, key=_norm)
    if _norm(baseline) <= 1e-9:
        raise ValueError("Correspondence source points are coincident or degenerate.")
    max_cross = max(_norm(_cross(baseline, p)) for p in source_centered)
    if max_cross <= 1e-9 * max(1.0, _norm(baseline) ** 2):
        raise ValueError("Correspondence source points are collinear or degenerate.")

    # B = sum(source * target^T), following the source-to-target quaternion convention.
    b = [[sum(source_centered[n][i] * target_centered[n][j] for n in range(count))
          for j in range(3)] for i in range(3)]
    sxx, syy, szz = b[0][0], b[1][1], b[2][2]
    trace = sxx + syy + szz
    k = [
        [trace, b[1][2] - b[2][1], b[2][0] - b[0][2], b[0][1] - b[1][0]],
        [b[1][2] - b[2][1], sxx - syy - szz, b[0][1] + b[1][0], b[0][2] + b[2][0]],
        [b[2][0] - b[0][2], b[0][1] + b[1][0], -sxx + syy - szz, b[1][2] + b[2][1]],
        [b[0][1] - b[1][0], b[0][2] + b[2][0], b[1][2] + b[2][1], -sxx - syy + szz],
    ]
    quaternion = cast(tuple[float, float, float, float], _largest_eigenvector_symmetric(k))
    rotation = _quaternion_rotation(quaternion)
    rotated_center = cast(Vector3, tuple(sum(rotation[i][j] * source_center[j] for j in range(3))
                                         for i in range(3)))
    translation = cast(Vector3, tuple(target_center[i] - rotated_center[i] for i in range(3)))

    levels = {item.evidence.level for item in correspondences}
    if levels == {EvidenceLevel.CONFIRMED}:
        evidence = Evidence(
            EvidenceLevel.CONFIRMED,
            source="explicit measured point correspondences",
            method="rigid registration using Davenport quaternion fit",
            notes="Fit quality thresholds do not constitute engineering approval.",
        )
    else:
        evidence = Evidence(
            EvidenceLevel.ESTIMATED,
            source="point correspondences with mixed or non-confirmed evidence",
            method="rigid registration using Davenport quaternion fit",
            notes="Human review required; at least one correspondence is not confirmed.",
        )
    transform = CoordinateTransform(source_frame, target_frame, rotation, translation, evidence)
    residuals = tuple(
        PointResidual(
            item.point_id,
            _norm(_subtract(transform.apply(item.source_mm), item.target_mm)),
        )
        for item in correspondences
    )
    rms = sqrt(sum(item.residual_mm ** 2 for item in residuals) / count)
    maximum = max(item.residual_mm for item in residuals)
    within = rms <= rms_limit_mm and maximum <= maximum_limit_mm
    status = (RegistrationStatus.WITHIN_RESIDUAL_LIMITS if within
              else RegistrationStatus.EXCEEDS_RESIDUAL_LIMITS)
    reasons = (
        "Fit uses explicit point pairs and does not apply scale.",
        "Residual limits are geometric quality thresholds, not tolerances for safe fitment.",
        "Human review of source measurements, datum definition and registration is mandatory.",
    )
    return RegistrationAssessment(
        transform, residuals, rms, maximum, rms_limit_mm, maximum_limit_mm, status, reasons,
    )
