"""
Reels - common.py
캔버스(2배 슈퍼샘플링), 폰트, 소리 합성, ffmpeg 인코딩 공통 모듈.
"""

from __future__ import annotations

import colorsys
import math
import os
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 60
SS = 2              # 슈퍼샘플링 배율 (안티앨리어싱)
SR = 44100
CX, CY = W / 2, H / 2

BG = (8, 8, 14)

FONT_PATHS = [
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc", 1),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 1),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 0),
    ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 0),
    ("C:/Windows/Fonts/arialbd.ttf", 0),
]
_fonts: dict = {}


def font(size: int) -> ImageFont.FreeTypeFont:
    if size not in _fonts:
        env = os.environ.get("REELS_FONT")
        for p, idx in ([(env, 0)] if env else []) + FONT_PATHS:
            if p and Path(p).exists():
                _fonts[size] = ImageFont.truetype(p, size, index=idx)
                break
        else:
            raise RuntimeError("폰트를 찾을 수 없습니다 (fonts-noto-cjk 설치 또는 REELS_FONT 지정)")
    return _fonts[size]


def hsv(h: float, s: float = 0.85, v: float = 1.0) -> tuple[int, int, int]:
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return int(r * 255), int(g * 255), int(b * 255)


def lerp_color(a, b, k: float):
    k = max(0.0, min(1.0, k))
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


_bg_cache: dict = {}


def background(tint=(30, 20, 60)) -> Image.Image:
    """중앙이 살짝 밝은 방사형 배경 (2배 해상도)."""
    if tint not in _bg_cache:
        w, h = W * SS, H * SS
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        d = np.sqrt(((xx - w / 2) / w) ** 2 + ((yy - h / 2) / (h * 0.75)) ** 2)
        k = np.clip(1 - d * 1.6, 0, 1)[..., None] ** 2
        img = np.array(BG, np.float32) + (np.array(tint, np.float32) - np.array(BG, np.float32)) * k
        _bg_cache[tint] = Image.fromarray(img.astype(np.uint8), "RGB")
    return _bg_cache[tint].copy()


class Canvas:
    """논리 좌표(1080x1920)로 그리면 2배 해상도에 그린 뒤 축소."""

    def __init__(self, tint=(30, 20, 60)):
        self.img = background(tint)
        self.d = ImageDraw.Draw(self.img)

    def circle(self, x, y, r, fill=None, outline=None, width=0):
        s = SS
        self.d.ellipse((x * s - r * s, y * s - r * s, x * s + r * s, y * s + r * s),
                       fill=fill, outline=outline, width=int(width * s))

    def arc(self, x, y, r, start, end, color, width):
        s = SS
        self.d.arc((x * s - r * s, y * s - r * s, x * s + r * s, y * s + r * s),
                   start, end, fill=color, width=int(width * s))

    def rect(self, x0, y0, x1, y1, fill=None, outline=None, width=0, radius=0):
        s = SS
        box = (x0 * s, y0 * s, x1 * s, y1 * s)
        if radius:
            self.d.rounded_rectangle(box, radius * s, fill=fill, outline=outline, width=int(width * s))
        else:
            self.d.rectangle(box, fill=fill, outline=outline, width=int(width * s))

    def text(self, x, y, s, size, fill=(255, 255, 255), anchor="mm", stroke=0, stroke_fill=(0, 0, 0)):
        self.d.text((x * SS, y * SS), s, font=font(int(size * SS)), fill=fill, anchor=anchor,
                    stroke_width=int(stroke * SS), stroke_fill=stroke_fill)

    def ball(self, x, y, r, color, glow: bool = False):
        """입체감 있는 공 (하이라이트·그림자 셰이딩 스프라이트)."""
        spr = ball_sprite(r, color)
        h = spr.size[0] / 2
        if glow:
            self.circle(x, y, r * 1.35, fill=lerp_color(color, BG, 0.78))
        self.img.paste(spr, (int(x * SS - h), int(y * SS - h)), spr)

    def paste_array(self, arr: np.ndarray, x0, y0):
        """arr: (h, w, 3) uint8 논리 해상도 → 2배로 확대해 붙임."""
        im = Image.fromarray(arr, "RGB").resize((arr.shape[1] * SS, arr.shape[0] * SS), Image.NEAREST)
        self.img.paste(im, (int(x0 * SS), int(y0 * SS)))

    def frame(self) -> Image.Image:
        return self.img.reduce(SS)


_sprites: dict = {}


