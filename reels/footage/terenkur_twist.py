"""
Terrenkur day → night twist short (Korean + English captions), built on a simple 3-part recipe:

1. First 3 s — curiosity gap: a plain grey snowy path + "알마티 사람들은 왜 굳이 이 길을 걸을까?"
2. Twist at the point where it all seems resolved: dusk tree & rink → "이게 전부인 줄 알았는데"
   → 0.4 s black + silence → the night lights hit on the beat drop
3. Mirroring ending: split screen, the same riverside trail by day (15:58) and by night (18:24),
   then it loops back to the opening shot

Hard cuts on a 120 BPM grid (1 bar = 2 s), every clip stabilised (vidstab), slow push-in only.
Captions sit in the Shorts safe zone (upper-middle), Korean bold + English below.

Usage:  python -m reels.footage.terenkur_twist <day clips 8> <night clips 7> [-o out.mp4]
        (any order — they are matched by file name time stamp)
"""

from __future__ import annotations

import math
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from ..common import _loudness_filter, _reverb
from .terenkur_night_upbeat import F, SANS_B, clamp, pop, smooth, soft_text

W, H, FPS, SR = 1080, 1920, 30, 44100
BEAT = 0.5
DROP = 12.0          # night starts here
DIP = (11.6, 12.0)   # black + silence right before the drop
TOTAL = 28.0

# (key = file time stamp, source start, length)
SEGS = [
    ("155756", 0.5, 4.0),   # 0-4   grey snowy path (hook)
    ("155822", 1.0, 2.0),   # 4-6   river ice
    ("155926", 2.0, 2.0),   # 6-8   people walking
    ("162240", 1.0, 2.0),   # 8-10  dusk: rink + tree
    ("163551", 1.0, 2.0),   # 10-12 the big tree ("that's it")
    ("181609", 0.5, 2.0),   # 12-14 DROP: Kok-Tobe tower lit
    ("181818", 0.0, 2.0),   # 14-16 colour trees
    ("182742", 0.0, 2.0),   # 16-18 purple alley
    ("182414", 0.0, 4.0),   # 18-22 rainbow river
]
SPLIT = (22.0, ("155822", 0.5), ("182414", 4.0), 6.0)   # start, day src, night src, length

# (start, end, Korean, English, style)
CAPTIONS = [
    (0.0, 3.9, "알마티 사람들은 왜\n굳이 이 길을 걸을까?", "Why do locals walk this path?", "hook"),
    (4.05, 5.9, "눈 덮인 강변 산책로", "A snowy riverside trail", "line"),
    (6.05, 7.9, "조용하고, 그냥… 예쁜 길?", "Quiet. Pretty. That's it?", "line"),
    (8.05, 9.9, "해 질 녘엔 트리와 스케이트장", "At dusk: a tree and an ice rink", "line"),
    (10.05, 11.6, "이게 전부인 줄 알았는데", "I thought that was it...", "line"),
    (12.0, 13.9, "해가 완전히 지면", "Then the sun goes down", "big"),
    (14.05, 15.9, "나무가 색을 바꾸고", "the trees change colour", "line"),
    (16.05, 17.9, "길 전체가 빛나고", "the whole path lights up", "line"),
    (18.05, 21.9, "낮에 본 그 강물까지", "even the river from before", "line"),
    (22.3, 27.8, "같은 강변길, 2시간 반 차이", "Same trail, 2.5 hours apart", "line"),
    (25.2, 27.8, "낮 vs 밤, 당신의 선택은?", "Day or night? Tell me below", "cta"),
]

GRADE = ("hqdn3d=2:2:4:4,eq=contrast=1.07:saturation=1.12:gamma=0.98,"
         "colorbalance=rs=0.02:bs=0.01:rm=0.03:bm=-0.01:rh=0.03,unsharp=5:5:0.15")


