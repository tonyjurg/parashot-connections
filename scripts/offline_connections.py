"""Bundle the explorer and its data into a single local HTML file."""
import argparse
import html
import json
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "docs"


def bundle(target):
    def read(name):
        return (SOURCE / name).read_text(encoding="utf-8")
    page = read("index.html")
    page = page.replace('<link rel="stylesheet" href="style.css">',
                        '<style>\n' + read("style.css") + '\n</style>')
    page = page.replace('<script defer src="explore.js?v=parashot"></script>', '')
    page = page.replace('<a href="LICENSE-parallels.txt">license</a>', 'MIT license below')
    page = page.replace('<a href="https://github.com/tonyjurg/Parashot-Connections/blob/main/scripts/build_connections.py">Rebuild the matrix</a>.',
                        '<details><summary>Parallels license</summary><pre style="white-space:pre-wrap">'
                        + html.escape(read("LICENSE-parallels.txt")) + '</pre></details>')
    paths = [SOURCE / "matrix.json", *sorted((SOURCE / "parashot").glob("*.json"))]
    assets = {p.relative_to(SOURCE).with_suffix("").as_posix(): json.loads(p.read_text(encoding="utf-8"))
              for p in paths}
    raw = json.dumps(assets, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    script = read("explore.js")
    script = (script[:script.index("async function json(name)")] +
              "async function json(name) { return embedded[name]; }\n\n" +
              script[script.index("function loadReading"):])
    page = page.replace("</body>", "<script>\n'use strict';\nconst embedded = " + raw +
                        ";\n" + script + "\n</script>\n</body>")
    target.write_text(page, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path)
    bundle(parser.parse_args().target)
