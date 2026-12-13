"""
직접 찍은 영상 6개 → 퀴즈형 쇼츠: "이 겨울왕국, 어느 나라일까요?"

장면마다 힌트가 하나씩 나오고(끝까지 보게 하는 장치), 마지막에 정답 공개 → 첫 화면으로 이어지는 반복 구조.
120BPM 박자에 컷을 맞추고, 3-2-1 카운트다운 뒤 정답에서 음악이 터짐.

 0.0  훅: 얼음 나뭇가지 (슬로) + "이 겨울왕국, 어느 나라?" + 보기 ① 스위스 ② 캐나다 ③ 카자흐스탄
 2.5  아이가 눈길을 걷는 뒷모습      힌트 1  도심에서 겨우 16km
 5.0  눈 덮인 협곡                   힌트 2  해발 약 1,800m
 7.5  눈 바위 사이로 흐르는 계곡물   힌트 3  12월에도 계곡물은 흐른다
10.0  절벽과 계곡                    힌트 4  옛 소련 국가
12.5  얼음 나뭇가지 터널             (감탄 구간)
15.0  계곡물에 손 넣는 아이          정답 카운트다운 3 · 2 · 1
18.0  눈 덮인 계단                   정답 ③ 카자흐스탄 · 알마티 알마아라산 협곡  ← 드롭
19.6  댓글 유도 → 마지막 0.35초 첫 화면으로

사실: 알마아라산(Alma-Arasan) 협곡은 알마티 도심에서 약 16km, 해발 약 1,780~1,870m (자료마다 다름).

사용:  python -m reels.footage.almarasan <영상 폴더 또는 파일들...> [-o 출력.mp4]
영상은 파일 이름의 촬영 시각(…_101931 등) 순서로 정렬해서 1~6번으로 씀.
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
from .butakovka import F, clamp, ease_back, ease_out, shade, text

W, H, FPS, SR = 1080, 1920, 30, 44100
BEAT = 0.5
YELLOW = (255, 214, 0)
GREEN = (60, 200, 110)
ICE = (150, 225, 255)

# (영상 번호 0~5, 원본 시작초, 화면 길이, 재생 속도)
CUTS = [
    (4, 0.5, 2.5, 0.8),
    (0, 0.0, 2.5, 1.3),
    (1, 0.5, 2.5, 1.3),
    (2, 6.0, 2.5, 1.0),
    (3, 0.0, 2.5, 1.0),
    (4, 5.0, 2.5, 1.0),
    (5, 1.0, 3.0, 1.0),
    (0, 9.5, 3.0, 1.0),
]
HINTS = [  # (시작, 번호, 글)
    (2.5, 1, "도심에서 겨우 16km"),
    (5.0, 2, "해발 약 1,800m"),
    (7.5, 3, "12월에도 계곡물은 흐른다"),
    (10.0, 4, "옛 소련 국가"),
]
WOW = 12.5
COUNT = 15.0
REVEAL = 18.0
CTA = 19.6
LOOP = 0.35
OPTIONS = ["스위스", "캐나다", "카자흐스탄"]


def cut_starts():
    t, out = 0.0, []
    for c in CUTS:
        out.append(t)
        t += c[2]
    return out, t


def snow(d, t, n=70, seed=7):
    """화면 위로 천천히 내리는 눈."""
    rng = np.random.default_rng(seed)
    xs, ys = rng.uniform(0, W, n), rng.uniform(0, H, n)
    vs, rs, ph = rng.uniform(60, 160, n), rng.uniform(2.5, 7, n), rng.uniform(0, 6.3, n)
    for x, y, v, r, p in zip(xs, ys, vs, rs, ph):
        yy = (y + v * t) % H
        xx = x + 25 * math.sin(t * 1.3 + p)
        a = int(140 + 90 * math.sin(t * 2 + p) ** 2)
        d.ellipse((xx - r, yy - r, xx + r, yy + r), fill=(255, 255, 255, a))


def overlay(t, total):
    o = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(o)
    snow(d, t)

    # ---- 고정 머리말 + 보기 3개 (계속 맞혀 보게)
    d.rounded_rectangle((440, 150, 640, 212), 31, fill=YELLOW)
    d.text((540, 181), "QUIZ", font=F(36), fill=(20, 20, 24), anchor="mm")
    text(d, (540, 285), "이 겨울왕국, 어느 나라?", 70, stroke=8)
    revealed = t >= REVEAL
    for i, opt in enumerate(OPTIONS):
        x = 540 + (i - 1) * 300
        k = ease_back((t - 0.35 - 0.12 * i) / 0.3) if t < 1.2 else 1.0
        if k <= 0.05:
            continue
        w = 135 * k
        right = i == 2
        if revealed and right:
            pop = 1 + 0.15 * math.exp(-(t - REVEAL) * 6)
            w *= pop
            fill, ink = GREEN + (255,), (255, 255, 255)
        elif revealed:
            fill, ink = (0, 0, 0, 90), (170, 170, 175)
        else:
            fill, ink = (255, 255, 255, 235), (20, 20, 24)
        d.rounded_rectangle((x - w, 365, x + w, 445), 40, fill=fill)
        if k > 0.6:
            d.text((x, 405), f"{'①②③'[i]} {opt}", font=F(40), fill=ink, anchor="mm")
        if revealed and not right:                         # 오답에 줄 긋기
            d.line((x - 110, 405, x + 110, 405), fill=(230, 60, 60, 220), width=6)

    # ---- 훅
    if t < 2.5:
        text(d, (540, 1250), "정답은 마지막에", 64, fill=YELLOW, stroke=8)
        text(d, (540, 1350), "힌트 보면서 맞혀 보세요", 46, stroke=6)
        return o

    # ---- 힌트 카드
    cur = None
    for h in HINTS:
        if t >= h[0]:
            cur = h
    if cur and t < WOW:
        t0, n, msg = cur
        lt = t - t0
        k = ease_back(lt / 0.28)
        y = 1300 + 50 * (1 - ease_out(lt / 0.25))
        if k > 0.05:
            w = 115 * k
            d.rounded_rectangle((540 - w, y - 150, 540 + w, y - 80), 35, fill=YELLOW)
            d.text((540, y - 114), f"힌트 {n}", font=F(max(8, int(40 * k))), fill=(20, 20, 24), anchor="mm")
        text(d, (540, y), msg, 86 if len(msg) <= 10 else 74, stroke=9)
        # 지금까지 나온 힌트 (작게 누적)
        for j, (_, nn, mm) in enumerate(h for h in HINTS if h[1] < n):
            text(d, (540, 1450 + j * 52), f"힌트 {nn} · {mm}", 34, fill=(225, 225, 230), stroke=5)

    if WOW <= t < COUNT:
        lt = t - WOW
        text(d, (540, 1250), "얼음 나뭇가지 터널", 88, fill=ICE, stroke=9)
        if lt > 0.6:
            text(d, (540, 1360), "실제로 보면 숨 멎어요", 48, stroke=6)

    if COUNT <= t < REVEAL:
        lt = t - COUNT
        n = 3 - int(lt)
        f = lt % 1
        s = 1.35 - 0.35 * ease_out(f / 0.25)
        a = int(255 * (1 - clamp((f - 0.7) / 0.3)))
        text(d, (540, 1000), "정답은?", 72, stroke=8)
        d.text((540, 1210), str(n), font=F(int(260 * s)), fill=(255, 255, 255, a), anchor="mm",
               stroke_width=14, stroke_fill=(0, 0, 0, a))

    if t >= REVEAL:
        lt = t - REVEAL
        k = ease_back(lt / 0.3)
        text(d, (540, 960), "정답", 64, fill=GREEN, stroke=8)
        text(d, (540, 1110), "③ 카자흐스탄", int(120 * (0.6 + 0.4 * k)), fill=(255, 255, 255), stroke=12)
        if lt > 0.35:
            text(d, (540, 1260), "알마티 · 알마아라산 협곡", 56, fill=YELLOW, stroke=7)
            text(d, (540, 1335), "도심에서 겨우 16km", 44, stroke=6)
        if t >= CTA:
            kk = ease_back((t - CTA) / 0.3)
            w = max(46, 360 * kk)
            d.rounded_rectangle((540 - w, 1450, 540 + w, 1540), 45, fill=(255, 255, 255, 240))
            if kk > 0.6:
                d.text((540, 1495), "맞혔으면 댓글에 ③!", font=F(44), fill=(20, 20, 24), anchor="mm")
    return o


# ---------------------------------------------------------------- music
def bgm(total, ambience):
    """120BPM 겨울 팝: 종소리 아르페지오 + 썰매방울 + 패드, 3-2-1 동안 상승, 정답에 드롭."""
    n = int(total * SR)
    t = np.arange(n) / SR
    L = np.zeros(n, np.float32)
    R = np.zeros(n, np.float32)
    rng = np.random.default_rng(4)

    def put(buf, t0, s, g=1.0):
        i = int(t0 * SR)
        j = min(n, i + len(s))
        if 0 <= i < n:
            buf[i:j] += s[: j - i] * g

    def both(t0, s, g=1.0, pan=0.0):
        put(L, t0, s, g * (1 - max(0, pan)))
        put(R, t0, s, g * (1 + min(0, pan)))

    def hz(m):
        return 440 * 2 ** ((m - 69) / 12)

    def kick():
        tt = np.arange(int(0.35 * SR)) / SR
        return (np.sin(2 * np.pi * (45 + 120 * np.exp(-tt * 28)) * tt) * np.exp(-tt * 7)).astype(np.float32)

    def clap():
        tt = np.arange(int(0.25 * SR)) / SR
        env = np.exp(-tt * 22) + 0.6 * np.exp(-np.abs(tt - 0.012) * 300)
        return (rng.normal(0, 1, len(tt)) * env * 0.5).astype(np.float32)

    def jingle():
        """썰매방울: 높은 금속성 짤랑."""
        tt = np.arange(int(0.12 * SR)) / SR
        s = sum(np.sin(2 * np.pi * f * tt + rng.uniform(0, 6)) for f in (5200, 6900, 8300, 9700))
        nz = rng.normal(0, 1, len(tt))
        return ((s * 0.15 + nz * 0.25) * np.exp(-tt * 45) * 0.3).astype(np.float32)

    def bell(m, d=0.9):
        tt = np.arange(int(d * SR)) / SR
        f = hz(m)
        s = (np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(2 * np.pi * f * 2.76 * tt) * np.exp(-tt * 6)
             + 0.25 * np.sin(2 * np.pi * f * 5.4 * tt) * np.exp(-tt * 12))
        return (s * np.exp(-tt * 4) * 0.35).astype(np.float32)

    def pad(notes, d):
        tt = np.arange(int(d * SR)) / SR
        s = 0
        for m in notes:
            for det in (-0.005, 0.005):
                s = s + np.sin(2 * np.pi * hz(m) * (1 + det) * tt + 0.3 * np.sin(2 * np.pi * 5 * tt))
        env = np.clip(tt / 0.3, 0, 1) * np.clip((d - tt) / 0.2, 0, 1)
        return (s * env / len(notes) * 0.5).astype(np.float32)

    def sub(m, d):
        tt = np.arange(int(d * SR)) / SR
        return (np.sin(2 * np.pi * hz(m) * tt) * np.clip(tt / 0.01, 0, 1) * np.clip((d - tt) / 0.05, 0, 1)).astype(np.float32)

    # D장조: D – A – Bm – G
    prog = [(50, [62, 66, 69, 74]), (45, [61, 64, 69, 73]), (47, [62, 66, 71, 74]), (43, [62, 67, 71, 74])]
    bar = BEAT * 4
    kicks = []
    for b in range(int(math.ceil(total / bar)) + 1):
        t0 = b * bar
        root, ch = prog[b % 4]
        drop = t0 >= REVEAL - 0.01
        count = COUNT - 0.01 <= t0 < REVEAL
        intro = t0 < 2.5
        put(L, t0, pad(ch, bar + 0.2), 0.16 if drop else 0.12)
        put(R, t0, pad(ch, bar + 0.2), 0.16 if drop else 0.12)
        for s in range(8):
            m = ch[[0, 1, 2, 3, 2, 1, 3, 2][s]] + 12
            both(t0 + s * BEAT / 2, bell(m), 0.13 if not drop else 0.17, pan=0.4 if s % 2 else -0.4)
        for q in range(4):
            tq = t0 + q * BEAT
            if not intro and not count:
                both(tq, kick(), 0.8)
                kicks.append(tq)
                if q in (1, 3):
                    both(tq, clap(), 0.3)
            if count:                                   # 카운트다운: 1초마다 쿵 (3, 2, 1)
                if abs((tq - COUNT) % 1.0) < 1e-6:
                    both(tq, kick(), 1.0)
            for e in range(4 if (drop or not intro) else 2):
                both(tq + e * BEAT / (4 if (drop or not intro) else 2), jingle(), 0.5 if e % 2 == 0 else 0.3)
            if not intro:
                put(L, tq + BEAT / 2, sub(root - 12, BEAT / 2), 0.26)
                put(R, tq + BEAT / 2, sub(root - 12, BEAT / 2), 0.26)

    # 카운트다운 동안 상승음, 정답에 크래시 + 큰 종
    i0, i1 = int(COUNT * SR), int(REVEAL * SR)
    tt = np.arange(i1 - i0) / SR
    rise = np.convolve(rng.normal(0, 1, len(tt)), np.ones(6) / 6, "same") * (tt / tt[-1]) ** 2 * 0.3
    rise += np.sin(2 * np.pi * (200 + 600 * (tt / tt[-1]) ** 2) * tt) * (tt / tt[-1]) * 0.05
    L[i0:i1] += rise.astype(np.float32)
    R[i0:i1] += rise.astype(np.float32)
    tc = np.arange(int(1.8 * SR)) / SR
    both(REVEAL, (rng.normal(0, 1, len(tc)) * np.exp(-tc * 2.2) * 0.3).astype(np.float32))
    both(REVEAL, kick(), 1.0)
    for m in (74, 78, 81, 86):
        both(REVEAL, bell(m, 2.0), 0.25)

    # 컷마다 휙
    starts, _ = cut_starts()
    for c in starts[1:]:
        m = int(0.3 * SR)
        tw = np.arange(m) / SR
        w = np.convolve(rng.normal(0, 1, m), np.ones(30) / 30, "same") * np.sin(np.pi * tw / 0.3) ** 2
        both(c - 0.2, w.astype(np.float32), 0.4)

    duck = np.ones(n, np.float32)
    for kt in kicks:
        i = int(kt * SR)
        m = min(n - i, int(0.25 * SR))
        if m > 0:
            duck[i:i + m] = np.minimum(duck[i:i + m], 0.55 + 0.45 * np.arange(m) / m)
    L *= duck
    R *= duck
    mus = np.stack([L, R], 1)
    mus = mus + 0.2 * np.stack([_reverb(L, 1), _reverb(R, 2)], 1)
    amb = np.resize(ambience, (n, 2)) if len(ambience) else np.zeros((n, 2), np.float32)
    amb = amb / (np.sqrt((amb ** 2).mean()) + 1e-9) * 0.04
    out = mus * 0.9 + amb
    out *= np.clip((total - t) / 0.35, 0, 1)[:, None]
    out = np.tanh(out * 1.3) * 0.85
    return (out * 32767).astype(np.int16)


# ---------------------------------------------------------------- render
GRADE = ("scale=1080:1920,eq=contrast=1.1:saturation=1.18:gamma=0.97:brightness=0.02,"
         "colorbalance=bs=0.07:bm=0.04:bh=0.03,unsharp=5:5:0.5")


def clip_frames(src, start, out_dur, speed):
    n = int(round(out_dur * FPS))
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-ss", f"{start}", "-t", f"{out_dur * speed + 0.2}",
                          "-i", str(src), "-vf", f"setpts=PTS/{speed},fps={FPS},{GRADE}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    last = None
    for _ in range(n):
        raw = p.stdout.read(W * H * 3)
        if len(raw) == W * H * 3:
            last = raw
        yield last
    p.stdout.close()
    p.wait()


def render(srcs: list[Path], out: Path):
    starts, total = cut_starts()
    amb_raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(srcs[2]), "-ac", "2", "-ar", str(SR),
                              "-af", "highpass=f=120", "-f", "f32le", "-"], capture_output=True).stdout
    amb = np.frombuffer(amb_raw, np.float32).reshape(-1, 2)
    sh = shade()
    with tempfile.TemporaryDirectory() as td:
        vid, wav = Path(td) / "v.mp4", Path(td) / "a.wav"
        enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                                "-crf", "19", "-pix_fmt", "yuv420p", str(vid)], stdin=subprocess.PIPE)
        first = None
        f = 0
        n_total = int(round(total * FPS))
        for (ci, s0, dur, sp), c0 in zip(CUTS, starts):
            for raw in clip_frames(srcs[ci], s0, dur, sp):
                t = f / FPS
                img = Image.frombuffer("RGB", (W, H), raw).convert("RGBA")
                lt = t - c0
                big = c0 == REVEAL
                z = 1 + (0.1 if big else 0.06) * math.exp(-lt * 9) + 0.03 * lt / dur
                cw, ch = W / z, H / z
                img = img.resize((W, H), Image.BILINEAR, box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))
                img.alpha_composite(sh)
                if REVEAL <= t < REVEAL + 0.15:
                    img.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(190 * (1 - (t - REVEAL) / 0.15)))))
                img.alpha_composite(overlay(t, total))
                img = img.convert("RGB")
                if f == 0:
                    first = img
                if t >= total - LOOP:
                    img = Image.blend(img, first, clamp((t - (total - LOOP)) / LOOP))
                enc.stdin.write(img.tobytes())
                f += 1
        enc.stdin.close()
        enc.wait()
        audio = bgm(n_total / FPS, amb)
        with wave.open(str(wav), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(audio.tobytes())
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(vid), "-i", str(wav),
                        "-af", _loudness_filter(wav), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-shortest", "-movflags", "+faststart", str(out)], check=True)
    return out


def _order(paths):
    """파일 이름 끝의 촬영 시각(HHMMSS)으로 정렬."""
    def key(p):
        stem = p.stem
        return stem.rsplit("_", 1)[-1] if "_" in stem else stem
    return sorted(paths, key=key)


if __name__ == "__main__":
    args = sys.argv[1:]
    out = Path("output/almarasan_quiz.mp4")
    if "-o" in args:
        i = args.index("-o")
        out = Path(args[i + 1])
        args = args[:i] + args[i + 2:]
    paths = []
    for a in args:
        p = Path(a)
        paths += sorted(p.glob("*.mp4")) if p.is_dir() else [p]
    srcs = _order(paths)
    assert len(srcs) == 6, f"영상 6개가 필요합니다 (받은 개수: {len(srcs)})"
    print(render(srcs, out))
