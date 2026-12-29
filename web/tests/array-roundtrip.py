"""Ensure shipping vertex, image and collision data matches authoring assets bit for bit."""

import io
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np

web = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(web / "src"))
from island_arrays import Archive  # noqa: E402

files = {}
for directory in (web.parent / "crossfire", web / "baked", web / "src"):
    files.update({path.name: path for path in directory.glob("*.npz")})
count = size = 0
with ZipFile(web / "site" / "island.zip") as bundle:
    assert set(files) == {p for p in bundle.namelist() if p.endswith(".npz")}
    for filename, path in files.items():
        with (
            np.load(path) as source,
            Archive(io.BytesIO(bundle.read(filename))) as decoded,
        ):
            assert source.files == decoded.files
            for key in source.files:
                a, b = source[key], decoded[key]
                assert (a.dtype, a.shape) == (b.dtype, b.shape), (filename, key)
                assert a.tobytes() == b.tobytes(), (filename, key)
                count += 1
                size += a.nbytes
print("PASS", len(files), "archives,", count, "arrays,", size, "bytes equal")
