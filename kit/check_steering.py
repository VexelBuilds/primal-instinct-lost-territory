"""Verify that the moving bars contact the frame, even at full lock."""

from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

bpy.context.preferences.filepaths.use_scripts_auto_execute = False
baked = Path(__file__).resolve().parents[1] / "web/baked"
for model, pivot_z in ((4, -0.406), (3, -0.405), (9, -0.383)):
    packet = baked / ("watercraft.npz" if model == 9 else "scene.npz")
    with np.load(packet, allow_pickle=False) as scene:
        data = scene[f"model{model}"]
        faces = scene[f"wheels{model}"].reshape(-1, 3)
        joints = data[:, 10]
        fixed = faces[joints[faces[:, 0]] == 0]
        turning = faces[joints[faces[:, 0]] == 5]
        points = data[:, :3].astype(float)
        frame = BVHTree.FromPolygons(
            points.tolist(), fixed.tolist(), all_triangles=True
        )
        pivot = np.array([0, 0, pivot_z])
        for angle in (0.0, -0.6, 0.6):
            c, s = np.cos(angle), np.sin(angle)
            rotated = (points - pivot) @ [[c, 0, -s], [0, 1, 0], [s, 0, c]] + pivot
            controls = BVHTree.FromPolygons(
                rotated.tolist(), turning.tolist(), all_triangles=True
            )
            hits = frame.overlap(controls)
            assert any(
                np.linalg.norm((points[fixed[i]].mean(axis=0) - pivot)[[0, 2]]) < 0.12
                for i, _ in hits
            ), (model, angle, "steering assembly disconnected")
        print(model, "connected at center and both steering limits")
