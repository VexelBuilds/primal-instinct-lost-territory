"""Create an offline HTML application with the original assets and WASM runtime."""

from pathlib import Path
import base64, html, re, sys
from bundle import build, root, dest


def encode(p):
    return base64.b64encode(p.read_bytes()).decode("ascii")


def standalone(output):
    doc = (
        (dest / "index.html")
        .read_text()
        .replace('<link rel="preload" href="landing.jpg" as="image" fetchpriority="high">','')
        .replace(
            '"landing.jpg"',
            '"data:image/jpeg;base64,' + encode(dest / "landing.jpg") + '"',
        )
    )

    def inline(m):
        body = (dest / m[1]).read_text()
        assert "</script" not in body.lower()
        return "<script>\n" + body + "\n</script>"

    doc = doc.replace(
        '<script src="lib/pyodide.js">',
        '<script src="lib/pyodide.asm.js"></script>\n<script src="lib/pyodide.js">',
    )
    scripts = re.compile('<script src="(.*?)"></script>')
    files = (
        dest / "island.zip",
        dest / "audio.pack",
        dest / "audio.json",
        *[
            f
            for f in (dest / "lib").iterdir()
            if f.suffix in {".wasm", ".zip", ".json", ".whl"}
        ],
    )
    # Split payloads so browsers that limit the length of a text node never
    # need to construct one giant DOM string before the loading screen draws.
    tags = []
    for p in files:
        content = encode(p)
        for start in range(0, len(content), 2**20):
            tags.append(
                '<script type="application/x-crossfire" data-asset="'
                + p.name
                + '">'
                + content[start : start + 2**20]
                + "</script>"
            )
    notice = (dest / "credits.txt").read_text() + "\n"
    for p in sorted((dest / "licenses").rglob("*")):
        if p.is_file() and not p.name.startswith("."):
            notice += (
                "\n"
                + str(p.relative_to(dest))
                + "\n"
                + p.read_text(errors="replace")
                + "\n"
            )
    tags.append('<pre hidden id="credits">' + html.escape(notice) + "</pre>")
    tags.append("<script>" + (root / "bake" / "embedded.js").read_text() + "</script>")
    doc = doc.replace(
        '<script src="lib/pyodide.asm.js">',
        "\n".join(tags) + '\n<script src="lib/pyodide.asm.js">',
    )
    output.write_text(scripts.sub(inline, doc))
    print(output, output.stat().st_size)


if __name__ == "__main__":
    build()
    standalone(Path(sys.argv[1]) if len(sys.argv) > 1 else root / "Lost-Territory.html")
