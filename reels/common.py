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


def hook(cv: "Canvas", t: float, s: str, y: float = 330, size: float | None = None):
    """첫 화면 훅 문구. 0프레임부터 크게 보여야 함(피드에서 첫인상·썸네일).
    폭 960px에 맞춰 자동으로 크기를 줄이고, 길면 두 줄로 나눔."""
    big = size or 100
    lines = s.split("\n")
    f = font(int(big * SS))
    widest = lambda ls: max(f.getlength(x) for x in ls) / SS
    if len(lines) == 1 and widest(lines) > 960 and " " in s:
        words = s.split(" ")
        best = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
        lines = [" ".join(words[:best]), " ".join(words[best:])]
    fit = min(big, big * 960 / widest(lines))
    pop = 1 + 0.12 * max(0.0, 1 - t / 0.25) + 0.03 * math.sin(t * 6)
    gap = fit * 1.12
    y0 = y - gap * (len(lines) - 1) / 2
    for i, line in enumerate(lines):
        cv.text(CX, y0 + i * gap, line, fit * pop, stroke=max(4, fit / 14))


_vignette: dict = {}


def _red_vignette() -> Image.Image:
    if "v" not in _vignette:
        yy, xx = np.mgrid[0:H // 4, 0:W // 4].astype(np.float32)
        d = np.sqrt(((xx - W / 8) / (W / 8)) ** 2 + ((yy - H / 8) / (H / 8)) ** 2)
        k = np.clip((d - 0.75) / 0.55, 0, 1) ** 2
        arr = (k[..., None] * np.array([255, 30, 50], np.float32)).astype(np.uint8)
        _vignette["v"] = Image.fromarray(arr, "RGB").resize((W, H), Image.BILINEAR)
    return _vignette["v"]


CONFETTI_COLORS = [(255, 80, 90), (255, 200, 60), (80, 220, 120), (70, 160, 255), (200, 110, 255), (255, 255, 255)]


def _confetti(draw: ImageDraw.ImageDraw, age: float, seed: int = 5):
    rng = np.random.default_rng(seed)
    for k in range(170):
        side = k % 2
        x0 = -20 if side == 0 else W + 20
        y0 = rng.uniform(H * 0.45, H * 0.75)
        vx = rng.uniform(500, 1300) * (1 if side == 0 else -1)
        vy = rng.uniform(-1900, -900)
        delay = rng.uniform(0, 0.25)
        a = age - delay
        if a <= 0:
            continue
        drag = (1 - math.exp(-a * 1.6)) / 1.6
        x = x0 + vx * drag
        y = y0 + vy * drag + 700 * a * a
        if y > H + 40:
            continue
        w, h = rng.uniform(10, 18), rng.uniform(5, 9)
        ang = rng.uniform(0, 6.28) + a * rng.uniform(4, 12)
        flip = abs(math.cos(a * rng.uniform(5, 11)))
        c, sn = math.cos(ang), math.sin(ang)
        pts = [(x + c * dx - sn * dy * flip, y + sn * dx + c * dy * flip)
               for dx, dy in ((-w, -h), (w, -h), (w, h), (-w, h))]
        draw.polygon(pts, fill=CONFETTI_COLORS[k % len(CONFETTI_COLORS)])


def _popups(img: Image.Image, t: float, popups) -> Image.Image:
    act = [p for p in popups if 0 <= t - p[0] < 0.9]
    if not act:
        return img
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for t0, x, y, text, col in act:
        a = t - t0
        scale = ease_back(a / 0.22)
        alpha = int(255 * max(0.0, min(1.0, (0.9 - a) / 0.3)))
        size = max(8, int(64 * scale))
        x = max(160, min(W - 160, x))
        d.text((x, y - 90 * ease_out(a / 0.9)), text, font=font(size), anchor="mm",
               fill=tuple(col) + (alpha,), stroke_width=5, stroke_fill=(0, 0, 0, alpha))
    out = img.convert("RGBA")
    out.alpha_composite(layer)
    return out.convert("RGB")


def postprocess(frames, audio: "Audio", popups=(), glow: float = 0.55, n_frames: int | None = None,
                loop: float = 0.4):
    """블룸 + 비트에 맞춘 줌 펀치 + 빌드업 붉은 비네트 + 드롭 순간 섬광·흔들림·컨페티 + 팝업 문구."""
    events = audio.events
    impacts = [(t, {"chord": 0.5, "pop": 1.0, "win": 0.6}[k]) for t, k, *_ in events
               if k in ("chord", "pop", "win")]
    kicks = getattr(audio, "kicks", [])
    climax = getattr(audio, "climax", None)
    build = getattr(audio, "build_start", None)
    lut = [int(v * glow) for v in range(256)] * 3
    vig = _red_vignette()
    ki = 0
    for f, fr in enumerate(frames):
        t = f / FPS
        shake = flash = 0.0
        for ti, st in impacts:
            if 0 <= t - ti < 0.6:
                shake += st * math.exp(-(t - ti) * 10)
                flash += st * math.exp(-(t - ti) * 18)
        small = fr.resize((W // 4, H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(5))
        fr = ImageChops.screen(fr, small.resize((W, H), Image.BILINEAR).point(lut))
        # 빌드업: 박자마다 붉은 테두리가 점점 진하게
        if build is not None and climax is not None and build <= t < climax:
            prog = (t - build) / (climax - build)
            beat_ph = ((t - build) * 2.133) % 1
            k = (0.12 + 0.43 * prog) * (0.45 + 0.55 * math.exp(-beat_ph * 5))
            fr = ImageChops.screen(fr, vig.point([int(v * k) for v in range(256)] * 3))
        # 킥마다 살짝 줌 (드롭 이후 더 크게)
        while ki + 1 < len(kicks) and kicks[ki + 1] <= t:
            ki += 1
        zoom = 0.0
        if kicks and kicks[ki] <= t:
            big = climax is not None and t >= climax
            zoom = (0.028 if big else 0.012) * math.exp(-(t - kicks[ki]) * 9)
        if climax is not None and 0 <= t - climax < 0.5:
            zoom += 0.07 * math.exp(-(t - climax) * 6)
        if zoom > 0.002:
            cw, ch = W / (1 + zoom), H / (1 + zoom)
            fr = fr.resize((W, H), Image.BILINEAR,
                           box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))
        if climax is not None and 0 <= t - climax < 3.2:
            _confetti(ImageDraw.Draw(fr), t - climax)
        fr = _popups(fr, t, popups)
        if flash > 0.02:
            fr = Image.blend(fr, Image.new("RGB", (W, H), (255, 255, 255)), min(0.3, flash * 0.24))
        if shake > 0.03:
            a = 18 * min(shake, 1.5)
            dx, dy = int(a * math.sin(t * 91)), int(a * math.cos(t * 77))
            moved = Image.new("RGB", (W, H), BG)
            moved.paste(fr, (dx, dy))
            fr = moved
        if f == 0:
            first = fr
        # 마지막 0.4초는 첫 화면으로 녹아들게: 반복 재생이 끊김 없이 이어짐(시청 지속률 100% 이상)
        if n_frames and loop and f >= n_frames - int(loop * FPS):
            k = (f - (n_frames - int(loop * FPS))) / int(loop * FPS)
            fr = Image.blend(fr, first, k * k)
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

    def climax_time(self) -> float | None:
        ev = sorted(self.events)
        for t, k, *_ in ev:
            if k in ("win", "pop"):
                return t
        chords = [t for t, k, *_ in ev if k == "chord"]
        return chords[-1] if chords else None

    def render(self, duration: float, melody: list[int] | None = None, music: bool = True) -> np.ndarray:
        from .music import build_track, lead_voice, midi_freq

        n = int(duration * SR) + 2 * SR
        L = np.zeros(n, np.float32)
        Rt = np.zeros(n, np.float32)
        mi = 0
        for t0, kind, f, vol, pan in sorted(self.events):
            if melody and kind == "pluck":
                snd = lead_voice(round(midi_freq(melody[mi % len(melody)]), 2)) * (0.55 + 0.6 * vol)
                mi += 1
            else:
                snd = _voice(kind, f) * vol
            i = int(t0 * SR)
            j = min(n, i + len(snd))
            if i >= n:
                continue
            a = (pan + 1) * math.pi / 4
            L[i:j] += snd[: j - i] * math.cos(a) * 1.41
            Rt[i:j] += snd[: j - i] * math.sin(a) * 1.41
        self.notes_played = mi
        L = L + 0.3 * _reverb(L, 11)
        Rt = Rt + 0.3 * _reverb(Rt, 23)
        m = int(duration * SR)
        out = np.stack([L[:m], Rt[:m]], 1)
        self.kicks, self.climax, self.build_start = [], None, None
        if music:
            climax = self.climax_time() or duration * 0.75
            track, kicks, build = build_track(duration, climax)
            # 드롭 전에는 음악을 낮게, 빌드업에서 올리고, 드롭에서 최대로
            tt = np.arange(m) / SR
            g = np.where(tt < build, 0.8,
                         np.where(tt < climax, 0.8 + 0.1 * (tt - build) / max(climax - build, 1e-6), 1.0))
            out = out * 0.85 + track[:m] * (g * 0.8)[:, None]
            self.kicks, self.climax, self.build_start = kicks, climax, build
        t = np.arange(m) / SR
        out *= np.clip((duration - t) / 0.4, 0, 1)[:, None]
        out = np.tanh(out * 1.05) * 0.93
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

def _loudness_filter(wav: Path, target: float = -14.0) -> str:
    """곡 전체에 같은 이득을 주고 피크만 리미터로 누름 (1패스 loudnorm은 구간별로 눌러 클라이맥스가 죽음)."""
    import re
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(wav), "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    gain = target - float(m[-1]) if m else 0.0
    return f"volume={gain:.2f}dB,alimiter=limit=0.79:level=false"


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
               "-profile:v", "high", "-af", _loudness_filter(wav), "-ar", "48000",
               "-c:a", "aac", "-b:a", "192k",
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
