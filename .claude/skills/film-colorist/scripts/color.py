"""Camera curves, gamuts and grading operations. Everything is numpy, shape (..., 3).

Working space for every grade is DaVinci Wide Gamut / DaVinci Intermediate (DWG/DI),
the same space Resolve uses for its recommended colour-managed setup.
"""
import numpy as np

D65 = (0.3127, 0.3290)
MID_GRAY_DI = 0.336043  # 18% gray in DaVinci Intermediate

# xy primaries, from each manufacturer's white paper
GAMUTS = {
    "rec709": ((0.64, 0.33), (0.30, 0.60), (0.15, 0.06)),
    "rec2020": ((0.708, 0.292), (0.170, 0.797), (0.131, 0.046)),
    "dwg": ((0.8000, 0.3130), (0.1682, 0.9877), (0.0790, -0.1155)),
    "sgamut3cine": ((0.766, 0.275), (0.225, 0.800), (0.089, -0.087)),
    "sgamut3": ((0.730, 0.280), (0.140, 0.855), (0.100, -0.050)),
    "awg3": ((0.6840, 0.3130), (0.2210, 0.8480), (0.0861, -0.1020)),
    "awg4": ((0.7347, 0.2653), (0.1424, 0.8576), (0.0991, -0.0308)),
    "vgamut": ((0.730, 0.280), (0.165, 0.840), (0.100, -0.030)),
    "cinemagamut": ((0.740, 0.270), (0.170, 1.140), (0.080, -0.100)),
    "rwg": ((0.780308, 0.304253), (0.121595, 1.493994), (0.095612, -0.084589)),
    "dgamut": ((0.71, 0.31), (0.21, 0.88), (0.09, -0.08)),
    "bmdwg": ((0.7177215, 0.3171181), (0.2280410, 0.8615690), (0.1005841, -0.0820452)),
}


def rgb_to_xyz(gamut):
    xy = np.array(GAMUTS[gamut])
    prim = np.stack([xy[:, 0], xy[:, 1], 1 - xy.sum(1)])
    white = np.array([D65[0], D65[1], 1 - sum(D65)]) / D65[1]
    return prim * np.linalg.solve(prim, white)


def convert_gamut(rgb, src, dst):
    if src == dst:
        return rgb
    return rgb @ np.linalg.solve(rgb_to_xyz(dst), rgb_to_xyz(src)).T


# ---- log curves: code value (0-1) to scene linear, 0.18 = middle gray ----

def _arri_style(cut, a, b, c, d, e, f):
    return lambda x: np.where(x > e * cut + f, (10 ** ((x - d) / c) - b) / a, (x - f) / e)


def _slog3(x):
    cv = x * 1023
    return np.where(cv >= 171.2102946929, 10 ** ((cv - 420) / 261.5) * 0.19 - 0.01,
                    (cv - 95) * 0.01125 / (171.2102946929 - 95))


def _logc4(x):
    a, b, c = (2**18 - 16) / 117.45, (1023 - 95) / 1023, 95 / 1023
    s = 7 * np.log(2) * 2 ** (7 - 14 * c / b) / (a * b)
    t = (2 ** (14 * (-c / b) + 6) - 64) / a
    return np.where(x >= 0, (2 ** (14 * (x - c) / b + 6) - 64) / a, x * s + t)


def _vlog(x):
    return np.where(x < 0.181, (x - 0.125) / 5.6, 10 ** ((x - 0.598206) / 0.241514) - 0.00873)


def _clog2(x):
    d = x - 0.092864125
    return 0.9 * np.sign(d) * (10 ** (np.abs(d) / 0.24136077) - 1) / 87.099375


def _clog3(x):
    low = -(10 ** ((0.12783901 - x) / 0.36726845) - 1) / 14.98325
    mid = (x - 0.12512219) / 1.9754798
    high = (10 ** ((x - 0.12240537) / 0.36726845) - 1) / 14.98325
    return 0.9 * np.where(x < 0.097465473, low, np.where(x <= 0.15277891, mid, high))


def _log3g10(x):
    return np.where(x < 0, x / 15.1927, (10 ** (np.maximum(x, 0) / 0.224282) - 1) / 155.975327) - 0.01


def _applelog(x):
    r0, rt, c, b, g, d = -0.05641088, 0.01, 47.28711236, 0.00964052, 0.08550479, 0.69336945
    pt = c * (rt - r0) ** 2
    return np.where(x >= pt, 2 ** ((x - d) / g) - b, np.sqrt(np.maximum(x, 0) / c) + r0)


def _nlog(x):
    cv = x * 1023
    return np.where(cv < 452, (cv / 650) ** 3 - 0.0075, np.exp((cv - 619) / 150))


def _dlog(x):
    return np.where(x <= 0.14, (x - 0.0929) / 6.025, (10 ** (3.89616 * x - 2.27752) - 0.0108) / 0.9892)


