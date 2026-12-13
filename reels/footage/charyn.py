"""
가로 영상 1개 → 세로 쇼츠: "여기 화성 아닙니다" (차른 캐니언)

 0.0  넓은 화면 그대로(위아래는 흐린 배경) + "여기 화성 아닙니다" → 2.2초부터 세로 화면으로 확대해 들어감
 2.6  "인생샷 찍는 중…"
 4.2  누군가 화면에 난입 → 정지 화면 0.6초 + 레코드 긁는 소리 + "잠깐, 누구세요?"
 4.8  음악 드롭, 춤추는 동안 박자마다 정보 스티커 (길이 약 154km · 1,200만 년 · 알마티에서 약 200km)
 9.8  협곡으로 걸어가는 뒷모습 + "카자흐스탄의 그랜드캐니언" + 태그 유도 → 첫 화면으로 반복

세로 화면은 사람을 따라가도록 가로 위치를 시간별로 지정(TRACK)해서 잘라 냄.
사실: 차른 캐니언 길이 약 154km, 약 1,200만 년 된 퇴적층, 알마티에서 약 200km (자료마다 190~220km).

사용:  python -m reels.footage.charyn <원본.mp4> [출력.mp4]
"""

from __future__ import annotations

import math
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from ..common import _loudness_filter, _reverb
from .butakovka import F, clamp, ease_back, ease_out, shade, text

W, H, FPS, SR = 1080, 1920, 30, 44100
SW, SH = 1920, 1080
CW = SH * W / H                     # 세로로 자를 폭 (607.5px)
YELLOW = (255, 214, 0)
SAND = (255, 190, 120)

WIDE_END = 2.2       # 넓은 화면 → 세로로 들어가는 시점 (원본 초)
ZOOM = 0.45          # 들어가는 데 걸리는 시간
FREEZE_AT = 4.2      # 정지 화면 (원본 초)
FREEZE = 0.6
DROP = FREEZE_AT + FREEZE          # 출력 기준 드롭 시점
OUTRO = 9.8                        # 출력 기준
BPM_BEAT = 0.5

# 세로 화면 중심 (원본 가로 위치 비율): 처음엔 사진 찍는 사람, 난입 후엔 춤추는 사람을 따라감
TRACK = [(0, 0.40), (3.4, 0.42), (4.0, 0.56), (4.4, 0.60), (5.0, 0.57), (5.7, 0.54), (6.5, 0.52),
         (9.0, 0.51), (9.6, 0.47), (10.6, 0.40), (11.1, 0.33), (11.6, 0.27), (12.0, 0.25)]

FACTS = [(5.3, "길이 약 154km", -1), (6.8, "1,200만 년의 작품", 1), (8.3, "알마티에서 약 200km", -1)]


def track(ts):
    xs, ys = zip(*TRACK)
    c = float(np.interp(ts, xs, ys))
    half = CW / 2 / SW
    return clamp(c, half, 1 - half)


def src_time(t_out):
    """출력 시간 → 원본 시간 (정지 구간 반영)."""
    if t_out < FREEZE_AT:
        return t_out
    if t_out < FREEZE_AT + FREEZE:
        return FREEZE_AT
    return t_out - FREEZE