# ---------------------------------------------------------------- video
def cut(src, s0, dur, dst, td, tag):
    """Trim → 1080x1920 30fps graded → vidstab (two pass)."""
    raw, trf = Path(td) / f"{tag}_raw.mp4", Path(td) / f"{tag}.trf"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{s0}", "-t", f"{dur + 0.2}", "-i", str(src),
                    "-vf", f"fps={FPS},scale={W}:{H},{GRADE}", "-an", "-c:v", "libx264", "-crf", "12",
                    "-preset", "fast", str(raw)], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-vf",
                    f"vidstabdetect=shakiness=6:accuracy=12:result={trf}", "-f", "null", "-"], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-vf",
                    f"vidstabtransform=input={trf}:smoothing=20:zoom=4:interpol=bicubic",
                    "-an", "-c:v", "libx264", "-crf", "12", "-preset", "fast", str(dst)], check=True)
    return dst


class Reader:
    def __init__(self, path):
        self.p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", str(path), "-f", "rawvideo",
                                   "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        self.last = None

    def next(self):
        raw = self.p.stdout.read(W * H * 3)
        if len(raw) == W * H * 3:
            self.last = Image.frombuffer("RGB", (W, H), raw).convert("RGBA")
        return self.last

    def close(self):
        self.p.stdout.close()
        self.p.kill()


def push(img, k):
    z = 1.0 + 0.04 * k
    cw, ch = W / z, H / z
    return img.resize((W, H), Image.BICUBIC, box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))


def draw_captions(img, t):
    for t0, t1, ko, en, kind in CAPTIONS:
        if not (t0 <= t < t1):
            continue
        a = (1.0 if t0 == 0 else clamp((t - t0) / 0.1)) * clamp((t1 - t) / 0.15)
        a2 = (1.0 if t0 == 0 else clamp((t - t0 - 0.12) / 0.12)) * clamp((t1 - t) / 0.15)
        k = 1.0 if t0 == 0 else max(0.3, pop((t - t0) / 0.28))
        if kind == "hook":
            soft_text(img, (540, 600), ko, F(SANS_B, 78), a, spacing=1.3)
            soft_text(img, (540, 745), en, F(SANS_B, 38), a2, fill=(255, 236, 170))
        elif kind == "big":
            soft_text(img, (540, 600), ko, F(SANS_B, int(92 * k)), a)
            soft_text(img, (540, 700), en, F(SANS_B, 42), a2, fill=(255, 236, 170))
        elif kind == "cta":
            soft_text(img, (540, 1010), ko, F(SANS_B, int(58 * k)), a)
            soft_text(img, (540, 1085), en, F(SANS_B, 36), a2, fill=(255, 236, 170))
        else:
            y = 430 if t0 >= SPLIT[0] else 600
            soft_text(img, (540, y), ko, F(SANS_B, int(64 * k)), a)
            soft_text(img, (540, y + 85), en, F(SANS_B, 40), a2, fill=(255, 236, 170))


def split_frame(day, night, lt):
    """Night slides in from the right and stops at the middle; time stamps on each half."""
    p = smooth((lt - 0.1) / 0.9)
    edge = int(W - (W / 2) * p)                    # where the night half begins
    out = day.copy()
    if edge < W:
        nx0 = (W - (W - edge)) // 2                 # centre crop of the night frame
        out.paste(night.crop((nx0, 0, nx0 + (W - edge), H)), (edge, 0))
        ImageDraw.Draw(out).line((edge, 0, edge, H), fill=(255, 255, 255, 230), width=6)
    if lt > 1.0:
        a = clamp((lt - 1.0) / 0.3)
        soft_text(out, (270, 640), "15:58", F(SANS_B, 60), a)
        soft_text(out, (810, 640), "18:24", F(SANS_B, 60), a, fill=(255, 236, 170))
    return out