def _bmdfilm5(x):
    return np.where(x < 8.283605932402494 * 0.005 + 0.09246575342465753,
                    (x - 0.09246575342465753) / 8.283605932402494,
                    np.exp((x - 0.5300133392291939) / 0.08692876065491224) - 0.005494072432257808)


def di_decode(x):
    return np.where(x <= 0.02740668, x / 10.44426855, 2 ** (x / 0.07329248 - 7) - 0.0075)


def di_encode(x):
    return np.where(x <= 0.00262409, x * 10.44426855,
                    (np.log2(np.maximum(x, 0.00262409) + 0.0075) + 7) * 0.07329248)


# ---- display rendering: a filmic curve, NOT a copy of Resolve's own tone mapping ----
# 18% gray lands at 10% display light (38% signal at gamma 2.4); 6 stops over gray reaches white.

_P, _WHITE = 1.3, 0.18 * 2**6
_K = 0.1 ** (1 / _P)
_S = 0.18 * _WHITE * (1 - _K) / (_K * _WHITE - 0.18)
_M = ((_WHITE + _S) / _WHITE) ** _P


def _compress_gamut(rgb, start, limit=1.3):
    """Ease colours that fall outside Rec.709 back in, instead of clipping them flat."""
    peak = rgb.max(-1, keepdims=True)
    safe = np.where(peak > 1e-6, peak, 1)
    dist = (peak - rgb) / safe
    scale = (limit - start) / ((limit - start) / (1 - start) - 1)
    over = np.maximum(dist - start, 0)
    eased = np.where(dist > start, start + over / (1 + over / scale), dist)
    return np.where(peak > 1e-6, peak - eased * safe, rgb)


def di_to_display(di, source=None):
    """DWG/DI to Rec.709 gamma 2.4. Rec.709 and HLG sources already fit, so only overshoots are eased."""
    start = 0.98 if source in ("rec709", "hlg") else 0.75
    lin = np.maximum(_compress_gamut(convert_gamut(di_decode(di), "dwg", "rec709"), start), 0)
    return np.clip(_M * (lin / (lin + _S)) ** _P, 0, 1) ** (1 / 2.4)


def display_to_linear(v):
    """Undo the display curve so Rec.709 footage can be graded in the same working space."""
    r = (np.clip(v, 0, 1) ** 2.4 / _M) ** (1 / _P)
    return _S * r / (1 - r)


def _hlg(x):
    """Phone HDR. HLG was designed so its signal also reads as a normal SDR picture on a Rec.2020 screen.
    Using that keeps the bright walls and skies that phones record far above the 75% reference white."""
    light = convert_gamut(np.clip(x, 0, 1) ** 2.4, "rec2020", "rec709")
    return display_to_linear(np.maximum(_compress_gamut(light, 0.75), 0) ** (1 / 2.4))


# name: (gamut, decode, what the camera menu calls it)
INPUTS = {
    "slog3": ("sgamut3cine", _slog3, "Sony S-Log3 / S-Gamut3.Cine"),
    "slog3-sg3": ("sgamut3", _slog3, "Sony S-Log3 / S-Gamut3"),
    "logc3": ("awg3", _arri_style(0.010591, 5.555556, 0.052272, 0.247190, 0.385537, 5.367655, 0.092809),
              "ARRI LogC3 EI 800 / Wide Gamut 3"),
    "logc4": ("awg4", _logc4, "ARRI LogC4 / Wide Gamut 4"),
    "vlog": ("vgamut", _vlog, "Panasonic V-Log / V-Gamut"),
    "clog2": ("cinemagamut", _clog2, "Canon Log 2 / Cinema Gamut"),
    "clog3": ("cinemagamut", _clog3, "Canon Log 3 / Cinema Gamut"),
    "log3g10": ("rwg", _log3g10, "RED Log3G10 / REDWideGamutRGB"),
    "bmdfilm5": ("bmdwg", _bmdfilm5, "Blackmagic Film Gen 5 / Wide Gamut"),
    "applelog": ("rec2020", _applelog, "Apple Log / Rec.2020"),
    "hlg": ("rec709", _hlg, "HLG HDR / Rec.2020 (iPhone and other phone HDR video)"),
    "nlog": ("rec2020", _nlog, "Nikon N-Log / Rec.2020"),
    "flog2": ("rec2020", _arri_style(0.000889, 5.555556, 0.064829, 0.245281, 0.384316, 8.799461, 0.092864),
              "Fujifilm F-Log2 / F-Gamut"),
    "dlog": ("dgamut", _dlog, "DJI D-Log / D-Gamut (not D-Log M)"),
    "di": ("dwg", di_decode, "DaVinci Intermediate / DaVinci Wide Gamut"),
    "rec709": ("rec709", display_to_linear, "Rec.709 display-referred (already normal contrast)"),
}


def to_di(rgb, source):
    gamut, decode, _ = INPUTS[source]
    return di_encode(convert_gamut(decode(np.asarray(rgb, float)), gamut, "dwg"))


# ---- grading operations, all on DWG/DI values ----

