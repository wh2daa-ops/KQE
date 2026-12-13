"""
직접 찍은 영상 → 정보형 카운트다운 쇼츠: "알마티 부타코브카 폭포, 가기 전 알아야 할 5가지"

구성 (원본 15초를 그대로 쓰고 위에 글자·효과를 얹음, 120BPM 박자에 장면 전환을 맞춤)
 0.0  훅: 첫 프레임부터 큰 글자 + 5칸 진행 표시
 2.5  5 시내에서 차로 20~30분
 4.5  4 10월 말인데 벌써 고드름
 7.0  3 폭포 높이 약 30m   (카메라가 내려가는 동안 높이 눈금이 30m → 0m)
 9.5  2 왕복 3~4시간 트레킹
12.0  1 바닥은 빙판, 등산화 필수  ← 음악 드롭 (훅의 '1번은 모르면 고생'에 대한 답)
13.6  저장·댓글 유도 → 마지막 0.35초 첫 화면으로 녹아듦 (반복 재생)

수치는 여러 가이드의 공통 범위만 씀 (폭포 높이 약 30m, 하단 폭포 왕복 3~4시간, 시내에서 차로 20~30분).

사용:  python -m reels.footage.butakovka <원본.mp4> [출력.mp4]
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
BPM = 120
BEAT = 60 / BPM
FB = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FR = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
_fc: dict = {}

YELLOW = (255, 214, 0)
ICE = (120, 220, 255)

ITEMS = [  # (시작, 번호, 제목, 설명)
    (2.5, 5, "시내에서 차로 20~30분", "알마티 근교 · 메데우 방향"),
    (4.5, 4, "10월 말인데 벌써 고드름", "10월 26일 촬영 · 산속은 이미 겨울"),
    (7.0, 3, "폭포 높이 약 30m", "밑에서 올려다보면 압도적"),
    (9.5, 2, "왕복 3~4시간 트레킹", "가볍게 다녀오는 당일치기 코스"),
    (12.0, 1, "바닥은 빙판! 등산화 필수", "추운 날엔 아이젠까지 챙기세요"),
]
HOOK_END = 2.5
DROP = 12.0
CTA = 13.6
LOOP = 0.35


def F(size, bold=True):
    k = (int(size), bold)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(FB if bold else FR, int(size), index=1)
    return _fc[k]


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out(k):
    return 1 - (1 - clamp(k)) ** 3


def ease_back(k, s=1.7):
    k = clamp(k) - 1
    return k * k * ((s + 1) * k + s) + 1


def text(d, xy, s, size, fill=(255, 255, 255), stroke=8, anchor="mm", bold=True, spacing=1.15):
    """굵은 흰 글자 + 검은 테두리 (어떤 배경에서도 읽히게)."""
    lines = s.split("\n")
    gap = size * spacing
    x, y = xy
    y0 = y - gap * (len(lines) - 1) / 2
    for i, ln in enumerate(lines):
        d.text((x, y0 + i * gap), ln, font=F(size, bold), fill=fill, anchor=anchor,
               stroke_width=stroke, stroke_fill=(0, 0, 0))


def shade():
    """위·아래 어둡게 (글자 가독성) + 가장자리 비네팅."""
    a = np.zeros((H, W), np.float32)
    y = np.arange(H)[:, None] / H
    a += np.clip((0.30 - y) / 0.30, 0, 1)[:, :] ** 1.5 * 0.62
    a += np.clip((y - 0.55) / 0.45, 0, 1) ** 1.6 * 0.55
    x = np.arange(W)[None, :] / W
    r = np.sqrt((x - 0.5) ** 2 * 1.6 + (y - 0.5) ** 2)
    a += np.clip((r - 0.45) / 0.4, 0, 1) * 0.35
    im = Image.fromarray((np.clip(a, 0, 0.85) * 255).astype(np.uint8), "L")
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.putalpha(im)
    return out


def item_at(t):
    cur = None
    for it in ITEMS:
        if t >= it[0]:
            cur = it
    return cur


def overlay(t, total):
    o = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(o)

    # ---- 고정 머리말 (어디서 넘겨 봐도 무슨 영상인지)
    d.rounded_rectangle((300, 150, 780, 212), 31, fill=(255, 255, 255, 235))
    d.text((540, 181), "알마티 근교 · 부타코브카 폭포", font=F(32), fill=(20, 20, 24), anchor="mm")
    text(d, (540, 285), "가기 전 알아야 할 5가지", 64, stroke=7)

    # ---- 진행 표시: 5 4 3 2 1
    cur = item_at(t)
    for i, n in enumerate((5, 4, 3, 2, 1)):
        x = 540 + (i - 2) * 96
        done = cur is not None and n > cur[1]
        now = cur is not None and n == cur[1]
        r = 34 if now else 28
        if now:
            pulse = 1 + 0.12 * math.exp(-(t - cur[0]) * 8)
            r *= pulse
            d.ellipse((x - r, 385 - r, x + r, 385 + r), fill=YELLOW)
            d.text((x, 386), str(n), font=F(int(40 * pulse)), fill=(20, 20, 24), anchor="mm")
        else:
            d.ellipse((x - r, 385 - r, x + r, 385 + r), fill=(255, 255, 255, 230) if done else (0, 0, 0, 120),
                      outline=(255, 255, 255, 200), width=3)
            d.text((x, 386), "✓" if done else str(n), font=F(34), fill=(20, 20, 24) if done else (255, 255, 255),
                   anchor="mm")

    # ---- 훅
    if t < HOOK_END:
        k = ease_back(t / 0.25) if t > 0 else 1.0       # 첫 프레임부터 글자가 보이게
        size = int(118 * (0.85 + 0.15 * k))
        text(d, (540, 900), "알마티 가면\n여기 무조건\n가세요", size, stroke=10)
        if t > 0.9:
            kk = ease_out((t - 0.9) / 0.3)
            d.rounded_rectangle((210, 1290 - 10 * (1 - kk), 870, 1380 - 10 * (1 - kk)), 45, fill=YELLOW + (int(255 * kk),))
            d.text((540, 1335 - 10 * (1 - kk)), "1번은 모르면 고생합니다", font=F(42), fill=(20, 20, 24, int(255 * kk)),
                   anchor="mm")
        return o

    # ---- 항목 카드
    t0, n, title, sub = cur
    lt = t - t0
    k = ease_back(lt / 0.28)
    cy = 1300
    # 큰 번호
    r = 92 * k
    if r > 4:
        d.ellipse((540 - r, cy - 210 - r, 540 + r, cy - 210 + r), fill=YELLOW, outline=(0, 0, 0), width=6)
        d.text((540, cy - 205), str(n), font=F(max(8, int(120 * k))), fill=(20, 20, 24), anchor="mm")
    # 제목: 아래에서 튀어 오름
    yy = cy + 60 * (1 - ease_out(lt / 0.25))
    size = 84 if len(title) <= 11 else 74
    text(d, (540, yy), title, size, fill=YELLOW if n == 1 else (255, 255, 255), stroke=9)
    if lt > 0.25:
        a = int(255 * ease_out((lt - 0.25) / 0.25))
        d.rounded_rectangle((140, cy + 85, 940, cy + 165), 40, fill=(0, 0, 0, int(a * 0.55)))
        d.text((540, cy + 125), sub, font=F(44), fill=(255, 255, 255, a), anchor="mm")

    # 3번: 폭포 높이 눈금 (카메라가 내려가면 30m → 0m)
    if n == 3:
        p = clamp((lt - 0.2) / 2.0)
        m = 30 * (1 - ease_out(p))
        x0, ya, yb = 95, 560, 1080
        d.line((x0, ya, x0, yb), fill=(255, 255, 255), width=6)
        for i in range(7):
            y = ya + (yb - ya) * i / 6
            d.line((x0, y, x0 + (40 if i % 3 == 0 else 22), y), fill=(255, 255, 255), width=5)
            if i % 3 == 0:
                text(d, (x0 + 58, y), f"{30 - i * 5}m", 34, stroke=5, anchor="lm")
        yi = ya + (yb - ya) * (1 - m / 30)
        d.polygon([(x0 + 4, yi), (x0 + 36, yi - 20), (x0 + 36, yi + 20)], fill=ICE)
        text(d, (x0 + 175, yi), f"{m:4.1f}m", 52, fill=ICE, stroke=7, anchor="lm")

    # 4번: 고드름 강조 (얼음 결정 느낌의 반짝임)
    if n == 4:
        for i in range(10):
            ph = i * 1.7
            x = 120 + (i * 97) % 840
            y = 520 + (i * 211) % 520
            s = 10 + 10 * (0.5 + 0.5 * math.sin(t * 6 + ph))
            c = (255, 255, 255, int(150 + 100 * math.sin(t * 6 + ph) ** 2))
            d.line((x - s, y, x + s, y), fill=c, width=3)
            d.line((x, y - s, x, y + s), fill=c, width=3)

    # 끝: 저장·댓글 유도
    if t >= CTA:
        kk = ease_back((t - CTA) / 0.3)
        w = max(46, 380 * kk)
        d.rounded_rectangle((540 - w, 1530, 540 + w, 1620), 45, fill=(255, 255, 255, 240))
        if kk > 0.6:
            d.text((540, 1575), "저장해 두고 알마티 갈 때 꺼내 보기", font=F(38), fill=(20, 20, 24), anchor="mm")
        if t > CTA + 0.4:
            text(d, (540, 1690), "2편: 알마티 근교 호수 · 협곡 보고 싶으면 댓글 '2'", 36, stroke=6)
    return o


# ---------------------------------------------------------------- music
def bgm(total: float, ambience: np.ndarray) -> np.ndarray:
    """120BPM 밝은 여행 하우스: A–E–F#m–D 코드, 플럭 아르페지오, 12초에 드롭."""
    n = int(total * SR)
    t = np.arange(n) / SR
    L = np.zeros(n, np.float32)
    R = np.zeros(n, np.float32)
    rng = np.random.default_rng(3)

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
        nz = rng.normal(0, 1, len(tt))
        env = np.exp(-tt * 22) + 0.6 * np.exp(-np.abs(tt - 0.012) * 300)
        return (nz * env * 0.5).astype(np.float32)

    def hat(open_=False):
        tt = np.arange(int((0.2 if open_ else 0.05) * SR)) / SR
        nz = rng.normal(0, 1, len(tt))
        nz = nz - np.convolve(nz, np.ones(3) / 3, "same")
        return (nz * np.exp(-tt * (18 if open_ else 80)) * 0.35).astype(np.float32)

    def pluck(m, d=0.32):
        tt = np.arange(int(d * SR)) / SR
        f = hz(m)
        s = sum(np.sin(2 * np.pi * f * k * tt) * np.exp(-tt * (8 + 6 * k)) / k for k in (1, 2, 3, 4))
        return (s * 0.5).astype(np.float32)

    def pad(notes, d):
        tt = np.arange(int(d * SR)) / SR
        s = 0
        for m in notes:
            for det in (-0.004, 0.004):
                ph = 2 * np.pi * hz(m) * (1 + det) * tt
                s = s + (2 * ((ph / (2 * np.pi)) % 1) - 1) * 0.5        # 톱니파
        s = np.convolve(s, np.ones(18) / 18, "same")                     # 부드럽게
        env = np.clip(tt / 0.08, 0, 1) * np.clip((d - tt) / 0.1, 0, 1)
        return (s * env / len(notes)).astype(np.float32)

    def sub(m, d):
        tt = np.arange(int(d * SR)) / SR
        return (np.sin(2 * np.pi * hz(m) * tt) * np.clip(tt / 0.01, 0, 1) * np.clip((d - tt) / 0.05, 0, 1)).astype(np.float32)

    prog = [(57, [57, 61, 64, 69]), (52, [56, 59, 64, 68]), (54, [57, 61, 66, 69]), (50, [57, 62, 66, 69])]
    bar = BEAT * 4
    nbars = int(math.ceil(total / bar)) + 1
    kicks = []
    for b in range(nbars):
        t0 = b * bar
        root, ch = prog[b % 4]
        drop = t0 >= DROP - 0.01
        build = DROP - bar * 2 <= t0 < DROP
        put(L, t0, pad(ch, bar), 0.10 if not drop else 0.14)
        put(R, t0, pad([c + 12 for c in ch[1:]], bar), 0.07 if not drop else 0.10)
        for s in range(8):                                  # 8분음표 아르페지오 (좌우로 번갈아)
            m = ch[[0, 2, 1, 3, 2, 1, 3, 2][s]] + 12
            both(t0 + s * BEAT / 2, pluck(m), 0.16, pan=0.35 if s % 2 else -0.35)
        for q in range(4):
            tq = t0 + q * BEAT
            if not (build and t0 + bar > DROP - 0.01 and q >= 2):   # 드롭 직전 2박은 비움
                both(tq, kick(), 0.85)
                kicks.append(tq)
                both(tq + BEAT / 2, hat(True), 0.18)
            if q in (1, 3):
                both(tq, clap(), 0.35)
            for e in range(2):
                both(tq + e * BEAT / 2, hat(), 0.12)
            if drop:
                both(tq + BEAT / 4, hat(), 0.08)
                both(tq + 3 * BEAT / 4, hat(), 0.08)
            put(L, tq + BEAT / 2, sub(root - 12, BEAT / 2), 0.28)
            put(R, tq + BEAT / 2, sub(root - 12, BEAT / 2), 0.28)

    # 드롭 앞 상승음 + 정적, 드롭에 크래시
    ru = int(2 * bar * SR)
    i0 = int((DROP - 2 * bar) * SR)
    tt = np.arange(ru) / SR
    nz = rng.normal(0, 1, ru)
    nz = np.convolve(nz, np.ones(6) / 6, "same")
    rise = (nz * (tt / tt[-1]) ** 2 * 0.25).astype(np.float32)
    L[i0:i0 + ru] += rise[: n - i0]
    R[i0:i0 + ru] += rise[: n - i0]
    tc = np.arange(int(1.6 * SR)) / SR
    crash = (rng.normal(0, 1, len(tc)) * np.exp(-tc * 2.5) * 0.3).astype(np.float32)
    both(DROP, crash)
    both(DROP, kick(), 1.0)

    # 장면이 바뀔 때마다 휙 소리
    for t0, *_ in ITEMS:
        m = int(0.3 * SR)
        tw = np.arange(m) / SR
        w = np.convolve(rng.normal(0, 1, m), np.ones(30) / 30, "same") * np.sin(np.pi * tw / 0.3) ** 2
        both(t0 - 0.2, w.astype(np.float32), 0.5)

    # 사이드체인: 킥마다 음악을 살짝 눌러 '펌핑'
    duck = np.ones(n, np.float32)
    for kt in kicks:
        i = int(kt * SR)
        m = min(n - i, int(0.25 * SR))
        if m > 0:
            duck[i:i + m] = np.minimum(duck[i:i + m], 0.55 + 0.45 * (np.arange(m) / m))
    L *= duck
    R *= duck
    mus = np.stack([L, R], 1)
    mus = mus + 0.15 * np.stack([_reverb(L, 1), _reverb(R, 2)], 1)
    # 현장음(폭포 소리)을 밑에 깔아 '거기 있는' 느낌
    amb = ambience[:n]
    if len(amb) < n:
        amb = np.pad(amb, ((0, n - len(amb)), (0, 0)))
    amb = amb / (np.sqrt((amb ** 2).mean()) + 1e-9) * 0.05
    out = mus * 0.9 + amb
    fade = np.clip((total - t) / 0.35, 0, 1)
    out *= fade[:, None]
    out = np.tanh(out * 1.3) * 0.85
    return (out * 32767).astype(np.int16)