def ball_sprite(r: float, color) -> Image.Image:
    key = (round(r * SS), tuple(color))
    if key in _sprites:
        return _sprites[key]
    rs = r * SS
    size = int(math.ceil(rs * 2)) + 4
    c = size / 2
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) + 0.5
    dist = np.hypot(xx - c, yy - c)
    alpha = np.clip(rs - dist + 0.5, 0, 1)
    # 왼쪽 위에서 오는 빛
    lx, ly = (xx - c) / rs + 0.38, (yy - c) / rs + 0.38
    shade = np.clip(1.08 - 0.5 * np.hypot(lx, ly), 0.38, 1.0)
    spec = np.exp(-(((xx - c) / rs + 0.36) ** 2 + ((yy - c) / rs + 0.40) ** 2) / (2 * 0.13 ** 2))
    rim = np.clip((dist / rs - 0.82) / 0.18, 0, 1) * 0.25          # 가장자리 반사광
    col = np.array(color, np.float32)
    rgb = col * shade[..., None] + 255 * (spec * 0.75 + rim * 0.4)[..., None]
    arr = np.dstack([np.clip(rgb, 0, 255), alpha * 255]).astype(np.uint8)
    _sprites[key] = Image.fromarray(arr, "RGBA")
    if len(_sprites) > 4000:
        _sprites.clear()
    return _sprites[key]


def ease_back(t: float) -> float:
    t = max(0.0, min(1.0, t))
    c1 = 1.9
    return 1 + (c1 + 1) * (t - 1) ** 3 + c1 * (t - 1) ** 2


def hook(cv: "Canvas", t: float, s: str, y: float = 330, size: float = 62):
    """첫 화면 훅 문구: 튀어나오듯 등장."""
    k = ease_back(t / 0.45)
    if k > 0.05:
        cv.text(CX, y, s, size * k, stroke=4)


