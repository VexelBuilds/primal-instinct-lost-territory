"""Reorder interleaved mesh and texture bytes before ZIP, without quantizing."""

from ast import literal_eval
from io import BytesIO
import json
from struct import unpack_from
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


def split(data):
    # Preserve the whole NPY header, including any padding. Keep little arrays,
    # labels and Fortran layouts as ordinary NPY members.
    if len(data) < 16384 or data[:8] != b"\x93NUMPY\x01\x00":
        return None
    start = 10 + unpack_from("<H", data, 8)[0]
    spec = literal_eval(data[10:start].decode("latin1"))
    shape = spec["shape"]
    dtype = spec["descr"]
    if spec["fortran_order"] or not shape or dtype[1] not in "fiu":
        return None
    item = int(dtype[2:])
    stride = item * (shape[-1] if len(shape) > 1 and shape[-1] <= 64 else 1)
    raw = data[start:]
    if stride == 1 or len(raw) % stride:
        return None
    planes = [raw[i::stride] for i in range(stride)]
    predictive = item == 1 and len(raw) > 500000
    if predictive:
        for i, row in enumerate(planes):
            planes[i] = row[:1] + bytes((a - b) & 255 for a, b in zip(row[1:], row))
    return data[:start] + b"".join(planes), [stride, predictive]


def pack(path):
    target = BytesIO()
    metadata = {}
    with (
        ZipFile(path) as source,
        ZipFile(target, "w", ZIP_DEFLATED, compresslevel=5) as dest,
    ):
        for entry in source.infolist():
            data = source.read(entry)
            packed = split(data)
            if packed is not None:
                data, layout = packed
                metadata[entry.filename[:-4]] = layout
            name = entry.filename if not packed else entry.filename[:-4] + ".planes"
            dest.writestr(
                ZipInfo(name), data, compress_type=ZIP_DEFLATED, compresslevel=5
            )
        dest.comment = json.dumps(metadata, separators=(",", ":")).encode("ascii")
    return target.getvalue()