# ---------------------------------------------------------------- render
def render(src: Path, out: Path):
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                str(src)], capture_output=True, text=True).stdout)
    n_frames = int(dur * FPS)
    total = n_frames / FPS
    grade = ("scale=1080:1920,fps=30,eq=contrast=1.12:saturation=1.22:gamma=0.96,"
             "colorbalance=bs=0.06:bm=0.03:rh=0.02,unsharp=5:5:0.5")
    dec = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", str(src), "-vf", grade, "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    amb_raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(src), "-ac", "2", "-ar", str(SR),
                              "-af", "highpass=f=120", "-f", "f32le", "-"], capture_output=True).stdout
    amb = np.frombuffer(amb_raw, np.float32).reshape(-1, 2)

    with tempfile.TemporaryDirectory() as td:
        vid = Path(td) / "v.mp4"
        wav = Path(td) / "a.wav"
        enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                                "-crf", "17", "-pix_fmt", "yuv420p", str(vid)], stdin=subprocess.PIPE)
        sh = shade()
        first = None
        cuts = [0.0] + [it[0] for it in ITEMS]
        for f in range(n_frames):
            raw = dec.stdout.read(W * H * 3)
            if len(raw) < W * H * 3:
                break
            t = f / FPS
            img = Image.frombuffer("RGB", (W, H), raw).convert("RGBA")
            # 장면 전환마다 '쿵' 줌 + 드롭에서 더 크게
            last = max(c for c in cuts if c <= t)
            z = 1 + (0.09 if last == DROP else 0.05) * math.exp(-(t - last) * 9) + 0.02 * t / total
            if z > 1.001:
                cw, ch = W / z, H / z
                img = img.resize((W, H), Image.BILINEAR, box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))
            img.alpha_composite(sh)
            if DROP <= t < DROP + 0.12:                       # 드롭 순간 하얀 번쩍
                flash = Image.new("RGBA", (W, H), (255, 255, 255, int(170 * (1 - (t - DROP) / 0.12))))
                img.alpha_composite(flash)
            img.alpha_composite(overlay(t, total))
            img = img.convert("RGB")
            if f == 0:
                first = img
            if t >= total - LOOP:
                img = Image.blend(img, first, clamp((t - (total - LOOP)) / LOOP))
            enc.stdin.write(img.tobytes())
        enc.stdin.close()
        enc.wait()
        dec.stdout.close()
        dec.wait()

        audio = bgm(total, amb)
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
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("output/butakovka_short.mp4")
    print(render(src, out))
