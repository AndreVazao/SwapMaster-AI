"""Strict ASCII PLY and Wavefront OBJ mesh import with explicit units and limits."""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import TypeAlias

from swapmaster.domain.evidence import Evidence, EvidenceLevel
from swapmaster.domain.scan_import import _UNIT_TO_MM, ScanLengthUnit

Face: TypeAlias = tuple[int, ...]
Vector3: TypeAlias = tuple[float, float, float]


class MeshImportError(ValueError):
    """Raised when a mesh file is malformed or exceeds configured limits."""


@dataclass(frozen=True, slots=True)
class MeshDataset:
    source_name: str
    source_format: str
    coordinate_frame: str
    source_unit: ScanLengthUnit
    vertices_mm: tuple[Vector3, ...]
    faces: tuple[Face, ...]
    evidence: Evidence
    notes: tuple[str, ...]


def _validate_metadata(
    source_name: str,
    coordinate_frame: str,
    unit: ScanLengthUnit,
    max_vertices: int,
    max_faces: int,
) -> None:
    if not source_name.strip() or not coordinate_frame.strip():
        raise MeshImportError("source_name and coordinate_frame must be non-empty.")
    if not isinstance(unit, ScanLengthUnit):
        raise MeshImportError("unit must be an explicit ScanLengthUnit.")
    for name, value in (("max_vertices", max_vertices), ("max_faces", max_faces)):
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            raise MeshImportError(f"{name} must be a positive integer.")


def _coordinate(parts: list[str], line: int, factor: float) -> Vector3:
    if len(parts) < 4:
        raise MeshImportError(f"Line {line}: vertex requires three coordinates.")
    try:
        values = tuple(float(value) * factor for value in parts[1:4])
    except ValueError as exc:
        raise MeshImportError(f"Line {line}: invalid vertex coordinate.") from exc
    if len(values) != 3 or not all(isfinite(value) for value in values):
        raise MeshImportError(f"Line {line}: vertex coordinates must be finite.")
    return (values[0], values[1], values[2])


def _face(indices: list[int], vertex_count: int, line: int) -> Face:
    if len(indices) < 3:
        raise MeshImportError(f"Line {line}: a face must reference at least three vertices.")
    if any(index < 0 or index >= vertex_count for index in indices):
        raise MeshImportError(f"Line {line}: face references a vertex outside the mesh.")
    if len(set(indices)) < 3:
        raise MeshImportError(f"Line {line}: face must contain at least three unique vertices.")
    return tuple(indices)


def import_obj_mesh(
    text: str,
    *,
    source_name: str,
    coordinate_frame: str,
    unit: ScanLengthUnit,
    max_vertices: int = 1_000_000,
    max_faces: int = 1_000_000,
) -> MeshDataset:
    """Import OBJ vertices and polygon faces; texture/normal indices are ignored."""
    _validate_metadata(source_name, coordinate_frame, unit, max_vertices, max_faces)
    factor = _UNIT_TO_MM[unit]
    vertices: list[Vector3] = []
    faces: list[Face] = []
    for line_number, raw in enumerate(text.splitlines(), start=1):
        content = raw.partition("#")[0].strip()
        if not content:
            continue
        parts = content.split()
        if parts[0] == "v":
            if len(vertices) >= max_vertices:
                raise MeshImportError(f"Vertex count exceeds configured limit ({max_vertices}).")
            vertices.append(_coordinate(parts, line_number, factor))
        elif parts[0] == "f":
            if len(faces) >= max_faces:
                raise MeshImportError(f"Face count exceeds configured limit ({max_faces}).")
            try:
                indices = []
                for token in parts[1:]:
                    raw_index = int(token.split("/", 1)[0])
                    if raw_index == 0:
                        raise ValueError
                    indices.append(raw_index - 1 if raw_index > 0 else len(vertices) + raw_index)
            except ValueError as exc:
                raise MeshImportError(f"Line {line_number}: invalid OBJ face index.") from exc
            faces.append(_face(indices, len(vertices), line_number))
        elif parts[0] not in {"o", "g", "s", "usemtl", "mtllib", "vt", "vn"}:
            raise MeshImportError(f"Line {line_number}: unsupported OBJ record {parts[0]!r}.")
    if not vertices or not faces:
        raise MeshImportError("OBJ mesh must contain vertices and faces.")
    return _dataset(source_name, "obj", coordinate_frame, unit, vertices, faces)


