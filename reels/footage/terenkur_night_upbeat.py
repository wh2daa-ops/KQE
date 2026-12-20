"""
Terrenkur night walk, English, upbeat cut: same 7 clips as terenkur_night, re-edited to a 120 BPM track (same ~48 s length as the calm version).

- Every cut lands on a bar line (1 bar = 2 s): 0.4 s dissolves, 9 shots in 48 s
- Handheld clips stabilised (vidstab), steady slow push-in (no beat shake); captions pop in (bold sans, English + Korean) inside the Shorts safe zone
- Music: bright 120 BPM pop in D — soft four-on-the-floor kick, claps, shaker, sleigh bells,
  plucked bass, off-beat piano chords and a bell melody

Usage:  python -m reels.footage.terenkur_night_upbeat <7 clips> [-o out.mp4]
"""

from __future__ import annotations

import math
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from ..common import _loudness_filter, _reverb

W, H, FPS, SR = 1080, 1920, 30, 44100
SERIF_B = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
SERIF_R = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc"
SANS_R = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
_fc: dict = {}

# (영상 번호, 원본 시작, 원본 길이, 속도)
CLIPS = [(0, 0.5, 6.40, 1.0), (1, 1.0, 4.40, 1.0), (1, 6.0, 4.40, 1.0), (2, 0.0, 6.40, 1.0), (2, 7.0, 4.40, 1.0), (3, 0.0, 8.40, 1.0), (4, 0.5, 4.40, 1.0), (5, 0.0, 8.40, 1.0), (6, 0.0, 4.00, 1.0)]
XF = 0.4
BPM = 120
BEAT = 60 / BPM

# (시작, 끝, 글, 종류)
CAPTIONS = [  # (start, end, English, Korean, kind)
    (0.15, 5.6, "Terrenkur", "떼렌꾸르", "title"),
    (6.05, 9.8, "Winter night walk", "겨울밤 산책", "line"),
    (14.05, 19.6, "Kok-Tobe tower says hi", "콕토베 타워가 반겨주고", "line"),
    (24.05, 29.6, "Trees in every colour", "알록달록 물든 나무들", "line"),
    (32.05, 35.8, "Lights, lights, lights", "어딜 봐도 반짝반짝", "line"),
    (36.05, 43.6, "Even the river glows", "강물까지 빛나는 밤", "line"),
    (44.05, 47.6, "See you in Almaty!", "알마티에서 만나요!", "line"),
]
SANS_B = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"


def pop(k):
    """0→1 with a small overshoot."""
    k = clamp(k)
    c = 2.2
    return 1 + (c + 1) * (k - 1) ** 3 + c * (k - 1) ** 2


def F(path, size):
    k = (path, int(size))
    if k not in _fc:
        _fc[k] = ImageFont.truetype(path, int(size), index=1 if path.endswith(".ttc") else 0)
    return _fc[k]


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smooth(k):
    k = clamp(k)
    return k * k * (3 - 2 * k)


def timeline():
    starts, t = [], 0.0
    for i, (_, _, dur, sp) in enumerate(CLIPS):
        starts.append(t)
        t += dur / sp - (XF if i < len(CLIPS) - 1 else 0)
    return starts, t


def soft_text(img, xy, s, font, alpha, spacing=1.45, fill=(255, 255, 255), tracking=0):
    """그림자를 부드럽게 깐 흰 글자 (굵은 테두리 대신)."""
    if alpha <= 0.01:
        return
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d, ds = ImageDraw.Draw(layer), ImageDraw.Draw(sh)
    lines = s.split("\n")
    gap = font.size * spacing
    x, y = xy
    y0 = y - gap * (len(lines) - 1) / 2
    for i, ln in enumerate(lines):
        if tracking:
            ln = (" " * tracking).join(ln)
        d.text((x, y0 + i * gap), ln, font=font, fill=fill + (int(255 * alpha),), anchor="mm")
        ds.text((x, y0 + i * gap + 3), ln, font=font, fill=(0, 0, 0, int(200 * alpha)), anchor="mm")
    # 눈 위에서도 읽히게: 글자 뒤로 아주 옅은 어두운 띠 + 진한 그림자
    band = Image.new("RGBA", img.size, (0, 0, 0, 0))
    hb = gap * len(lines) / 2 + 60
    ImageDraw.Draw(band).rounded_rectangle((90, y - hb, W - 90, y + hb), 80, fill=(0, 0, 0, int(110 * alpha)))
    img.alpha_composite(band.filter(ImageFilter.GaussianBlur(45)))
    sh = sh.filter(ImageFilter.GaussianBlur(8))
    img.alpha_composite(sh)
    img.alpha_composite(sh)
    img.alpha_composite(layer)


def bottom_shade():
    y = np.arange(H, dtype=np.float32)[:, None] / H
    a = np.clip((y - 0.55) / 0.45, 0, 1) ** 1.8 * 0.45 + np.clip((0.12 - y) / 0.12, 0, 1) * 0.15
    a = np.repeat(a, W, 1)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    im.putalpha(Image.fromarray((a * 255).astype(np.uint8), "L"))
    return im


