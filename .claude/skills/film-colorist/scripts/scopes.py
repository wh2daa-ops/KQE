"""Measure a frame the way a colorist reads scopes.

    python scopes.py frame.png
    python scopes.py clip.mov@12.5 --input slog3 --box 0.42,0.2,0.1,0.15 --png scopes.png

clip.mov@12.5 means the frame at 12.5 seconds (no @ = the middle of the clip).
--input  what the pixels are encoded as. Log is shown through a neutral conversion.
--box    x,y,width,height as fractions of the frame. Put it on a face to read skin.
"""
import argparse
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import color

CB_CR = np.array([[-0.2126, -0.7152, 0.9278], [0.7874, -0.7152, -0.0722]]) / np.array([[1.8556], [1.5748]])
SKIN_LINE = 123.0  # degrees counter-clockwise from +Cb: the in-phase line on a vectorscope


def probe(path):
    """Stream facts, after checking that the tools and the file are there."""
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise SystemExit(f"{tool} not found. Install FFmpeg and make sure it is on PATH.")
    if not Path(path).is_file():
        raise SystemExit(f"no such file: {path}")
    run = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-of", "json", "-show_entries",
                          "stream=color_space,color_transfer,codec_name,pix_fmt:format=duration", str(path)],
                         capture_output=True, text=True)
    info = json.loads(run.stdout or "{}")
    if not info.get("streams"):
        raise SystemExit(f"cannot read a picture from {path}\n{run.stderr.strip()}")
    return {**info["streams"][0], "duration": float(info.get("format", {}).get("duration") or 0)}


def to_rgb(info):
    """Scale options for YUV to RGB. FFmpeg assumes Rec.601 for untagged video, which shifts HD hues."""
    untagged = info.get("color_space", "unknown") == "unknown"
    return ":in_color_matrix=bt709" if untagged and info["pix_fmt"].startswith("yuv") and info["codec_name"] != "mjpeg" else ""


def detect_input(info):
    """Only HDR is reliably tagged. Log video usually claims to be Rec.709, so a person or their eyes must say."""
    if info.get("color_transfer") == "smpte2084":
        raise SystemExit("This is PQ HDR video, which isn't supported. Export it as HLG, log or Rec.709 first.")
    return "hlg" if info.get("color_transfer") == "arib-std-b67" else "rec709"


def load_frame(spec, width=960):
    """Read one frame of a video or image as float RGB, 0-1, at 16 bits, turned upright."""
    path, _, at = str(spec).rpartition("@")
    try:
        at = float(at)
    except ValueError:
        path, at = str(spec), None
    info = probe(path)
    duration = info["duration"]
    if at is None:
        at = duration / 2 if duration > 0.5 else 0
    elif duration and at >= duration:
        raise SystemExit(f"{path} is {duration:.2f}s long, so there is no frame at {at}s")
    seek = ["-ss", str(at)] if at else []
    run = subprocess.run(["ffmpeg", "-v", "error", *seek, "-i", path, "-frames:v", "1", "-vf",
                          f"scale='min({width},iw)':-1:flags=area{to_rgb(info)}", "-f", "image2pipe", "-c:v", "ppm",
                          "-pix_fmt", "rgb48be", "-"], capture_output=True)
    header = run.stdout.split(b"\n", 3)  # P6, "width height", 65535, pixels
    if len(header) != 4:
        raise SystemExit(f"could not decode {path}\n{run.stderr.decode(errors='replace').strip()}")
    w, h = map(int, header[1].split())
    return np.frombuffer(header[3], ">u2").reshape(h, w, 3) / 65535


def save_image(rgb, path):
    Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype("uint8")).save(path)


def crop(img, box):
    if not box:
        return img
    x, y, w, h = box
    H, W = img.shape[:2]
    part = img[round(y * H):round((y + h) * H), round(x * W):round((x + w) * W)]
    if not part.size:
        raise SystemExit("--box is empty; give x,y,width,height as fractions between 0 and 1")
    return part