def import_ascii_ply_mesh(
    text: str,
    *,
    source_name: str,
    coordinate_frame: str,
    unit: ScanLengthUnit,
    max_vertices: int = 1_000_000,
    max_faces: int = 1_000_000,
) -> MeshDataset:
    """Import ASCII PLY with XYZ vertices and polygon vertex_indices."""
    _validate_metadata(source_name, coordinate_frame, unit, max_vertices, max_faces)
    lines = text.splitlines()
    if not lines or lines[0].strip() != "ply":
        raise MeshImportError("PLY header must start with 'ply'.")
    if len(lines) > 2_000_000:
        raise MeshImportError("PLY line count exceeds the configured safety limit.")
    format_seen = False
    current_element = ""
    vertex_count: int | None = None
    face_count: int | None = None
    vertex_properties: list[str] = []
    face_index_property = False
    end_header = None
    for index, raw in enumerate(lines[1:], start=1):
        parts = raw.split()
        if not parts or parts[0] in {"comment", "obj_info"}:
            continue
        if parts[0] == "format":
            if len(parts) != 3 or parts[1] != "ascii" or parts[2] != "1.0":
                raise MeshImportError("Only ASCII PLY format version 1.0 is supported.")
            format_seen = True
        elif parts[0] == "element":
            if len(parts) != 3:
                raise MeshImportError(f"Line {index + 1}: malformed PLY element.")
            current_element = parts[1]
            try:
                count = int(parts[2])
            except ValueError as exc:
                raise MeshImportError(f"Line {index + 1}: invalid PLY element count.") from exc
            if count < 0:
                raise MeshImportError("PLY element counts cannot be negative.")
            if current_element == "vertex":
                vertex_count = count
            elif current_element == "face":
                face_count = count
        elif parts[0] == "property":
            if current_element == "vertex":
                if len(parts) != 3 or parts[1] == "list":
                    raise MeshImportError("PLY vertex properties must be scalar.")
                vertex_properties.append(parts[2])
            elif current_element == "face" and len(parts) == 5 and parts[1] == "list":
                if parts[4] in {"vertex_indices", "vertex_index"}:
                    face_index_property = True
        elif parts[0] == "end_header":
            end_header = index
            break
        else:
            raise MeshImportError(f"Unsupported PLY header directive {parts[0]!r}.")
    if not format_seen or end_header is None or vertex_count is None or face_count is None:
        raise MeshImportError("PLY header is missing format, vertex/face elements or end_header.")
    if vertex_count < 3 or face_count < 1:
        raise MeshImportError("PLY mesh must declare at least three vertices and one face.")
    if vertex_count > max_vertices or face_count > max_faces:
        raise MeshImportError("PLY element count exceeds configured mesh limits.")
    if not all(axis in vertex_properties for axis in ("x", "y", "z")):
        raise MeshImportError("PLY vertex element must define scalar x, y and z properties.")
    if not face_index_property:
        raise MeshImportError("PLY face element must define a vertex_indices list property.")
    vertex_start = end_header + 1
    if len(lines) < vertex_start + vertex_count + face_count:
        raise MeshImportError("PLY body contains fewer records than declared in its header.")
    factor = _UNIT_TO_MM[unit]
    x_idx, y_idx, z_idx = (vertex_properties.index(axis) for axis in ("x", "y", "z"))
    vertices: list[Vector3] = []
    for offset in range(vertex_count):
        line_number = vertex_start + offset + 1
        parts = lines[vertex_start + offset].split()
        if len(parts) != len(vertex_properties):
            raise MeshImportError(f"Line {line_number}: PLY vertex property count mismatch.")
        vertices.append(
            _coordinate(
                ["v", parts[x_idx], parts[y_idx], parts[z_idx]],
                line_number,
                factor,
            )
        )
    faces: list[Face] = []
    face_start = vertex_start + vertex_count
    for offset in range(face_count):
        line_number = face_start + offset + 1
        parts = lines[face_start + offset].split()
        try:
            count = int(parts[0])
            indices = [int(value) for value in parts[1:]]
        except (ValueError, IndexError) as exc:
            raise MeshImportError(f"Line {line_number}: malformed PLY face.") from exc
        if count != len(indices):
            raise MeshImportError(f"Line {line_number}: PLY face index count mismatch.")
        faces.append(_face(indices, len(vertices), line_number))
    return _dataset(source_name, "ply", coordinate_frame, unit, vertices, faces)


def _dataset(
    source_name: str,
    source_format: str,
    coordinate_frame: str,
    unit: ScanLengthUnit,
    vertices: list[Vector3],
    faces: list[Face],
) -> MeshDataset:
    return MeshDataset(
        source_name,
        source_format,
        coordinate_frame,
        unit,
        tuple(vertices),
        tuple(faces),
        Evidence(
            EvidenceLevel.DOCUMENTED,
            source=source_name,
            method=f"{source_format.upper()} mesh import; unit conversion to millimetres",
            notes="Import validates topology indices but does not repair or certify mesh geometry.",
        ),
        (
            "Coordinates are stored in millimetres in an explicit named frame.",
            "Polygon faces are preserved; normals, materials and texture data are not imported.",
            "No mesh repair, watertightness, manifold, scale calibration or metrology "
            "validation is performed.",
            "Engineering review remains mandatory before design or manufacturing use.",
        ),
    )
