"""Build a self-contained offline viewer from the original vector movie.

Optional personal stills stay inside build/collect. No network or Flash required.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
import inspect_sky

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "build/collect"
PICTURES = [
    ("gear", "Equipment check", "The test command equipped the hat and the melee weapon together."),
    ("firstfree", "Two attachment trials", "The large orange shapes test two separate attachment methods. They are diagnostic fixtures."),
    ("forward", "After walking", "The character moved ahead. The ball stayed at the test origin."),
    ("lastfree", "Where the ball stopped", "A second camera angle shows the failed link after the turn and the return walk."),
]


def transform(m):
    return [round(float(v), 6) for v in m[:2].T.flat]


def placements(layers):
    return [[index, transform(matrix), alpha] for index, matrix, alpha in layers]


def css(rgba):
    r, g, b, a = np.rint(rgba).astype(int)
    return f"rgba({r},{g},{b},{a / 255:.5f})"


def symbol(item):
    if isinstance(item, list):
        return {"children": placements(item)}
    kind, _, rings, gradient, color = item
    result = {"rings": [r.tolist() for r in rings]}
    if not kind:
        result["color"] = css(color)
    else:
        result["radial"] = kind == 18
        result["transform"] = transform(gradient)
        # Retain the breakpoints of each linear span of the SWF color ramp.
        slope = np.abs(np.diff(color.astype(float), n=2, axis=0))
        indices = [0, *(np.where(slope.max(axis=1) > .0002)[0]+1), 255]
        result["stops"] = [[int(i)/255, css(color[i])] for i in indices]
    return result


def data_url(image):
    with Image.open(image) as source:
        src = source.convert("RGB")
    data = io.BytesIO()
    src.save(data, "JPEG", quality=94, subsampling=0)
    return "data:image/jpeg;base64," + base64.b64encode(data.getvalue()).decode("ascii")


def main():
    if not __debug__:
        sys.exit("Run without Python optimization.")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--shots", type=Path, help="Optional directory with the named local PNGs")
    p.add_argument("--prefix", default="", help="Optional shared prefix for the four screenshot names")
    args = p.parse_args()
    if args.prefix and (Path(args.prefix).name != args.prefix or "/" in args.prefix or "\\" in args.prefix):
        p.error("Use a filename prefix without directories.")
    movie = OUT / "preview/sky.swf"
    if not movie.is_file():
        p.error("Run python -B collector/check.py first.")
    lib, frames = inspect_sky.decode(movie.read_bytes())
    pages = []
    if args.shots:
        for basename, name, text in PICTURES:
            path = args.shots / (args.prefix + basename + ".png")
            if path.is_file():
                pages.append(["IN-GAME TEST", name, text, data_url(path)])
        if not pages:
            p.error("No matching capture files.")
    pages.extend([
        ["MATERIAL PREVIEW", "Scrap Roll & Star Token",
         "Original melee controller and token. This image is a studio render of the assets.", data_url(ROOT / "docs/gear.png")],
        ["VECTOR PREVIEW", "The Star Keeper",
         "A 4.2-second offering sequence. Camera travel and inventory rewards are pending.", None],
    ])
    payload = {"pages": pages, "library": {k: symbol(v) for k, v in lib.items()},
               "frames": [placements(f) for f in frames[:253]], "fps": 60}
    template = (HERE/"lightbox.html.in").read_text("utf8")
    assert template.count("__EMBEDDED_DATA__") == 1
    result = template.replace("__EMBEDDED_DATA__", json.dumps(payload, separators=(",", ":")).replace("<", r"\u003c"))
    target = OUT / "lightbox.html"
    if target.resolve() != target:
        raise ValueError("Linked output path")
    target.write_text(result, encoding="utf8")
    print(f"Wrote {len(pages)} pages to build/collect/lightbox.html")


if __name__ == "__main__":
    main()