def parse_box(text):
    box = [float(v) for v in text.split(",")]
    if len(box) != 4 or min(box) < 0 or max(box) > 1:
        raise argparse.ArgumentTypeError("need x,y,width,height as fractions between 0 and 1")
    return box


def measure(img, box=None):
    """Numbers for a display-referred Rec.709 image. Levels are percent of signal (IRE)."""
    px = img.reshape(-1, 3)
    y = color.luma(px)[:, 0]
    lo, hi = np.percentile(y, [5, 95])
    bands = {"shadows": y <= lo, "midtones": (y >= np.percentile(y, 40)) & (y <= np.percentile(y, 60)),
             "highlights": y >= hi}
    cb, cr = CB_CR @ px.T

    def pct(v):
        return [round(float(n) * 100, 1) for n in np.atleast_1d(v)]

    out = {
        "luma_percentiles": dict(zip(("p1", "p10", "p50", "p90", "p99"), pct(np.percentile(y, [1, 10, 50, 90, 99])))),
        "rgb_by_band": {name: pct(np.median(px[m], 0)) for name, m in bands.items()},
        "clipped_white_percent": dict(zip("rgb", pct((px >= 0.998).mean(0)))),
        "crushed_black_percent": dict(zip("rgb", pct((px <= 0.002).mean(0)))),
        "mean_chroma": round(float(np.hypot(cb, cr).mean()) * 100, 1),
    }
    notes = []
    p = out["luma_percentiles"]
    if max(out["clipped_white_percent"].values()) > 1:
        notes.append("More than 1% of a channel is clipped at white. Check whether the source holds that detail.")
    if max(out["crushed_black_percent"].values()) > 3:
        notes.append("More than 3% of a channel is at zero. Check that the shadow detail is meant to be gone.")
    if p["p99"] - p["p1"] < 45:
        notes.append("Very low contrast. Either flat light, or log footage that has not been converted.")
    for name in ("shadows", "highlights"):
        r, g, b = out["rgb_by_band"][name]
        if max(r, g, b) - min(r, g, b) > 4:
            low, mid, high = np.argsort([r, g, b])
            level = (r, g, b)
            # two strong channels make a secondary: red + green without blue is yellow
            lead = (("red", "green", "blue")[high] if level[high] - level[mid] > level[mid] - level[low]
                    else ("cyan", "magenta", "yellow")[low])
            notes.append(f"{name.capitalize()} lean {lead} (R {r} G {g} B {b}). Only a cast if that area should be neutral.")
    if box:
        part = crop(img, box).reshape(-1, 3)
        r, g, b = np.median(part, 0)
        cb, cr = CB_CR @ np.array([r, g, b])
        angle = float(np.degrees(np.arctan2(cr, cb)) % 360)
        off = (angle - SKIN_LINE + 180) % 360 - 180
        out["box"] = {"rgb": pct([r, g, b]), "luma": pct(color.luma(np.array([r, g, b])))[0],
                      "vectorscope_angle": round(angle, 1), "degrees_off_skin_line": round(off, 1),
                      "chroma": round(float(np.hypot(cb, cr)) * 100, 1)}
        if out["box"]["chroma"] < 2:
            notes.append("The box is nearly neutral, so its angle means little.")
        elif abs(off) > 8:
            notes.append(f"If the box is skin in neutral light, it sits {abs(off):.0f} degrees "
                         f"toward {'red/magenta' if off < 0 else 'yellow/green'}.")
    out["notes"] = notes
    return out


def _trace(density, tint):
    v = np.clip(density / max(np.percentile(density[density > 0], 97), 1e-9), 0, 1) ** 0.5 if density.any() else density
    return v[..., None] * np.array(tint)


