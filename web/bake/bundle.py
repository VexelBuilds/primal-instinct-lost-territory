"""Overlay browser adapters and precomputed immutable data on the Mac source."""

from pathlib import Path
import shutil, zipfile, json

from planes import pack

root = Path(__file__).resolve().parents[1]
source = root.parent / "crossfire"
dest = root / "site"


def build():
    files = {}
    for directory in (source, root / "baked", root / "src"):
        for p in directory.iterdir() if directory.is_dir() else []:
            if (
                p.is_file()
                and not p.name.startswith(".")
                and p.name != "bake_province.py"
            ):
                files[p.name] = p
    with zipfile.ZipFile(
        dest / "island.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=3
    ) as zipf:
        for name, p in sorted(files.items()):
            if p.suffix == ".npz":
                zipf.writestr(name, pack(p), compress_type=zipfile.ZIP_STORED)
                continue
            if p.suffix in (".py", ".inc"):
                text = p.read_text()
                # Only browser assets use byte planes. Leave the original game
                # and authoring tools on their ordinary NumPy archives.
                if "np.load(" in text:
                    assert "from __future__ import" not in text and ".npz" in text
                    text = "import island_arrays\n" + text.replace(
                        "np.load(", "island_arrays.Archive("
                    )
                zipf.writestr(name, text)
                continue
            zipf.write(
                p,
                name,
                compress_type=zipfile.ZIP_STORED
                if p.suffix in (".tex", ".npz", ".png", ".z")
                else zipfile.ZIP_DEFLATED,
            )
        for p in sorted((source / "audio").glob("*.ogg")):
            zipf.writestr("audio/" + p.name, "")
    position = 0
    offsets = {}
    with open(dest / "audio.pack", "wb") as out:
        for p in sorted((source / "audio").glob("*.ogg")):
            data = p.read_bytes()
            out.write(data)
            offsets[p.stem] = [position, len(data)]
            position += len(data)
    (dest / "audio.json").write_text(json.dumps(offsets))
    about = (source / "credits.txt").read_text().split("Runtime components include")[0]
    (dest / "credits.txt").write_text(
        about
        + """Browser edition
The simulation, meshes, animation and sound assets are adapted from the original Crossfire game. The browser version includes a WebGL 2 renderer, Canvas HUD, keyboard and mouse input, Web Audio and browser-local checkpoints.
Pyodide 0.29.3 is included under the Mozilla Public License 2.0.
Unmodified runtime source https://github.com/pyodide/pyodide/tree/0.29.3
Additional components include CPython 3.13, Pillow 11.3.0 and NumPy 2.2.5.
See the accompanying notices and the license files in the Python wheels.
"""
    )
    for f in (dest / "lib").glob("*.whl"):
        with zipfile.ZipFile(f) as wheel:
            for n in wheel.namelist():
                if ".dist-info/" in n and "LICENSE" in n:
                    (
                        dest / "licenses" / (f.name.split("-")[0] + "-browser.txt")
                    ).write_bytes(wheel.read(n))
    shutil.copytree(source / "licenses", dest / "licenses", dirs_exist_ok=True)
    print(
        "Island files",
        len(files),
        "audio",
        len(offsets),
        "size",
        (dest / "island.zip").stat().st_size,
    )


if __name__ == "__main__":
    build()
