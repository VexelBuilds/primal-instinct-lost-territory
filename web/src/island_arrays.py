"""Lazy, lossless decoding of the browser's compressed array archives."""

import io
import json
from zipfile import ZipFile

import numpy as np


class Archive:
    def __init__(self, path, allow_pickle=False):
        if allow_pickle:
            raise ValueError("Only numeric and string game assets are supported")
        self.zip = ZipFile(path)
        self.layouts = json.loads(self.zip.comment or b"{}")
        self.files = [name.rsplit(".", 1)[0] for name in self.zip.namelist()]

    def __getitem__(self, key):
        if key not in self.layouts:
            return np.lib.format.read_array(io.BytesIO(self.zip.read(key + ".npy")))
        stride, predictive = self.layouts[key]
        with self.zip.open(key + ".planes") as entry:
            if np.lib.format.read_magic(entry) != (1, 0):
                raise ValueError(f"Unknown array header for {key}")
            shape, _, dtype = np.lib.format.read_array_header_1_0(entry)
            planes = np.frombuffer(entry.read(), np.uint8).reshape(stride, -1)
        if predictive:
            planes = np.cumsum(planes, axis=1, dtype=np.uint8)
        return planes.T.copy().view(dtype).reshape(shape)

    def __contains__(self, key):
        return key in self.files

    def __enter__(self):
        return self

    def close(self):
        self.zip.close()

    def __exit__(self, *_):
        self.close()
