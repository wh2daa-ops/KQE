"""
Circus night short from 18 phone clips, keeping the live sound (music + applause).

- Order of the show: light-show opening → aerial straps → aerial silk → winter ensemble
  → standing poodles → roller-skate spin → tightrope → aerial finale
- Performers are small in wide phone shots, so each shot is punched in (crop) on the act
- Original audio per shot with 0.25 s crossfades, gentle compression, -14 LUFS; clips stabilised
- Captions (Korean bold + English) only in the Shorts safe zone

Usage:  python -m reels.footage.circus <clips> [-o out.mp4]
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from ..common import _loudness_filter
from .terenkur_night_upbeat import F, SANS_B, clamp, pop, soft_text

W, H, FPS = 1080, 1920, 30
XF = 0.25
GOLD = (255, 214, 120)

# (file time stamp, source start, length, Korean, English)
# (file time stamp, source start, length, Korean, English, zoom, centre y 0-1)
SEGS = [
    ("160744", 1.0, 3.5, None, None, 1.0, 0.5),
    ("161811", 1.0, 4.0, "막이 오르자마자 공중으로", "Straight up into the air", 1.15, 0.45),
    ("162101", 2.0, 4.0, "숨 참고 보게 되는 순간", "Hold your breath...", 1.2, 0.45),
    ("162037", 3.0, 4.0, "무대 위 겨울 동화", "A winter fairy tale", 1.15, 0.55),
    ("162655", 4.0, 5.0, "그리고 오늘의 진짜 스타들", "And tonight's real stars", 1.5, 0.62),
    ("162453", 3.0, 4.0, "박수 안 칠 수가 없죠", "How could you not clap?", 1.5, 0.55),
    ("163500", 2.0, 4.0, "롤러스케이트 위에서 빙글빙글", "Spinning on roller skates", 1.4, 0.55),
    ("165817", 3.0, 5.0, "줄 위에서 부채 하나로", "On a wire, with just a fan", 1.4, 0.6),
    ("170733", 6.0, 6.0, "끝까지 눈을 뗄 수 없던 밤", "Couldn't look away all night", 1.15, 0.45),
]


def timeline():
    starts, t = [], 0.0
    for i, s in enumerate(SEGS):
        starts.append(t)
        t += s[2] - (XF if i < len(SEGS) - 1 else 0)
    return starts, t


def cut(src, s0, dur, td, i, z=1.0, cy=0.5):
    """Trim with audio → 1080x1920 → vidstab (video); audio copied through as PCM."""
    raw, trf, out = Path(td) / f"r{i}.mkv", Path(td) / f"s{i}.trf", Path(td) / f"s{i}.mkv"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{s0}", "-t", f"{dur}", "-i", str(src),
                    "-vf", f"fps={FPS},scale={W}:{H},crop={W / z:.0f}:{H / z:.0f}:{(W - W / z) / 2:.0f}:"
                    f"{min(max(cy * H - H / z / 2, 0), H - H / z):.0f},scale={W}:{H}:flags=lanczos,"
                    "eq=contrast=1.06:saturation=1.1:gamma=1.04,hqdn3d=2:2:4:4,unsharp=5:5:0.25",
                    "-af", "aresample=48000", "-c:v", "libx264", "-crf", "12", "-preset", "fast",
                    "-c:a", "pcm_s16le", "-ac", "2", str(raw)], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-vf",
                    f"vidstabdetect=shakiness=6:accuracy=12:result={trf}", "-f", "null", "-"], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-vf",
                    f"vidstabtransform=input={trf}:smoothing=20:zoom=4:interpol=bicubic",
                    "-c:v", "libx264", "-crf", "12", "-preset", "fast", "-c:a", "copy", str(out)], check=True)
    return out


def base(srcs, td):
    by = {p.stem.rsplit("_", 1)[-1]: p for p in srcs}
    files = [cut(by[k], s0, d, td, i, z, cy) for i, (k, s0, d, _, _, z, cy) in enumerate(SEGS)]
    starts, total = timeline()
    inputs, ch = [], []
    for f in files:
        inputs += ["-i", str(f)]
    pv, pa = "0:v", "0:a"
    for i in range(1, len(files)):
        ch.append(f"[{pv}][{i}:v]xfade=transition=fade:duration={XF}:offset={starts[i]:.3f}[v{i}]")
        ch.append(f"[{pa}][{i}:a]acrossfade=d={XF}:c1=tri:c2=tri[a{i}]")
        pv, pa = f"v{i}", f"a{i}"
    out = Path(td) / "base.mkv"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(ch),
                    "-map", f"[{pv}]", "-map", f"[{pa}]", "-c:v", "libx264", "-crf", "14", "-preset", "fast",
                    "-c:a", "pcm_s16le", str(out)], check=True)
    return out, total


def draw(img, t, starts, total):
    # title card
    if t < SEGS[0][2]:
        k = 1.0 if t < 0.05 else max(0.6, pop(t / 0.35))
        soft_text(img, (540, 600), "CIRCUS NIGHT", F(SANS_B, int(104 * k)), 1.0, fill=GOLD, tracking=1)
        a2 = clamp((t - 0.25) / 0.2)
        soft_text(img, (540, 725), "오늘은 서커스 보는 날", F(SANS_B, 64), a2)
        soft_text(img, (540, 805), "2026. 12. 27", F(SANS_B, 34), a2 * 0.95, tracking=1)
        return
    for i in range(1, len(SEGS)):
        ko, en = SEGS[i][3], SEGS[i][4]
        t0 = starts[i] + 0.15
        t1 = starts[i] + SEGS[i][2] - 0.25 if i < len(SEGS) - 1 else total - 0.3
        if not (t0 <= t < t1):
            continue
        a = clamp((t - t0) / 0.12) * clamp((t1 - t) / 0.15)
        a2 = clamp((t - t0 - 0.12) / 0.12) * clamp((t1 - t) / 0.15)
        k = max(0.3, pop((t - t0) / 0.28))
        big = i == len(SEGS) - 1
        soft_text(img, (540, 610), ko, F(SANS_B, int((80 if big else 66) * k)), a, fill=GOLD if big else (255, 255, 255))
        soft_text(img, (540, 700 if not big else 715), en, F(SANS_B, 40), a2, fill=GOLD if not big else (255, 255, 255))


def render(srcs, out: Path):
    with tempfile.TemporaryDirectory() as td:
        b, total = base(srcs, td)
        starts, _ = timeline()
        vid, wav = Path(td) / "v.mp4", Path(td) / "a.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(b), "-vn",
                        "-af", "highpass=f=60,acompressor=threshold=-14dB:ratio=3:attack=10:release=200,"
                               f"afade=t=out:st={total - 0.8:.2f}:d=0.8", str(wav)], check=True)
        dec = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", str(b), "-f", "rawvideo", "-pix_fmt", "rgb24",
                                "-"], stdout=subprocess.PIPE)
        enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                                "-crf", "18", "-pix_fmt", "yuv420p", str(vid)], stdin=subprocess.PIPE)
        n = int(total * FPS)
        for f in range(n):
            raw = dec.stdout.read(W * H * 3)
            if len(raw) < W * H * 3:
                break
            t = f / FPS
            img = Image.frombuffer("RGB", (W, H), raw).convert("RGBA")
            z = 1 + 0.02 * t / total
            cw, chh = W / z, H / z
            img = img.resize((W, H), Image.BICUBIC, box=((W - cw) / 2, (H - chh) / 2, (W + cw) / 2, (H + chh) / 2))
            draw(img, t, starts, total)
            rgb = img.convert("RGB")
            fo = clamp((total - t) / 0.8)
            if fo < 1:
                rgb = Image.blend(Image.new("RGB", (W, H)), rgb, fo)
            enc.stdin.write(rgb.tobytes())
        enc.stdin.close()
        enc.wait()
        dec.stdout.close()
        dec.wait()
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(vid), "-i", str(wav),
                        "-af", _loudness_filter(wav, target=-14.0), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-shortest", "-movflags", "+faststart", str(out)], check=True)
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    out = Path("output/circus.mp4")
    if "-o" in args:
        i = args.index("-o")
        out = Path(args[i + 1])
        args = args[:i] + args[i + 2:]
    print(render([Path(a) for a in args], out))
