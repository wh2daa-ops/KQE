"""Find the CDL that brings one shot to another.

    python match.py shot.mov@3 hero.mov@10 --input slog3 --out match.json

Best on frames that hold the same things. If they don't, put --box and --ref-box
(x,y,width,height fractions) on something both share: a wall, a shirt, a grey card.
The result is a starting point for the eye, and a recipe that lut.py --recipe accepts.
"""
import argparse
import json

import numpy as np

import color
from scopes import crop, load_frame, parse_box

LEVELS = np.arange(5, 96, 5)


def fit(shot, ref):
    """Per-channel slope and offset, then saturation, in DWG/DI."""
    a, b = (np.percentile(v.reshape(-1, 3), LEVELS, axis=0) for v in (shot, ref))
    spread = a.std(0)
    # A flat patch says nothing about contrast, so only move it, don't stretch it
    slope = np.where(spread > 0.004, np.clip(b.std(0) / np.maximum(spread, 1e-9), 0.6, 1.6), 1.0)
    offset = b.mean(0) - a.mean(0) * slope
    cdl = {"slope": slope.tolist(), "offset": offset.tolist(), "power": [1.0] * 3, "saturation": 1.0}

    def chroma(v):
        return float(np.abs(v - color.luma(v)).mean())
    now = chroma(color.apply_cdl(shot, cdl))
    if now > 0.004:
        cdl["saturation"] = float(np.clip(chroma(ref) / now, 0.6, 1.6))
    return {k: [round(n, 5) for n in v] if isinstance(v, list) else round(v, 4) for k, v in cdl.items()}


def gap(a, b):
    a, b = (np.percentile(color.di_to_display(v).reshape(-1, 3), LEVELS, axis=0) for v in (a, b))
    return float(np.abs(a - b).mean() * 100)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("shot")
    ap.add_argument("ref")
    ap.add_argument("--input", default="rec709", choices=color.INPUTS)
    ap.add_argument("--ref-input", choices=color.INPUTS, help="if the reference is a different camera")
    ap.add_argument("--box", type=parse_box)
    ap.add_argument("--ref-box", type=parse_box)
    ap.add_argument("--out", default="match.json")
    a = ap.parse_args()
    if bool(a.box) != bool(a.ref_box):
        ap.error("--box and --ref-box go together")
    shot = crop(color.to_di(load_frame(a.shot), a.input), a.box)
    ref = crop(color.to_di(load_frame(a.ref), a.ref_input or a.input), a.ref_box)
    cdl = fit(shot, ref)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump({"cdl": cdl}, f, indent=2)
    print(json.dumps({"cdl": cdl, "average_gap_percent": {
        "before": round(gap(shot, ref), 2), "after": round(gap(color.apply_cdl(shot, cdl), ref), 2)}}, indent=2))
    if any(s in (0.6, 1.6) for s in [*cdl["slope"], cdl["saturation"]]):
        print("A value hit its limit. The frames are probably too different; match a shared object with --box.")