def compose(frame: Image.Image, ts: float, t_out: float) -> Image.Image:
    """넓은 화면(흐린 배경 위) ↔ 세로 크롭을 k(0~1)로 이어서 만듦."""
    cx = track(ts)
    k = ease_out((t_out - WIDE_END) / ZOOM) if t_out >= WIDE_END else 0.0
    if k >= 0.999:
        x0 = cx * SW - CW / 2
        return frame.resize((W, H), Image.LANCZOS, box=(x0, 0, x0 + CW, SH))
    # 배경: 세로 크롭을 크게 흐림
    x0 = cx * SW - CW / 2
    bg = frame.resize((W // 4, H // 4), Image.BILINEAR, box=(x0, 0, x0 + CW, SH))
    bg = bg.filter(ImageFilter.GaussianBlur(10)).resize((W, H), Image.BILINEAR)
    bg = Image.eval(bg, lambda v: int(v * 0.75))
    # 앞: 전체 화면이 커지면서 사람 쪽으로 이동
    full_w = W * (1 + (SW / CW - 1) * k)
    scale = full_w / SW
    fh = SH * scale
    c = 0.5 + (cx - 0.5) * k
    left = W / 2 - full_w * c
    top = H / 2 - fh / 2
    # 화면 밖은 잘라서 계산량을 줄임
    sx0 = max(0.0, -left / scale)
    sx1 = min(SW, (W - left) / scale)
    sy0 = max(0.0, -top / scale)
    sy1 = min(SH, (H - top) / scale)
    part = frame.resize((max(1, int((sx1 - sx0) * scale)), max(1, int((sy1 - sy0) * scale))), Image.BILINEAR,
                        box=(sx0, sy0, sx1, sy1))
    bg.paste(part, (int(left + sx0 * scale), int(top + sy0 * scale)))
    return bg


def overlay(t, total):
    o = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(o)
    if t < WIDE_END + 0.2:
        k = ease_back(t / 0.25) if t > 0 else 1.0
        text(d, (540, 430), "여기 화성\n아닙니다", int(120 * (0.85 + 0.15 * k)), stroke=11)
        if t > 0.7:
            kk = ease_out((t - 0.7) / 0.3)
            d.rounded_rectangle((230, 1340, 850, 1430), 45, fill=(255, 255, 255, int(235 * kk)))
            d.text((540, 1385), "카자흐스탄 · 차른 캐니언", font=F(44), fill=(20, 20, 24, int(255 * kk)), anchor="mm")
        return o

    # 고정 머리말
    d.rounded_rectangle((300, 150, 780, 212), 31, fill=(255, 255, 255, 230))
    d.text((540, 181), "카자흐스탄 · 차른 캐니언", font=F(32), fill=(20, 20, 24), anchor="mm")

    if t < FREEZE_AT:
        lt = t - (WIDE_END + 0.2)
        dots = "." * (1 + int(lt * 3) % 3)
        text(d, (540, 400), f"인생샷 찍는 중{dots}", 80, stroke=9)
    elif t < DROP:
        lt = t - FREEZE_AT
        text(d, (540, 380), "잠깐,", 90, stroke=10)
        if lt > 0.2:
            k = ease_back((lt - 0.2) / 0.2)
            text(d, (540, 520), "누구세요?", int(130 * k) + 1, fill=YELLOW, stroke=12)
    elif t < OUTRO:
        lt = t - DROP
        # 춤 박자에 맞춰 흔들리는 큰 글자
        wob = 6 * math.sin(lt * math.pi * 4)
        text(d, (540 + wob, 330), "1,200만 년 된 협곡에서", 62, stroke=8)
        text(d, (540 - wob, 430), "갑자기 댄스타임", 92, fill=YELLOW, stroke=10)
        for t0, msg, side in FACTS:
            if t >= t0:
                k = ease_back((t - t0) / 0.25)
                y = 580 + FACTS.index((t0, msg, side)) * 110
                x = 540 + side * 190
                w = 230 * k
                if w > 30:
                    d.rounded_rectangle((x - w, y - 45, x + w, y + 45), 45, fill=SAND + (240,), outline=(0, 0, 0),
                                        width=4)
                    if k > 0.6:
                        d.text((x, y), msg, font=F(42), fill=(40, 22, 8), anchor="mm")
    else:
        lt = t - OUTRO
        k = ease_back(lt / 0.3)
        text(d, (540, 340), "카자흐스탄의", 72, stroke=8)
        text(d, (540, 470), "그랜드캐니언", int(120 * (0.6 + 0.4 * k)), fill=SAND, stroke=12)
        if lt > 0.8:
            kk = ease_back((lt - 0.8) / 0.3)
            w = max(46, 370 * kk)
            d.rounded_rectangle((540 - w, 1440, 540 + w, 1530), 45, fill=(255, 255, 255, 240))
            if kk > 0.6:
                d.text((540, 1485), "같이 갈 사람 댓글에 태그!", font=F(42), fill=(20, 20, 24), anchor="mm")
    return o


# ---------------------------------------------------------------- music
def bgm(total):
    """사막 그루브: 처음엔 바람 + 잔잔한 플럭 → 정지 화면에 레코드 긁힘 + 정적 → 드롭부터 신나는 비트."""
    n = int(total * SR)
    t = np.arange(n) / SR
    L = np.zeros(n, np.float32)
    R = np.zeros(n, np.float32)
    rng = np.random.default_rng(9)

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

    def snare():
        tt = np.arange(int(0.25 * SR)) / SR
        body = np.sin(2 * np.pi * 190 * tt) * np.exp(-tt * 25)
        return ((rng.normal(0, 1, len(tt)) * np.exp(-tt * 18) * 0.5 + body * 0.5) * 0.6).astype(np.float32)

    def hat(g=0.3):
        tt = np.arange(int(0.05 * SR)) / SR
        nz = rng.normal(0, 1, len(tt))
        return ((nz - np.convolve(nz, np.ones(3) / 3, "same")) * np.exp(-tt * 80) * g).astype(np.float32)

    def pluck(m, d=0.3, bright=1.0):
        """현을 뜯는 소리 (돔브라 느낌의 카플러스-스트롱)."""
        f = hz(m)
        p = max(2, int(SR / f))
        buf = rng.uniform(-1, 1, p)
        out = np.zeros(int(d * SR), np.float32)
        for i in range(len(out)):
            v = buf[i % p]
            out[i] = v
            buf[i % p] = 0.5 * (v + buf[(i + 1) % p]) * (0.996 if bright > 0.5 else 0.99)
        return out * 0.6

    def bass(m, d):
        tt = np.arange(int(d * SR)) / SR
        s = np.sin(2 * np.pi * hz(m) * tt) + 0.3 * np.sin(2 * np.pi * hz(m) * 2 * tt)
        return (s * np.clip(tt / 0.01, 0, 1) * np.exp(-tt * 3)).astype(np.float32)

    def stab(notes, d=0.18):
        tt = np.arange(int(d * SR)) / SR
        s = sum(np.sign(np.sin(2 * np.pi * hz(m) * tt)) * 0.3 + np.sin(2 * np.pi * hz(m) * tt) for m in notes)
        s = np.convolve(s, np.ones(8) / 8, "same")
        return (s * np.exp(-tt * 12) / len(notes)).astype(np.float32)

    # 바람 (계속)
    wind = np.convolve(rng.normal(0, 1, n), np.ones(200) / 200, "same")
    wind *= 0.5 + 0.5 * np.sin(2 * np.pi * 0.15 * t) ** 2
    wind = (wind / (np.abs(wind).max() + 1e-9) * 0.08).astype(np.float32)
    L += wind
    R += np.roll(wind, 3000)

    # 인트로: D단조 펜타토닉 플럭 리프 (조용히)
    riff = [62, 65, 67, 69, 67, 65, 62, 60]
    for i, m in enumerate(riff * 2):
        tt0 = 0.2 + i * 0.25
        if tt0 < FREEZE_AT - 0.05:
            both(tt0, pluck(m + 12, 0.4), 0.22, pan=0.3 if i % 2 else -0.3)
    for b in range(int(FREEZE_AT / 1.0)):
        both(0.2 + b * 1.0, kick(), 0.35)

    # 정지 화면: 레코드 긁힘
    tt = np.arange(int(0.35 * SR)) / SR
    f = 300 + 900 * np.abs(np.sin(2 * np.pi * 3 * tt))
    scratch = (np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.3 + rng.normal(0, 1, len(tt)) * 0.25) * np.exp(-tt * 4)
    both(FREEZE_AT, scratch.astype(np.float32), 0.8)
    L[int((FREEZE_AT + 0.35) * SR):int(DROP * SR)] *= 0.2
    R[int((FREEZE_AT + 0.35) * SR):int(DROP * SR)] *= 0.2

    # 드롭: 신나는 비트
    prog = [(38, [62, 65, 69]), (36, [60, 64, 67]), (34, [58, 62, 65]), (36, [60, 64, 67])]
    beat = BPM_BEAT
    kicks = []
    i = 0
    tb = DROP
    while tb < total:
        bar = i // 4
        root, ch = prog[bar % 4]
        q = i % 4
        both(tb, kick(), 0.9)
        kicks.append(tb)
        if q in (1, 3):
            both(tb, snare(), 0.55)
        for e in range(4):
            both(tb + e * beat / 4, hat(0.3 if e % 2 == 0 else 0.18))
        put(L, tb, bass(root, beat * 0.9), 0.45)
        put(R, tb, bass(root, beat * 0.9), 0.45)
        put(L, tb + beat * 0.75, bass(root + 12, beat * 0.25), 0.25)
        put(R, tb + beat * 0.75, bass(root + 12, beat * 0.25), 0.25)
        if q in (0, 2):
            both(tb + beat / 2, stab([c + 12 for c in ch]), 0.35)
        for s in range(2):
            m = riff[(i * 2 + s) % len(riff)] + 12
            both(tb + s * beat / 2, pluck(m, 0.3), 0.2, pan=0.35 if s else -0.35)
        tb += beat
        i += 1
    tc = np.arange(int(1.5 * SR)) / SR
    both(DROP, (rng.normal(0, 1, len(tc)) * np.exp(-tc * 2.5) * 0.3).astype(np.float32))
    # 정보 스티커가 붙을 때 '뿅'
    for t0, *_ in FACTS:
        tt = np.arange(int(0.12 * SR)) / SR
        both(t0, (np.sin(2 * np.pi * (600 + 2400 * tt / tt[-1]) * tt) * np.exp(-tt * 18) * 0.25).astype(np.float32))
    # 화면 전환 휙
    for t0 in (WIDE_END, OUTRO):
        m = int(0.35 * SR)
        tw = np.arange(m) / SR
        w = np.convolve(rng.normal(0, 1, m), np.ones(30) / 30, "same") * np.sin(np.pi * tw / 0.35) ** 2
        both(t0 - 0.15, w.astype(np.float32), 0.45)

    duck = np.ones(n, np.float32)
    for kt in kicks:
        a = int(kt * SR)
        m = min(n - a, int(0.22 * SR))
        if m > 0:
            duck[a:a + m] = np.minimum(duck[a:a + m], 0.6 + 0.4 * np.arange(m) / m)
    L *= duck
    R *= duck
    out = np.stack([L, R], 1)
    out = out + 0.15 * np.stack([_reverb(L, 5), _reverb(R, 6)], 1)
    out *= np.clip((total - t) / 0.35, 0, 1)[:, None]
    out = np.tanh(out * 1.3) * 0.85
    return (out * 32767).astype(np.int16)


# ---------------------------------------------------------------- render
def render(src: Path, out: Path):
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                str(src)], capture_output=True, text=True).stdout)
    n_src = int(dur * FPS)
    total = n_src / FPS + FREEZE
    n_out = int(total * FPS)
    grade = "eq=contrast=1.1:saturation=1.25:gamma=0.97,colorbalance=rh=0.05:rm=0.03:bh=-0.02,unsharp=5:5:0.6"
    dec = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", str(src), "-vf", f"scale={SW}:{SH},{grade}",
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    sh = shade()
    with tempfile.TemporaryDirectory() as td:
        vid, wav = Path(td) / "v.mp4", Path(td) / "a.wav"
        enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                                "-crf", "19", "-pix_fmt", "yuv420p", str(vid)], stdin=subprocess.PIPE)
        frames_read, cur = 0, None
        first = None
        for f in range(n_out):
            t = f / FPS
            ts = src_time(t)
            need = min(n_src - 1, int(round(ts * FPS)))
            while frames_read <= need:
                raw = dec.stdout.read(SW * SH * 3)
                if len(raw) < SW * SH * 3:
                    break
                cur = Image.frombuffer("RGB", (SW, SH), raw)
                frames_read += 1
            img = compose(cur, ts, t).convert("RGBA")
            # 정지 화면은 사람 쪽으로 살짝 당김, 드롭은 '쿵'
            z = 1.0
            if FREEZE_AT <= t < DROP:
                z = 1 + 0.12 * ease_out((t - FREEZE_AT) / 0.15)
            elif t >= DROP:
                z = 1 + 0.1 * math.exp(-(t - DROP) * 8) + 0.02 * math.sin((t - DROP) * math.pi * 2) ** 2
            if t >= OUTRO:
                z = max(z, 1 + 0.06 * math.exp(-(t - OUTRO) * 8))
            if z > 1.001:
                cw, chh = W / z, H / z
                img = img.resize((W, H), Image.BILINEAR, box=((W - cw) / 2, (H - chh) / 2 + (H - chh) * 0.15,
                                                             (W + cw) / 2, (H + chh) / 2 + (H - chh) * 0.15))
            if t >= WIDE_END + ZOOM:
                img.alpha_composite(sh)
            if DROP <= t < DROP + 0.12:
                img.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(170 * (1 - (t - DROP) / 0.12)))))
            if FREEZE_AT <= t < DROP:                       # 정지 화면: 살짝 흑백 + 가장자리 어둡게
                gray = img.convert("L").convert("RGBA")
                img = Image.blend(img, gray, 0.5)
            img.alpha_composite(overlay(t, total))
            img = img.convert("RGB")
            if f == 0:
                first = img
            if t >= total - 0.35:
                img = Image.blend(img, first, clamp((t - (total - 0.35)) / 0.35))
            enc.stdin.write(img.tobytes())
        enc.stdin.close()
        enc.wait()
        dec.stdout.close()
        dec.wait()
        audio = bgm(n_out / FPS)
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


if __name__ == "__main__":
    src = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("output/charyn_short.mp4")
    print(render(src, out))
