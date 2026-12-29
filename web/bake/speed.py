"""Compile and check our self-contained Wasm leaf functions with local clang."""

import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
dest = root / "baked" / "speed.wasm"


def build():
    with tempfile.TemporaryDirectory() as d:
        obj = Path(d) / "kernels.wasm"
        subprocess.run(
            [
                "clang",
                "--target=wasm32",
                "-std=c11",
                "-Wall",
                "-Werror",
                "-ffp-contract=off",
                "-nostdlib",
                "-O3",
                "-fno-builtin",
                "-c",
                str(root / "bake" / "speed.c"),
                "-o",
                str(obj),
            ],
            check=True,
        )
        # Without internal calls or static data there are no relocations.
        # Reject anything requiring a linker or extra host imports.
        subprocess.run(
            [
                "node",
                "-e",
                """
        const w=WebAssembly,m=new w.Module(require('node:fs').readFileSync(process.argv[1]));
        if(w.Module.customSections(m,'reloc.CODE').length ||
           w.Module.customSections(m,'reloc.DATA').length) throw Error('Object needs linking');
        const instance=new w.Instance(m,{env:{__linear_memory:new w.Memory({initial:2}),
            __indirect_function_table:new w.Table({initial:1,element:'anyfunc'})}});
        if(!instance.exports.visible || !instance.exports.chains)throw Error('missing visibility kernel');
        console.log('Compiled',Object.keys(instance.exports));
        """,
                str(obj),
            ],
            check=True,
        )
        dest.write_bytes(obj.read_bytes())


if __name__ == "__main__":
    build()