def draw_captions(img, t):
    for t0, t1, en, ko, kind in CAPTIONS:
        if not (t0 <= t < t1):
            continue
        a = clamp((t - t0) / 0.12) * clamp((t1 - t) / 0.2)
        a2 = clamp((t - t0 - 0.15) / 0.15) * clamp((t1 - t) / 0.2)     # Korean line follows a beat later
        k = max(0.3, pop((t - t0) / 0.3))
        if kind == "title":
            soft_text(img, (540, 830), en, F(SANS_B, int(120 * k)), a)
            soft_text(img, (540, 950), ko, F(SANS_B, 56), a2)
            soft_text(img, (540, 1030), "ALMATY · KAZAKHSTAN", F(SANS_B, 30), a2 * 0.9, tracking=1)
        else:
            soft_text(img, (540, 590), en, F(SANS_B, int(66 * k)), a)
            soft_text(img, (540, 680), ko, F(SANS_B, 46), a2, fill=(255, 236, 170))


# ---------------------------------------------------------------- music
def bgm(total):
    """Bright 120 BPM pop in D: kick, clap, shaker, sleigh bells, plucked bass, off-beat piano, bell melody."""
    n = int(total * SR)
    t = np.arange(n) / SR
    L = np.zeros(n, np.float32)
    R = np.zeros(n, np.float32)
    rng = np.random.default_rng(7)

    def hz(m):
        return 440 * 2 ** ((m - 69) / 12)

    def put(buf, t0, x, g=1.0):
        i = int(t0 * SR)
        j = min(n, i + len(x))
        if 0 <= i < n:
            buf[i:j] += x[: j - i] * g

    def tone(m, d, decs, amp=0.25):
        tt = np.arange(int(d * SR)) / SR
        x = np.zeros_like(tt)
        for k, (a, dec) in enumerate(decs, 1):
            x += a * np.sin(2 * np.pi * hz(m) * k * tt) * np.exp(-tt * dec)
        return (x * np.clip(tt / 0.003, 0, 1) * amp).astype(np.float32)

    def piano(m, d=1.2, v=1.0):
        return tone(m, d, ((1, 3), (0.5, 5), (0.25, 8), (0.1, 12)), 0.22 * v)

    def bell(m, d=1.5, v=1.0):
        tt = np.arange(int(d * SR)) / SR
        f = hz(m)
        x = (np.sin(2 * np.pi * f * tt) + 0.4 * np.sin(2 * np.pi * f * 2.76 * tt) * np.exp(-tt * 6)
             + 0.2 * np.sin(2 * np.pi * f * 5.4 * tt) * np.exp(-tt * 12)) * np.exp(-tt * 3)
        return (x * 0.18 * v).astype(np.float32)

    def kick():
        tt = np.arange(int(0.3 * SR)) / SR
        f = 50 + 90 * np.exp(-tt * 30)
        return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 12) * 0.55).astype(np.float32)

    def noise(d, dec, hp=True, g=0.2):
        x = rng.normal(0, 1, int(d * SR))
        if hp:
            x = np.diff(x, prepend=0)
        tt = np.arange(len(x)) / SR
        return (x * np.exp(-tt * dec) * g).astype(np.float32)

    def bass(m, d):
        tt = np.arange(int(d * SR)) / SR
        f = hz(m)
        x = np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt)
        return (x * np.exp(-tt * 5) * np.clip(tt / 0.005, 0, 1) * 0.32).astype(np.float32)

    b = BEAT
    bar = 4 * b
    # D  A  Bm  G
    prog = [(50, [62, 66, 69]), (45, [61, 64, 69]), (47, [62, 66, 71]), (43, [62, 67, 71])]
    mel = [78, 76, 74, 76, 78, 81, 78, 76, 74, 73, 71, 73, 74, 76, 74, None,
           78, 81, 83, 81, 78, 76, 74, 76, 74, 76, 78, 76, 74, 73, 74, None]
    nb = int(math.ceil(total / bar))
    for i in range(nb):
        t0 = i * bar
        root, ch = prog[i % 4]
        intro = i < 2                      # first two bars lighter
        for q in range(4):
            tq = t0 + q * b
            if not intro or q % 2 == 0:
                put(L, tq, kick()); put(R, tq, kick())
            if q % 2 == 1 and not intro:
                c = noise(0.18, 25, g=0.35)
                put(L, tq, c); put(R, tq + 0.004, c)
            # off-beat piano stabs
            for m in ch:
                put(L if m % 2 else R, tq + b / 2, piano(m + 12, 0.6, 0.8), 0.7)
            # bass on 8ths
            put(L, tq, bass(root - 12, b / 2), 0.9); put(R, tq, bass(root - 12, b / 2), 0.9)
            put(L, tq + b / 2, bass(root, b / 2), 0.6); put(R, tq + b / 2, bass(root, b / 2), 0.6)
            # shaker 8ths, sleigh bells 16ths (quiet)
            for e in range(2):
                put(R, tq + e * b / 2, noise(0.06, 60, g=0.10 if e else 0.06))
            if not intro:
                for e in range(4):
                    put(L, tq + e * b / 4, noise(0.05, 80, g=0.05 + 0.03 * (e % 2)))
        # bell melody: 2 notes per beat-pair -> 8 per bar
        if not intro:
            for e in range(8):
                m = mel[(i * 8 + e) % len(mel)]
                if m is not None and (e % 2 == 0 or i % 2):
                    tm = t0 + e * b / 2
                    put(L, tm, bell(m, 1.2), 0.8); put(R, tm + 0.01, bell(m, 1.2), 0.8)
    out = np.stack([L, R], 1)
    out = out * 0.85 + 0.25 * np.stack([_reverb(L, 3), _reverb(R, 4)], 1)
    env = np.clip(t / 0.05, 0, 1) * np.clip((total - t) / 1.0, 0, 1)
    out *= env[:, None]
    out = np.tanh(out * 1.2) * 0.85
    return (out * 32767).astype(np.int16)