def video(srcs, td):
    by = {p.stem.rsplit("_", 1)[-1]: p for p in srcs}
    files = [cut(by[k], s0, d, Path(td) / f"seg{i}.mp4", td, f"s{i}") for i, (k, s0, d) in enumerate(SEGS)]
    t_split, (dk, ds), (nk, ns), dl = SPLIT
    day = cut(by[dk], ds, dl, Path(td) / "split_day.mp4", td, "sd")
    night = cut(by[nk], ns, dl, Path(td) / "split_night.mp4", td, "sn")

    vid = Path(td) / "v.mp4"
    enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                            "-crf", "18", "-pix_fmt", "yuv420p", str(vid)], stdin=subprocess.PIPE)
    starts = np.cumsum([0] + [d for _, _, d in SEGS])
    cur, rd, rd_d, rd_n = -1, None, None, None
    for f in range(int(TOTAL * FPS)):
        t = f / FPS
        if t < t_split:
            i = int(np.searchsorted(starts, t, side="right") - 1)
            if i != cur:
                if rd:
                    rd.close()
                rd, cur = Reader(files[i]), i
            lt = t - starts[i]
            img = push(rd.next(), lt / SEGS[i][2])
        else:
            if rd_d is None:
                if rd:
                    rd.close()
                rd_d, rd_n = Reader(day), Reader(night)
            lt = t - t_split
            img = split_frame(push(rd_d.next(), lt / dl), push(rd_n.next(), lt / dl), lt)
        draw_captions(img, t)
        rgb = img.convert("RGB")
        if DIP[0] <= t < DIP[1]:                    # the pause before the twist
            rgb = Image.blend(rgb, Image.new("RGB", (W, H)), smooth((t - DIP[0]) / 0.12))
        enc.stdin.write(rgb.tobytes())
    for r in (rd, rd_d, rd_n):
        if r:
            r.close()
    enc.stdin.close()
    enc.wait()
    return vid