def postprocess(frames, events, glow: float = 0.55):
    """블룸(글로우) + 큰 사건(화음·팡·승리) 때 화면 흔들림과 섬광."""
    impacts = [(t, {"chord": 0.5, "pop": 1.0, "win": 0.6}[k]) for t, k, *_ in events
               if k in ("chord", "pop", "win")]
    lut = [int(v * glow) for v in range(256)] * 3
    for f, fr in enumerate(frames):
        t = f / FPS
        shake = flash = 0.0
        for ti, st in impacts:
            if 0 <= t - ti < 0.6:
                shake += st * math.exp(-(t - ti) * 10)
                flash += st * math.exp(-(t - ti) * 18)
        small = fr.resize((W // 4, H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(5))
        fr = ImageChops.screen(fr, small.resize((W, H), Image.BILINEAR).point(lut))
        if flash > 0.02:
            fr = Image.blend(fr, Image.new("RGB", (W, H), (255, 255, 255)), min(0.28, flash * 0.22))
        if shake > 0.03:
            a = 18 * min(shake, 1.5)
            dx, dy = int(a * math.sin(t * 91)), int(a * math.cos(t * 77))
            moved = Image.new("RGB", (W, H), BG)
            moved.paste(fr, (dx, dy))
            fr = moved
        yield fr


# ---------------------------------------------------------------- audio

PENTA = [0, 2, 4, 7, 9]


def note_freq(n: int, base: float = 220.0) -> float:
    octave, deg = divmod(n, len(PENTA))
    return base * 2 ** ((12 * octave + PENTA[deg]) / 12)


class Audio:
    """이벤트(시간, 종류, 음높이)를 모아 마지막에 합성."""

    def __init__(self):
        self.events: list[tuple[float, str, float, float, float]] = []
        self._last: dict = {}

    def add(self, t: float, kind: str, freq: float = 440.0, vol: float = 0.5,
            min_gap: float = 0.0, key: str | None = None, pan: float = 0.0):
        k = key or kind
        if min_gap and t - self._last.get(k, -9) < min_gap:
            return
        self._last[k] = t
        self.events.append((t, kind, freq, vol, max(-1.0, min(1.0, pan))))

    def render(self, duration: float, drone: float | None = 110.0) -> np.ndarray:
        n = int(duration * SR) + 2 * SR
        L = np.zeros(n, np.float32)
        Rt = np.zeros(n, np.float32)
        for t0, kind, f, vol, pan in self.events:
            snd = _voice(kind, f) * vol
            i = int(t0 * SR)
            j = min(n, i + len(snd))
            if i >= n:
                continue
            a = (pan + 1) * math.pi / 4
            L[i:j] += snd[: j - i] * math.cos(a) * 1.41
            Rt[i:j] += snd[: j - i] * math.sin(a) * 1.41
        t = np.arange(n) / SR
        if drone:
            lfo = 0.5 + 0.5 * np.sin(2 * np.pi * 0.12 * t)
            pad = (np.sin(2 * np.pi * drone * t) + 0.5 * np.sin(2 * np.pi * drone * 1.5 * t)
                   + 0.25 * np.sin(2 * np.pi * drone * 2.0 * t + 0.7)) * (0.022 + 0.018 * lfo)
            fade = np.clip(np.minimum(t / 1.0, (duration - t) / 1.2), 0, 1)
            L += (pad * fade).astype(np.float32)
            Rt += (np.roll(pad, 300) * fade).astype(np.float32)
        # 잔향 (지수 감쇠 노이즈 임펄스 응답, 좌우 다른 IR)
        L = L + 0.32 * _reverb(L, 11)
        Rt = Rt + 0.32 * _reverb(Rt, 23)
        m = int(duration * SR)
        L, Rt = L[:m], Rt[:m]
        fade_out = np.clip((duration - t[:m]) / 0.4, 0, 1)
        out = np.stack([L, Rt], 1) * fade_out[:, None]
        out = np.tanh(out * 1.1) * 0.92
        return (out * 32767).astype(np.int16)


def _reverb(x: np.ndarray, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n_ir = int(1.6 * SR)
    ti = np.arange(n_ir) / SR
    ir = rng.normal(0, 1, n_ir) * np.exp(-ti * 3.2)
    ir[: int(0.02 * SR)] = 0                     # 프리딜레이 20ms
    ir /= np.sqrt((ir ** 2).sum())
    size = 1 << int(np.ceil(np.log2(len(x) + n_ir)))
    y = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[: len(x)]
    return y.astype(np.float32)


_voice_cache: dict = {}


def _voice(kind: str, f: float) -> np.ndarray:
    key = (kind, round(f, 2))
    if key in _voice_cache:
        return _voice_cache[key]
    if kind == "pluck":
        t = np.arange(int(0.45 * SR)) / SR
        env = np.exp(-t * 9) * (1 - np.exp(-t * 600))
        w = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 18) \
            + 0.15 * np.sin(2 * np.pi * 3 * f * t) * np.exp(-t * 30)
        s = w * env * 0.5
    elif kind == "chord":
        t = np.arange(int(1.6 * SR)) / SR
        env = np.exp(-t * 3) * (1 - np.exp(-t * 300))
        s = sum(np.sin(2 * np.pi * f * r * t) for r in (1, 1.26, 1.5, 2)) * env * 0.22
    elif kind == "pop":
        t = np.arange(int(0.6 * SR)) / SR
        rng = np.random.default_rng(1)
        noise = rng.normal(0, 1, len(t)) * np.exp(-t * 25)
        thump = np.sin(2 * np.pi * (f * np.exp(-t * 8)) * t) * np.exp(-t * 7)
        s = (noise * 0.35 + thump) * 0.6
    elif kind == "win":
        t = np.arange(int(2.8 * SR)) / SR
        s = np.zeros_like(t)
        for k, r in enumerate((1, 1.26, 1.5, 2, 2.52, 3)):
            dt = k * 0.09
            tt = np.clip(t - dt, 0, None)
            env = (t >= dt) * np.exp(-tt * 1.6) * (1 - np.exp(-tt * 300))
            s += np.sin(2 * np.pi * f * r * tt) * env * 0.18
    elif kind == "tick":
        t = np.arange(int(0.08 * SR)) / SR
        s = np.sin(2 * np.pi * f * t) * np.exp(-t * 60) * 0.4
    else:
        raise ValueError(kind)
    _voice_cache[key] = s.astype(np.float32)
    return _voice_cache[key]


# ---------------------------------------------------------------- encode

def encode(frames, audio: np.ndarray, out: Path, n_frames: int) -> Path:
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg가 필요합니다")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "a.wav"
        with wave.open(str(wav), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(audio.tobytes())
        cmd = ["ffmpeg", "-y", "-loglevel", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
               "-i", str(wav), "-map", "0:v", "-map", "1:a",
               "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
               "-profile:v", "high", "-c:a", "aac", "-b:a", "192k",
               "-t", f"{n_frames / FPS:.3f}", "-movflags", "+faststart", str(out)]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        try:
            for fr in frames:
                proc.stdin.write(fr.tobytes())
        finally:
            proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("ffmpeg 인코딩 실패")
    return out


def angle_diff(a: float, b: float) -> float:
    """두 각도(도) 차이, -180~180."""
    return (a - b + 180) % 360 - 180


def deg(x: float) -> float:
    return math.degrees(x) % 360
