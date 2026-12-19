"""
직접 찍은 영상 5개 → 잔잔한 자연 쇼츠: "킴아사르 협곡" (후킹 없이, 대자연의 느낌)

- 흐린 오전 → 구름이 걷힌 한낮 순서로 이어 붙이고, 장면 사이는 1.2초씩 천천히 겹쳐 넘김
- 60fps로 찍힌 세 번째 영상은 0.8배 슬로로 부드럽게
- 자막은 작은 명조체로 천천히 나타났다 사라짐 (화면을 가리지 않게 아래쪽 1/3)
- 음악: 느린 피아노 + 현악 패드 + 바람 소리, 구름이 걷히는 장면에서 살짝 열리고 끝에서 잦아듦

사실: 킴아사르(Kim-Asar, 코미사로프 협곡)는 알마티 도심에서 등산로 입구까지 약 15분, 도심에서 가장 가까운 산골짜기로 소개됨.
일리 알라타우(Trans-Ili Alatau)는 톈산산맥 북쪽 자락.

사용:  python -m reels.footage.kimasar <영상 5개 (촬영 시각 순으로 정렬)> [-o 출력.mp4]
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
CLIPS = [(0, 0.0, 11.0, 1.0), (1, 1.0, 12.0, 1.0), (2, 0.0, 9.6, 0.8), (3, 0.0, 10.0, 1.0), (4, 0.0, 12.0, 1.0)]
XF = 1.2

# (시작, 끝, 글, 종류)
CAPTIONS = [
    (1.0, 5.6, "킴아사르 협곡", "title"),
    (5.9, 9.4, "알마티 도심에서 약 15분,\n가장 가까운 산골짜기", "line"),
    (11.0, 15.4, "구름이 조금씩 걷히고", "line"),
    (17.2, 20.4, "눈 속의 작은 오두막", "line"),
    (22.0, 26.6, "산 아래로\n끝없는 평원이 펼쳐집니다", "line"),
    (32.4, 36.6, "톈산산맥의 북쪽 자락,\n일리 알라타우", "line"),
    (37.0, 40.0, "눈 덮인 가문비나무 숲", "line"),
    (41.4, 45.6, "들리는 건\n바람 소리뿐", "line"),
    (46.4, 51.6, "2026. 12. 19\n겨울, 킴아사르", "end"),
]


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
    for t0, t1, s, kind in CAPTIONS:
        if not (t0 <= t < t1):
            continue
        a = smooth((t - t0) / 0.9) * smooth((t1 - t) / 0.9)
        rise = 12 * (1 - smooth((t - t0) / 1.2))
        if kind == "title":
            soft_text(img, (540, 860 + rise), s, F(SERIF_B, 104), a)
            soft_text(img, (540, 975 + rise), "KIM-ASAR GORGE · ALMATY", F(SANS_R, 30), a * 0.9, tracking=1)
            w = 140 * smooth((t - t0 - 0.4) / 1.0)
            if w > 1:
                ImageDraw.Draw(img).line((540 - w, 920 + rise, 540 + w, 920 + rise),
                                         fill=(255, 255, 255, int(200 * a)), width=2)
        elif kind == "end":
            soft_text(img, (540, 1380 + rise), s, F(SERIF_R, 50), a, spacing=1.6)
        else:
            soft_text(img, (540, 1400 + rise), s, F(SERIF_B, 58), a)


# ---------------------------------------------------------------- music
def bgm(total):
    """느린 앰비언트: 피아노(드문드문) + 현악 패드 + 낮은 드론 + 바람. 66BPM, D장조(라이디언 색)."""
    n = int(total * SR)
    t = np.arange(n) / SR
    L = np.zeros(n, np.float32)
    R = np.zeros(n, np.float32)
    rng = np.random.default_rng(21)
    starts, _ = timeline()
    clear = starts[1]          # 구름이 걷히는 장면
    peak = starts[2]

    def hz(m):
        return 440 * 2 ** ((m - 69) / 12)

    def put(buf, t0, s, g=1.0):
        i = int(t0 * SR)
        j = min(n, i + len(s))
        if 0 <= i < n:
            buf[i:j] += s[: j - i] * g

    def piano(m, d=4.0, vel=1.0):
        tt = np.arange(int(d * SR)) / SR
        f = hz(m)
        s = np.zeros_like(tt)
        for k, (a, dec) in enumerate(((1.0, 1.2), (0.45, 2.0), (0.22, 3.0), (0.1, 4.5), (0.05, 6.0)), 1):
            s += a * np.sin(2 * np.pi * f * k * (1 + 0.0004 * k * k) * tt) * np.exp(-tt * dec)
        att = np.clip(tt / 0.004, 0, 1)
        hammer = rng.normal(0, 1, len(tt)) * np.exp(-tt * 200) * 0.05
        return ((s * att + hammer) * 0.25 * vel).astype(np.float32)

    def strings(notes, d, g):
        tt = np.arange(int(d * SR)) / SR
        s = np.zeros_like(tt)
        for m in notes:
            for det in (-0.006, -0.002, 0.003, 0.007):
                ph = 2 * np.pi * hz(m) * (1 + det) * tt + 0.004 * np.sin(2 * np.pi * 5.2 * tt)
                saw = 2 * ((ph / (2 * np.pi)) % 1) - 1
                s += saw
        s = np.convolve(s, np.ones(40) / 40, "same")          # 부드럽게
        env = smooth_arr(tt / 2.5) * smooth_arr((d - tt) / 2.5)
        return (s * env * g / (len(notes) * 4)).astype(np.float32)

    def smooth_arr(x):
        x = np.clip(x, 0, 1)
        return x * x * (3 - 2 * x)

    beat = 60 / 66
    bar = beat * 4
    # D – A/C# – Bm – G(add9)  → 넓게 펼친 보이싱
    prog = [[50, 57, 62, 66, 69], [49, 57, 61, 64, 69], [47, 54, 62, 66, 71], [43, 55, 62, 67, 69]]
    mel = [74, 76, 78, 81, 78, 76, 74, 73, 71, 73, 74, 76, 78, 76, 74, 69]
    nb = int(math.ceil(total / bar)) + 1
    for b in range(nb):
        t0 = b * bar
        ch = prog[b % 4]
        open_ = smooth((t0 - clear + 2) / 4)              # 구름 걷힐 때부터 현악이 열림
        g = 0.10 + 0.10 * open_ + 0.05 * smooth((t0 - peak) / 4) - 0.12 * smooth((t0 - (total - 8)) / 6)
        put(L, t0 - 0.5, strings(ch[:4], bar + 2.5, max(0.04, g)))
        put(R, t0 - 0.5, strings([c + 12 for c in ch[1:4]], bar + 2.5, max(0.03, g * 0.7)))
        # 피아노: 마디 첫 박에 베이스, 분산화음 몇 개
        put(L, t0, piano(ch[0] - 12, 5.0, 0.6), 0.9)
        put(R, t0, piano(ch[0] - 12, 5.0, 0.6), 0.9)
        for k, m in enumerate(ch[1:4]):
            tk = t0 + beat * (1 + k) + 0.02 * k
            put(L if k % 2 else R, tk, piano(m, 4.0, 0.45), 0.8)
        # 멜로디: 구름 걷힌 뒤부터 2박마다 한 음
        if t0 >= clear - 0.5:
            for k in range(2):
                m = mel[(b * 2 + k) % len(mel)]
                put(L, t0 + k * 2 * beat, piano(m, 4.5, 0.55), 0.6)
                put(R, t0 + k * 2 * beat + 0.012, piano(m, 4.5, 0.55), 0.6)
    # 낮은 드론
    drone = (np.sin(2 * np.pi * hz(38) * t) * 0.5 + np.sin(2 * np.pi * hz(45) * t) * 0.3) * 0.05
    drone *= smooth_arr(t / 4) * smooth_arr((total - t) / 4)
    # 바람
    wind = np.convolve(rng.normal(0, 1, n), np.ones(300) / 300, "same")
    wind *= 0.55 + 0.45 * np.sin(2 * np.pi * 0.07 * t + 1) ** 2
    wind = wind / (np.abs(wind).max() + 1e-9) * 0.07
    L += (drone + wind).astype(np.float32)
    R += (drone + np.roll(wind, 7000)).astype(np.float32)
    out = np.stack([L, R], 1)
    out = out * 0.7 + 0.55 * np.stack([_reverb(L, 11), _reverb(R, 12)], 1)
    out *= (smooth_arr(t / 1.5) * smooth_arr((total - t) / 2.5))[:, None]
    out = np.tanh(out * 1.1) * 0.85
    return (out * 32767).astype(np.int16)


# ---------------------------------------------------------------- render
GRADE = ("eq=contrast=1.07:saturation=1.12:gamma=0.98,"
         "colorbalance=bs=0.05:bm=0.02:rh=0.02,unsharp=5:5:0.35")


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


def render(srcs, out: Path):
    with tempfile.TemporaryDirectory() as td:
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
            z = 1 + 0.04 * t / total
            cw, ch = W / z, H / z
            img = img.resize((W, H), Image.BICUBIC, box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))
            img.alpha_composite(shade)
            draw_captions(img, t)
            # 처음 0.8초 · 마지막 1.5초는 검은 화면에서 / 으로 천천히
            fade = smooth(t / 0.8) * smooth((total - t) / 1.5)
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
                        "-af", _loudness_filter(wav, target=-15.0), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-shortest", "-movflags", "+faststart", str(out)], check=True)
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    out = Path("output/kimasar.mp4")
    if "-o" in args:
        i = args.index("-o")
        out = Path(args[i + 1])
        args = args[:i] + args[i + 2:]
    srcs = sorted((Path(a) for a in args), key=lambda p: p.stem.rsplit("_", 1)[-1])
    assert len(srcs) == 5, f"영상 5개가 필요합니다 ({len(srcs)}개)"
    print(render(srcs, out))
