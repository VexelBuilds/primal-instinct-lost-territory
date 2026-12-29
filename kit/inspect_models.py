"""Offline Blender geometry check using the plain arrays in the release."""

from pathlib import Path
import bpy
import numpy as np

bpy.context.preferences.filepaths.use_scripts_auto_execute = False
root = Path(__file__).resolve().parents[1] / "crossfire"
total = triangles = 0
for path in ("residents.npz", "special.npz"):
    with np.load(root / path, allow_pickle=False) as packet:
        pairs = (
            [(k, k[:-1] + "i") for k in packet.files if k.endswith("v")]
            if path.startswith("residents")
            else [(k, "i" + k[1:]) for k in packet.files if k.startswith("v")]
        )
        for v, i in pairs:
            points = packet[v][:, :3]
            faces = packet[i].reshape(-1, 3)
            assert (
                np.isfinite(points).all()
                and faces.min() >= 0
                and faces.max() < len(points)
            )
            mesh = bpy.data.meshes.new(v)
            mesh.from_pydata(points.tolist(), [], faces.tolist())
            mesh.update()
            assert len(mesh.polygons) == len(faces) and all(
                p.index < len(faces) for p in mesh.polygons
            )
            assert sum(p.area for p in mesh.polygons) > 0.001
            triangles += len(faces)
            total += 1
            bpy.data.meshes.remove(mesh)
print(
    "Validated",
    total,
    "meshes,",
    triangles,
    "triangles using Blender",
    bpy.app.version_string,
)
assert total == 21