# ---------------------------------------------------------------- render
GRADE = ("hqdn3d=2:2:4:4,eq=contrast=1.07:saturation=1.12:gamma=0.98,"
         "colorbalance=rs=0.02:bs=0.01:rm=0.03:bm=-0.01:rh=0.03,unsharp=5:5:0.15")


def base_video(srcs, out):
    """ffmpeg 한 번으로: 자르기 · 속도 · 색 보정 · 장면 겹침(xfade)."""
    inputs, chains = [], []
    for i, (ci, s0, dur, sp) in enumerate(CLIPS):
        inputs += ["-ss", f"{s0}", "-t", f"{dur}", "-i", str(srcs[ci])]
        chains.append(f"[{i}:v]setpts=(PTS-STARTPTS)/{sp},fps={FPS},scale={W}:{H},{GRADE},format=yuv420p[v{i}]")
    starts, total = timeline()
    prev = "v0"
    for i in range(1, len(CLIPS)):
        off = starts[i]
        chains.append(f"[{prev}][v{i}]xfade=transition=fade:duration={XF}:offset={off:.3f}[x{i}]")
        prev = f"x{i}"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(chains), "-map", f"[{prev}]",
           "-an", "-c:v", "libx264", "-crf", "14", "-preset", "fast", str(out)]
    subprocess.run(cmd, check=True)
    return total


def stabilize(src, td, i):
    """Two-pass vidstab on the whole clip (handheld walking footage), slight zoom hides the edges."""
    trf, dst = Path(td) / f"s{i}.trf", Path(td) / f"s{i}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf",
                    f"vidstabdetect=shakiness=6:accuracy=12:result={trf}", "-f", "null", "-"], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf",
                    f"vidstabtransform=input={trf}:smoothing=25:zoom=4:interpol=bicubic",
                    "-an", "-c:v", "libx264", "-crf", "12", "-preset", "fast", str(dst)], check=True)
    return dst


def render(srcs, out: Path):
    with tempfile.TemporaryDirectory() as td:
        srcs = [stabilize(p, td, i) for i, p in enumerate(srcs)]
        base = Path(td) / "base.mp4"
        vid, wav = Path(td) / "v.mp4", Path(td) / "a.wav"
        total = base_video(srcs, base)
        n_frames = int(total * FPS)
        dec = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", str(base), "-f", "rawvideo", "-pix_fmt", "rgb24",
                                "-"], stdout=subprocess.PIPE)
        enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                                "-crf", "18", "-pix_fmt", "yuv420p", str(vid)], stdin=subprocess.PIPE)
        shade = bottom_shade()
        for f in range(n_frames):
            raw = dec.stdout.read(W * H * 3)
            if len(raw) < W * H * 3:
                break
            t = f / FPS
            img = Image.frombuffer("RGB", (W, H), raw).convert("RGBA")
            # 아주 느린 카메라 당김 (1.00 → 1.04)
            z = 1.0 + 0.03 * t / total          # slow, steady push-in only
            cw, ch = W / z, H / z
            img = img.resize((W, H), Image.BICUBIC, box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))
            img.alpha_composite(shade)
            draw_captions(img, t)
            # 처음 0.8초 · 마지막 1.5초는 검은 화면에서 / 으로 천천히
            fade = smooth((total - t) / 0.8)
            rgb = img.convert("RGB")
            if fade < 0.999:
                rgb = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), rgb, fade)
            enc.stdin.write(rgb.tobytes())
        enc.stdin.close()
        enc.wait()
        dec.stdout.close()
        dec.wait()
        audio = bgm(n_frames / FPS)
        with wave.open(str(wav), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(audio.tobytes())
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(vid), "-i", str(wav),
                        "-af", _loudness_filter(wav, target=-14.0), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-shortest", "-movflags", "+faststart", str(out)], check=True)
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    out = Path("output/terenkur_night_upbeat.mp4")
    if "-o" in args:
        i = args.index("-o")
        out = Path(args[i + 1])
        args = args[:i] + args[i + 2:]
    srcs = sorted((Path(a) for a in args), key=lambda p: p.stem.rsplit("_", 1)[-1])
    assert len(srcs) == 7, f"영상 7개가 필요합니다 ({len(srcs)}개)"
    print(render(srcs, out))
