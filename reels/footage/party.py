"""
Year-end party short from 8 phone clips, keeping each clip's own live sound (no added music).

- Opens on the fire "2027" stage screen, then roughly in order of the night:
  ballroom dance → food → hall comes alive → dance show → circle dance → stage → 2027 dance floor
- Each shot keeps its original audio; shots meet with 0.25 s video + audio crossfades
- Clips are stabilised (vidstab); the loud phone audio is gently compressed and set to -14 LUFS
- Captions (Korean bold + English) only in the Shorts safe zone

Usage:  python -m reels.footage.party <8 clips> [-o out.mp4]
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
SEGS = [
    ("201431", 0.0, 3.6, None, None),                                   # title over the fire "2027" screen
    ("181322", 3.0, 5.0, "우아하게 시작해서", "It started elegantly..."),
    ("184220", 0.0, 3.6, "맛있게 먹고", "we ate well"),
    ("184152", 3.0, 4.6, "분위기가 달아오르고", "the room warmed up"),
    ("193518", 1.0, 5.0, "공연에 환호하고", "cheered for the show"),
    ("190845", 0.0, 5.0, "다 같이 손잡고 빙글빙글", "danced hand in hand"),
    ("193809", 1.0, 5.0, "무대까지 접수!", "took over the stage!"),
    ("203119", 0.0, 6.0, "2027년에도 함께 달려요!", "Here's to 2027!"),
]


def timeline():
    starts, t = [], 0.0
    for i, s in enumerate(SEGS):
        starts.append(t)
        t += s[2] - (XF if i < len(SEGS) - 1 else 0)
    return starts, t


def cut(src, s0, dur, td, i):
    """Trim with audio → 1080x1920 → vidstab (video); audio copied through as PCM."""
    raw, trf, out = Path(td) / f"r{i}.mkv", Path(td) / f"s{i}.trf", Path(td) / f"s{i}.mkv"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{s0}", "-t", f"{dur}", "-i", str(src),
                    "-vf", f"fps={FPS},scale={W}:{H},eq=contrast=1.05:saturation=1.08,unsharp=5:5:0.2",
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
    files = [cut(by[k], s0, d, td, i) for i, (k, s0, d, _, _) in enumerate(SEGS)]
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
    # small fixed header after the title card
    if t > SEGS[0][2]:
        a = clamp((t - SEGS[0][2]) / 0.3)
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((330, 150, 750, 210), 30, fill=(0, 0, 0, int(120 * a)))
        d.text((540, 180), "RAKHAT · 2026 송년파티", font=F(SANS_B, 30), fill=GOLD + (int(255 * a),), anchor="mm")
    # title card
    if t < SEGS[0][2]:
        k = 1.0 if t < 0.05 else max(0.6, pop(t / 0.35))
        soft_text(img, (540, 600), "RAKHAT", F(SANS_B, int(128 * k)), 1.0, fill=GOLD, tracking=1)
        a2 = clamp((t - 0.25) / 0.2)
        soft_text(img, (540, 730), "2026 송년파티", F(SANS_B, 72), a2)
        soft_text(img, (540, 815), "YEAR-END PARTY", F(SANS_B, 34), a2 * 0.95, tracking=1)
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
    out = Path("output/party.mp4")
    if "-o" in args:
        i = args.index("-o")
        out = Path(args[i + 1])
        args = args[:i] + args[i + 2:]
    print(render([Path(a) for a in args], out))
