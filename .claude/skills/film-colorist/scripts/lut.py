"""Turn a look or recipe into a .cube LUT, and preview it on a real frame.

    python lut.py --list
    python lut.py --look film-print --input slog3 --out film.cube --preview clip.mov@8 --preview-out compare.png
    python lut.py --look film-print --set contrast=1.15 --set hue_sat.blue=0.8 --space di --out film_di.cube

--space display  camera log (or Rec.709) in, finished Rec.709 gamma 2.4 out. One node does everything.
--space di       DaVinci Wide Gamut / Intermediate in and out. For a colour-managed node tree,
                 placed before the output transform. Preferred inside Resolve.
"""
import argparse
import json
from pathlib import Path

import numpy as np

import color
from scopes import load_frame, save_image

LOOKS = json.loads((Path(__file__).parent / "looks.json").read_text(encoding="utf-8"))


def build_recipe(look, recipe_file, overrides):
    recipe = json.loads(json.dumps(LOOKS[look])) if look else {}
    if recipe_file:
        recipe.update(json.loads(Path(recipe_file).read_text(encoding="utf-8")))
    for item in overrides:
        key, eq, value = item.partition("=")
        if not eq:
            raise SystemExit(f"--set needs key=value, got {item!r}")
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            raise SystemExit(f"--set {key}: {value!r} is not a number or a JSON list")
        key, dot, sub = key.partition(".")
        if dot:
            recipe.setdefault(key, {})[sub] = value
        else:
            recipe[key] = value
    try:
        return color.check_recipe(recipe)
    except ValueError as e:
        raise SystemExit(str(e))


def render(rgb, source, recipe, space="display"):
    out = color.grade(color.to_di(rgb, source), recipe)
    return color.di_to_display(out, source) if space == "display" else out


def write_cube(path, source, recipe, space, size=33, title="look"):
    axis = np.linspace(0, 1, size)
    b, g, r = np.meshgrid(axis, axis, axis, indexing="ij")  # red changes fastest in a .cube
    table = render(np.stack([r, g, b], -1).reshape(-1, 3), "di" if space == "di" else source, recipe, space)
    described = color.INPUTS["di" if space == "di" else source][2]
    target = described if space == "di" else "Rec.709 gamma 2.4"
    with open(path, "w", encoding="ascii", newline="\n") as f:
        f.write(f'TITLE "{title}"\n# Input: {described}\n# Output: {target}\nLUT_3D_SIZE {size}\n')
        np.savetxt(f, np.clip(table, 0, 1), fmt="%.6f")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true", help="show looks, inputs and recipe keys")
    ap.add_argument("--look", choices=LOOKS)
    ap.add_argument("--recipe", help="JSON file of recipe keys, such as one written by match.py")
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE")
    ap.add_argument("--input", default="rec709", choices=color.INPUTS)
    ap.add_argument("--space", default="display", choices=("display", "di"))
    ap.add_argument("--size", type=int, default=33, choices=(17, 33, 65))
    ap.add_argument("--out", help="the .cube file to write")
    ap.add_argument("--preview", help="image or video to preview on, encoded as --input")
    ap.add_argument("--preview-out", default="preview.png", help="neutral conversion left, grade right")
    a = ap.parse_args()

    if a.list:
        print("Looks:", *(f"  {n:16} {v['note']}" for n, v in LOOKS.items()), sep="\n")
        print("Inputs:", *(f"  {n:16} {v[2]}" for n, v in color.INPUTS.items()), sep="\n")
        print("Recipe keys and defaults:", json.dumps(color.DEFAULTS))
        raise SystemExit
    if not (a.out or a.preview):
        ap.error("give --out, --preview, or --list")
    chosen = build_recipe(a.look, a.recipe, a.set)
    if a.out:
        write_cube(a.out, a.input, chosen, a.space, a.size, a.look or "custom")
        print("wrote", a.out)
    if a.preview:
        frame = load_frame(a.preview)
        before = render(frame, a.input, {})
        save_image(np.concatenate([before, render(frame, a.input, chosen)], 1), a.preview_out)
        print("wrote", a.preview_out)