HUES = {"red": 0, "skin": 25, "yellow": 60, "green": 120, "cyan": 180, "blue": 240, "magenta": 300}
LUMA = rgb_to_xyz("rec709")[1]

DEFAULTS = {
    "exposure": 0.0,      # stops
    "temp": 0.0,          # stops of red against blue, + is warmer
    "tint": 0.0,          # stops of green, + is greener
    "cdl": None,          # {"slope": [r,g,b], "offset": [...], "power": [...], "saturation": n}
    "contrast": 1.0,
    "pivot": MID_GRAY_DI,
    "black_floor": 0.0,   # DI level blacks ease into; about 0.09-0.16 reads as faded print
    "white_ceiling": 1.0, # DI level highlights ease into; about 0.55-0.7 reads as creamy
    "shadow_tint": [0, 0.0],     # [hue in degrees, amount], fades to zero at the pivot
    "highlight_tint": [0, 0.0],
    "saturation": 1.0,
    "density": 0.0,       # darkens colour as it gets more saturated, the way dye does
    "hue_shift": {},      # {"green": 20} rotates by degrees toward the next hue up
    "hue_sat": {},        # {"blue": 0.7} multiplies saturation around that hue
    "strength": 1.0,      # mix with the untouched image
}


def luma(rgb):
    return (rgb @ LUMA)[..., None]


def _hue_vector(degrees):
    """RGB offset pointing at a hue (scalar or array of degrees), with no effect on luma."""
    v = np.cos(np.radians(np.asarray(degrees, float)[..., None] - np.array([0, 120, 240])))
    return v - luma(v)


def _hue_weight(hue, name):
    width = 25 if name == "skin" else 50
    away = np.abs((hue - HUES[name] + 180) % 360 - 180)
    return np.where(away < width, np.cos(np.pi * away / width) / 2 + 0.5, 0)


def _hue_and_chroma(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    x, y = r - (g + b) / 2, (g - b) * np.sqrt(3) / 2
    return np.degrees(np.arctan2(y, x)) % 360, np.hypot(x, y)


def _smooth_floor(x, floor, width=0.06):
    return floor + width * np.logaddexp(0, (x - floor) / width) if floor > 0 else x


def apply_cdl(rgb, cdl):
    slope, offset, power = (np.array(cdl.get(k, d), float)
                            for k, d in (("slope", [1] * 3), ("offset", [0] * 3), ("power", [1] * 3)))
    out = rgb * slope + offset
    out = np.where(out > 0, np.maximum(out, 0) ** power, out)
    y = luma(out)
    return y + (out - y) * cdl.get("saturation", 1.0)


def check_recipe(recipe):
    unknown = set(recipe) - set(DEFAULTS) - {"note"}
    if unknown:
        raise ValueError(f"unknown recipe key(s) {sorted(unknown)}; valid keys: {sorted(DEFAULTS)}")
    for key in ("hue_shift", "hue_sat"):
        bad = set(recipe.get(key, {})) - set(HUES)
        if bad:
            raise ValueError(f"{key}: unknown hue(s) {sorted(bad)}; valid hues: {list(HUES)}")
    return {**DEFAULTS, **recipe}


def grade(di, recipe):
    """Apply a recipe to DWG/DI values in a fixed, photographic order."""
    p = check_recipe(recipe)
    x = di

    gain = p["exposure"] + np.array([p["temp"] / 2, p["tint"], -p["temp"] / 2])
    if gain.any():
        x = di_encode(di_decode(x) * 2.0**gain)
    if p["cdl"]:
        x = apply_cdl(x, p["cdl"])

    x = p["pivot"] + (x - p["pivot"]) * p["contrast"]
    x = _smooth_floor(x, p["black_floor"])
    if p["white_ceiling"] < 1:
        x = -_smooth_floor(1 - x, 1 - p["white_ceiling"]) + 1

    # Colour work happens around luma so it does not disturb the contrast set above
    y = luma(x)
    hue, chroma = _hue_and_chroma(x)
    sat = p["saturation"] * np.ones(hue.shape)
    for name, amount in p["hue_sat"].items():
        sat = sat * (1 + (amount - 1) * _hue_weight(hue, name))
    diff = x - y
    if p["hue_shift"]:
        shift = sum(amount * _hue_weight(hue, name) for name, amount in p["hue_shift"].items())
        diff = diff + (_hue_vector(hue + shift) - _hue_vector(hue)) * chroma[..., None] * 2 / 3
    x = y + diff * sat[..., None] - p["density"] * (chroma * sat)[..., None]

    split = np.clip((y - p["pivot"]) / 0.25, -1, 1)
    for (degrees, amount), weight in ((p["shadow_tint"], np.maximum(-split, 0)),
                                      (p["highlight_tint"], np.maximum(split, 0))):
        if amount:
            x = x + _hue_vector(degrees) * amount * weight * weight * (3 - 2 * weight)

    return di + (x - di) * p["strength"]