# ---------------------------------------------------------------- music
def bgm(total):
    """120 BPM in D. Before the drop: soft off-beat piano + bass + shaker; riser; 0.4 s silence;
    after the drop: kick, claps, sleigh bells, bell melody. Last bar rings out."""
    n = int(total * SR)
    t = np.arange(n) / SR
    L = np.zeros(n, np.float32)
    R = np.zeros(n, np.float32)
    rng = np.random.default_rng(11)

    def hz(m):
        return 440 * 2 ** ((m - 69) / 12)

    def put(buf, t0, x, g=1.0):
        i = int(t0 * SR)
        j = min(n, i + len(x))
        if 0 <= i < n:
            buf[i:j] += x[: j - i] * g

    def tone(m, d, decs, amp):
        tt = np.arange(int(d * SR)) / SR
        x = np.zeros_like(tt)
        for k, (a, dec) in enumerate(decs, 1):
            x += a * np.sin(2 * np.pi * hz(m) * k * tt) * np.exp(-tt * dec)
        return (x * np.clip(tt / 0.003, 0, 1) * amp).astype(np.float32)

    def piano(m, d=0.8, v=1.0):
        return tone(m, d, ((1, 3), (0.5, 5), (0.25, 8), (0.1, 12)), 0.22 * v)

    def bell(m, d=1.2, v=1.0):
        tt = np.arange(int(d * SR)) / SR
        f = hz(m)
        x = (np.sin(2 * np.pi * f * tt) + 0.4 * np.sin(2 * np.pi * f * 2.76 * tt) * np.exp(-tt * 6)
             + 0.2 * np.sin(2 * np.pi * f * 5.4 * tt) * np.exp(-tt * 12)) * np.exp(-tt * 3)
        return (x * 0.18 * v).astype(np.float32)

    def kick(g=0.55):
        tt = np.arange(int(0.3 * SR)) / SR
        f = 50 + 90 * np.exp(-tt * 30)
        return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 12) * g).astype(np.float32)

    def noise(d, dec, g):
        x = np.diff(rng.normal(0, 1, int(d * SR)), prepend=0)
        return (x * np.exp(-np.arange(len(x)) / SR * dec) * g).astype(np.float32)

    def bass(m, d):
        tt = np.arange(int(d * SR)) / SR
        x = np.sin(2 * np.pi * hz(m) * tt) + 0.3 * np.sin(4 * np.pi * hz(m) * tt)
        return (x * np.exp(-tt * 5) * np.clip(tt / 0.005, 0, 1) * 0.32).astype(np.float32)

    b, bar = BEAT, 4 * BEAT
    prog = [(50, [62, 66, 69]), (45, [61, 64, 69]), (47, [62, 66, 71]), (43, [62, 67, 71])]
    mel = [78, 76, 74, 76, 78, 81, 78, 76, 74, 73, 71, 73, 74, 76, 74, None,
           78, 81, 83, 81, 78, 76, 74, 76, 74, 76, 78, 76, 74, 73, 74, None]
    for i in range(int(math.ceil(total / bar))):
        t0 = i * bar
        root, ch = prog[i % 4]
        night = t0 >= DROP
        for q in range(4):
            tq = t0 + q * b
            if DIP[0] - 0.01 <= tq < DIP[1]:
                continue
            for m in ch:
                put(L if m % 2 else R, tq + b / 2, piano(m + 12, 0.6, 0.9 if night else 0.7), 0.7)
            put(L, tq, bass(root - 12, b / 2), 0.9 if night else 0.6)
            put(R, tq, bass(root - 12, b / 2), 0.9 if night else 0.6)
            put(R, tq + b / 2, noise(0.06, 60, 0.08))
            if night:
                put(L, tq, kick()); put(R, tq, kick())
                if q % 2:
                    c = noise(0.18, 25, 0.35)
                    put(L, tq, c); put(R, tq + 0.004, c)
                for e in range(4):
                    put(L, tq + e * b / 4, noise(0.05, 80, 0.05 + 0.03 * (e % 2)))
            elif t0 >= 8.0 and q % 2 == 0:      # a soft heartbeat kick builds the dusk part
                put(L, tq, kick(0.3)); put(R, tq, kick(0.3))
        if night:
            for e in range(8):
                m = mel[(i * 8 + e) % len(mel)]
                if m is not None:
                    put(L, t0 + e * b / 2, bell(m), 0.8); put(R, t0 + e * b / 2 + 0.01, bell(m), 0.8)
    # riser into the dip, crash on the drop
    rd = DIP[0] - 1.6
    tt = np.arange(int(1.6 * SR)) / SR
    riser = np.convolve(rng.normal(0, 1, len(tt)), np.ones(8) / 8, "same") * (tt / 1.6) ** 2 * 0.25
    riser += np.sin(2 * np.pi * (200 * tt + 400 * tt ** 2)) * (tt / 1.6) ** 2 * 0.05
    put(L, rd, riser.astype(np.float32)); put(R, rd, riser.astype(np.float32))
    crash = noise(1.8, 2.5, 0.4)
    put(L, DROP, crash); put(R, DROP + 0.003, crash)
    put(L, DROP, kick(0.8)); put(R, DROP, kick(0.8))
    out = np.stack([L, R], 1)
    out = out * 0.85 + 0.25 * np.stack([_reverb(L, 3), _reverb(R, 4)], 1)
    i0, i1 = int(DIP[0] * SR), int(DIP[1] * SR)
    out[i0:i1] *= np.linspace(1, 0, i1 - i0)[:, None] ** 4      # near-silence before the drop
    out *= np.clip(t / 0.02, 0, 1)[:, None] * np.clip((total - t) / 0.8, 0, 1)[:, None]
    out = np.tanh(out * 1.2) * 0.85
    return (out * 32767).astype(np.int16)


# ---------------------------------------------------------------- render
def render(srcs, out: Path):
    with tempfile.TemporaryDirectory() as td:
        vid = video(srcs, td)
        wav = Path(td) / "a.wav"
        with wave.open(str(wav), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(bgm(TOTAL).tobytes())
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(vid), "-i", str(wav),
                        "-af", _loudness_filter(wav, target=-14.0), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-shortest", "-movflags", "+faststart", str(out)], check=True)
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    out = Path("output/terenkur_twist.mp4")
    if "-o" in args:
        i = args.index("-o")
        out = Path(args[i + 1])
        args = args[:i] + args[i + 2:]
    print(render([Path(a) for a in args], out))