def draw(img, path, box=None):
    """Frame, luma waveform, RGB parade and vectorscope in one image."""
    W, H = 640, 360
    x = np.broadcast_to(np.linspace(0, 1, img.shape[1]), img.shape[:2]).ravel()

    def wave(channel, tint, width):
        hist = np.histogram2d(1 - channel.ravel(), x, bins=(H, width), range=((0, 1), (0, 1)))[0]
        return _trace(hist, tint)

    third = W // 3
    waveform = wave(color.luma(img)[..., 0], (0.85, 1, 0.85), W)
    parade = np.zeros((H, W, 3))
    for i, tint in enumerate(((1, 0.25, 0.2), (0.25, 1, 0.3), (0.35, 0.5, 1))):
        parade[:, i * third:(i + 1) * third] = wave(img[..., i], tint, third)
    cb, cr = CB_CR @ img.reshape(-1, 3).T
    vec = np.zeros((H, W, 3))
    left = (W - H) // 2
    vec[:, left:left + H] = _trace(np.histogram2d(-cr, cb, bins=(H, H), range=((-0.5, 0.5),) * 2)[0], (0.8, 1, 0.8))

    frame = Image.fromarray((np.clip(img, 0, 1) * 255).astype("uint8"))
    if box:
        fw, fh = frame.size
        ImageDraw.Draw(frame).rectangle([box[0] * fw, box[1] * fh, (box[0] + box[2]) * fw, (box[1] + box[3]) * fh],
                                        outline="white", width=3)
    frame.thumbnail((W, H))
    sheet = Image.new("RGB", (2 * W + 10, 2 * H + 10), (28, 28, 28))
    sheet.paste(frame, ((W - frame.width) // 2, (H - frame.height) // 2))
    for panel, pos in ((waveform, (W + 10, 0)), (parade, (0, H + 10)), (vec, (W + 10, H + 10))):
        sheet.paste(Image.fromarray((np.clip(panel, 0, 1) * 255).astype("uint8")), pos)
    d = ImageDraw.Draw(sheet)
    for ox, oy in ((W + 10, 0), (0, H + 10)):
        for level in (0, 25, 50, 75, 100):
            ly = oy + min(H - 1, round(H * (1 - level / 100)))
            d.line([ox, ly, ox + W, ly], fill=(75, 75, 75))
            d.text((ox + 3, ly - 12 if level < 100 else ly + 2), str(level), fill=(170, 170, 170))
    cx, cy, a = W + 10 + W // 2, H + 10 + H // 2, np.radians(SKIN_LINE)
    d.line([cx, cy, cx + np.cos(a) * H / 2.2, cy - np.sin(a) * H / 2.2], fill=(230, 170, 120), width=2)
    d.text((cx + np.cos(a) * H / 2.2 - 60, cy - np.sin(a) * H / 2.2), "skin line", fill=(230, 170, 120))
    for name, rgb in (("R", (1, 0, 0)), ("Y", (1, 1, 0)), ("G", (0, 1, 0)), ("C", (0, 1, 1)), ("B", (0, 0, 1)), ("M", (1, 0, 1))):
        u, v = CB_CR @ np.array(rgb) * 0.75  # targets sit at 75% bars
        d.rectangle([cx + u * H - 5, cy - v * H - 5, cx + u * H + 5, cy - v * H + 5], outline=(110, 110, 110))
        d.text((cx + u * H + 8, cy - v * H - 6), name, fill=(170, 170, 170))
    sheet.save(path)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("frame")
    ap.add_argument("--input", default="rec709", choices=color.INPUTS)
    ap.add_argument("--box", type=parse_box)
    ap.add_argument("--png", help="also draw the scopes to this file")
    a = ap.parse_args()
    picture = load_frame(a.frame)
    if a.input != "rec709":
        picture = color.di_to_display(color.to_di(picture, a.input), a.input)
    if a.png:
        draw(picture, a.png, a.box)
    print(json.dumps(measure(picture, a.box), indent=2))
