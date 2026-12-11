"""Tests for bounded ASCII PLY and OBJ mesh import."""

import pytest

from swapmaster.domain.mesh_import import (
    MeshImportError,
    import_ascii_ply_mesh,
    import_obj_mesh,
)
from swapmaster.domain.scan_import import ScanLengthUnit


OBJ = """
# simple tetrahedron
v 0 0 0
v 10 0 0
v 0 10 0
v 0 0 10
f 1 2 3
f 1 4 2
f -3 -2 -1
f 2/1/1 4/2/1 3/3/1
"""

PLY = """ply
format ascii 1.0
element vertex 4
property float x
property float y
property float z
element face 2
property list uchar int vertex_indices
end_header
0 0 0
1 0 0
0 1 0
0 0 1
3 0 1 2
3 0 3 1
"""


def test_obj_import_converts_units_and_supports_negative_and_slash_indices():
    mesh = import_obj_mesh(
        OBJ,
        source_name="part.obj",
        coordinate_frame="part",
        unit=ScanLengthUnit.CENTIMETRE,
    )
    assert mesh.source_format == "obj"
    assert mesh.vertices_mm[1] == (100.0, 0.0, 0.0)
    assert mesh.faces[2] == (1, 2, 3)
    assert len(mesh.faces) == 4


def test_ply_ascii_import_preserves_faces_and_coordinates():
    mesh = import_ascii_ply_mesh(
        PLY,
        source_name="part.ply",
        coordinate_frame="part",
        unit=ScanLengthUnit.METRE,
    )
    assert mesh.vertices_mm[1] == (1000.0, 0.0, 0.0)
    assert mesh.faces == ((0, 1, 2), (0, 3, 1))


@pytest.mark.parametrize(
    "content",
    [
        "v 0 0 0\nf 1 2 3",
        "v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 0",
        "v nan 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3",
        "v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2",
    ],
)
def test_obj_rejects_malformed_or_out_of_range_geometry(content):
    with pytest.raises(MeshImportError):
        import_obj_mesh(
            content,
            source_name="bad.obj",
            coordinate_frame="part",
            unit=ScanLengthUnit.MILLIMETRE,
        )


def test_obj_enforces_vertex_and_face_limits():
    with pytest.raises(MeshImportError, match="Vertex count"):
        import_obj_mesh(
            OBJ,
            source_name="part.obj",
            coordinate_frame="part",
            unit=ScanLengthUnit.MILLIMETRE,
            max_vertices=3,
        )
    with pytest.raises(MeshImportError, match="Face count"):
        import_obj_mesh(
            OBJ,
            source_name="part.obj",
            coordinate_frame="part",
            unit=ScanLengthUnit.MILLIMETRE,
            max_faces=2,
        )


def test_ply_rejects_binary_and_bad_face_indices():
    with pytest.raises(MeshImportError, match="Only ASCII"):
        import_ascii_ply_mesh(
            PLY.replace("ascii", "binary_little_endian"),
            source_name="bad.ply",
            coordinate_frame="part",
            unit=ScanLengthUnit.MILLIMETRE,
        )
    bad = PLY.replace("3 0 1 2", "3 0 1 9")
    with pytest.raises(MeshImportError, match="outside"):
        import_ascii_ply_mesh(
            bad,
            source_name="bad.ply",
            coordinate_frame="part",
            unit=ScanLengthUnit.MILLIMETRE,
        )
