"""
KQE Reels - render.py
Report → 1080x1920 세로 영상(mp4). PIL로 프레임을 그리고 ffmpeg로 인코딩한다.
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .data_source import Pick, Report

W, H, FPS = 1080, 1920, 30
INTRO, PER_PICK, OUTRO = 3.0, 3.4, 3.2
MAX_PICKS = 3

# 색상 (한국 증시 관례: 상승=빨강)
BG_TOP, BG_BOT = (10, 16, 32), (18, 28, 52)
CARD = (24, 34, 58)
CARD_LINE = (44, 58, 92)
TEXT = (245, 247, 250)
MUTED = (138, 150, 172)
GOLD = (245, 196, 81)
UP = (255, 82, 82)
DOWN = (72, 140, 255)

# Reels UI에 가려지지 않는 영역
SAFE_TOP, SAFE_BOT = 250, 1480

WEEKDAY = "월화수목금토일"

FONT_CANDIDATES = [
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-{w}.ttc", 1),
    ("/usr/share/fonts/noto-cjk/NotoSansCJK-{w}.ttc", 1),
    ("/System/Library/Fonts/AppleSDGothicNeo.ttc", 0),
    ("C:/Windows/Fonts/malgun{wb}.ttf", 0),
]
_font_cache: dict = {}


def font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    key = (size, bold)
    if key in _font_cache:
        return _font_cache[key]
    env = os.environ.get("REELS_FONT_BOLD" if bold else "REELS_FONT")
    paths = [(env, 0)] if env else []
    for p, idx in FONT_CANDIDATES:
        paths.append((p.format(w="Bold" if bold else "Regular", wb="bd" if bold else ""), idx))
    for p, idx in paths:
        if p and Path(p).exists():
            _font_cache[key] = ImageFont.truetype(p, size, index=idx)
            return _font_cache[key]
    raise RuntimeError("한글 폰트를 찾을 수 없습니다. fonts-noto-cjk 설치 또는 REELS_FONT_BOLD 지정 필요")


# ---------------------------------------------------------------- utils

def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def won(v: float) -> str:
    return f"{v:,.0f}원"


def eok(v: float) -> str:
    if v >= 1e12:
        return f"{v / 1e12:,.1f}조"
    return f"{v / 1e8:,.0f}억"


def pct(v: float) -> str:
    return f"{'+' if v >= 0 else ''}{v:.2f}%"


def text(d: ImageDraw.ImageDraw, xy, s, size, fill=TEXT, bold=True, anchor="la"):
    d.text(xy, s, font=font(size, bold), fill=fill, anchor=anchor)


def rrect(d, box, r, fill=None, outline=None, width=2):
    d.rounded_rectangle(box, r, fill=fill, outline=outline, width=width)


def make_background() -> Image.Image:
    bg = Image.new("RGB", (W, H))
    px = ImageDraw.Draw(bg)
    for y in range(H):
        k = y / (H - 1)
        c = tuple(int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * k) for i in range(3))
        px.line([(0, y), (W, y)], fill=c)
    # 은은한 그리드
    grid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    g = ImageDraw.Draw(grid)
    for x in range(0, W, 90):
        g.line([(x, 0), (x, H)], fill=(255, 255, 255, 8))
    for y in range(0, H, 90):
        g.line([(0, y), (W, y)], fill=(255, 255, 255, 8))
    bg.paste(grid, (0, 0), grid)
    return bg


def fade_layer(layer: Image.Image, k: float) -> Image.Image:
    if k >= 0.999:
        return layer
    a = layer.getchannel("A").point(lambda v: int(v * k))
    layer.putalpha(a)
    return layer


def scene_alpha(t, dur, fin=0.35, fout=0.25):
    return clamp(min(t / fin, (dur - t) / fout))


# ---------------------------------------------------------------- scenes

def date_label(r: Report) -> str:
    return f"{r.date:%Y.%m.%d} ({WEEKDAY[r.date.weekday()]}) 장마감"


def draw_intro(r: Report, t: float) -> Image.Image:
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    cx = W // 2

    # 날짜 칩
    s = date_label(r)
    tw = d.textlength(s, font=font(40))
    rrect(d, (cx - tw / 2 - 34, 330, cx + tw / 2 + 34, 410), 40, fill=CARD, outline=CARD_LINE)
    text(d, (cx, 370), s, 40, MUTED, anchor="mm")

    lines = [("오늘의", TEXT), ("52주 신고가", GOLD),
             ("돌파 종목" if r.mode == "breakout" else "임박 종목", TEXT)]
    for i, (s, c) in enumerate(lines):
        k = ease_out((t - 0.15 - i * 0.18) / 0.5)
        if k <= 0:
            continue
        y = 540 + i * 145 + (1 - k) * 60
        layer = Image.new("RGBA", (W, 200), (0, 0, 0, 0))
        text(ImageDraw.Draw(layer), (cx, 100), s, 128, c, anchor="mm")
        L.alpha_composite(fade_layer(layer, k), (0, int(y - 100)))

    # 종목 수 카운트업
    n = len(r.picks)
    k = ease_out((t - 0.9) / 0.9)
    if k > 0:
        shown = round(n * k)
        text(d, (cx, 1170), f"{shown}", 200, UP if r.mode == "breakout" else GOLD, anchor="ms")
        text(d, (cx, 1245), "종목", 56, TEXT, anchor="ms")
        sub = f"{r.universe_name} {r.scanned}종목 스캔 · 20일 평균 거래대금 20억↑"
        text(d, (cx, 1315), sub, 36, MUTED, bold=False, anchor="ms")
    if t > 1.8 and n:
        bounce = 10 * math.sin((t - 1.8) * 6)
        text(d, (cx, 1430 + bounce), f"TOP {min(n, MAX_PICKS)} 바로 공개 ↓", 48, GOLD, anchor="ms")
    return L


def draw_chart(p: Pick, box, prog: float, t: float) -> Image.Image:
    """box 크기의 RGBA 이미지 (2배 슈퍼샘플링 후 축소)."""
    bw, bh = box[2] - box[0], box[3] - box[1]
    S = 2
    img = Image.new("RGBA", (bw * S, bh * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rrect(d, (0, 0, bw * S - 1, bh * S - 1), 36 * S, fill=CARD + (255,), outline=CARD_LINE + (255,), width=2 * S)

    pad_l, pad_r, pad_t, pad_b = 40 * S, 40 * S, 90 * S, 50 * S
    xs0, xs1 = pad_l, bw * S - pad_r
    ys0, ys1 = pad_t, bh * S - pad_b
    hist = p.history
    lo, hi = min(hist), max(max(hist), p.prev_high)
    span = (hi - lo) or 1
    lo -= span * 0.06
    hi += span * 0.06

    def X(i):
        return xs0 + (xs1 - xs0) * i / (len(hist) - 1)

    def Y(v):
        return ys1 - (ys1 - ys0) * (v - lo) / (hi - lo)

    text(d, (pad_l, 34 * S), "최근 1년 종가", 30 * S, MUTED, bold=False)

    # 직전 52주 최고선 (점선)
    yh = Y(p.prev_high)
    x = xs0
    while x < xs1:
        d.line([(x, yh), (min(x + 16 * S, xs1), yh)], fill=GOLD + (200,), width=2 * S)
        x += 28 * S
    lbl = f"직전 52주 최고 {p.prev_high:,.0f}"
    text(d, (xs0, yh - 12 * S), lbl, 26 * S, GOLD, bold=False, anchor="ld")

    n = max(2, int(len(hist) * prog))
    pts = [(X(i), Y(hist[i])) for i in range(n)]
    col = UP if p.close >= hist[0] else DOWN
    # 면적 채우기
    area = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(area).polygon(pts + [(pts[-1][0], ys1), (pts[0][0], ys1)], fill=col + (46,))
    img.alpha_composite(area)
    d.line(pts, fill=col + (255,), width=5 * S, joint="curve")

    # 끝점 펄스
    ex, ey = pts[-1]
    if prog >= 0.999:
        pr = (8 + 14 * ((t * 1.6) % 1)) * S
        a = int(200 * (1 - (t * 1.6) % 1))
        d.ellipse((ex - pr * 2, ey - pr * 2, ex + pr * 2, ey + pr * 2), outline=UP + (a,), width=3 * S)
    d.ellipse((ex - 11 * S, ey - 11 * S, ex + 11 * S, ey + 11 * S), fill=TEXT + (255,))
    return img.resize((bw, bh), Image.LANCZOS)


def draw_pick(r: Report, p: Pick, rank: int, total: int, t: float) -> Image.Image:
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    x0 = 80

    rrect(d, (x0, 300, x0 + 230, 380), 40, fill=GOLD)
    text(d, (x0 + 115, 340), f"TOP {rank}", 44, BG_TOP, anchor="mm")
    text(d, (x0 + 255, 340), f"/ {total}", 40, MUTED, anchor="lm")
    tag = "신고가 돌파" if r.mode == "breakout" else "신고가 임박"
    text(d, (W - x0, 340), tag, 40, GOLD, anchor="rm")

    k = ease_out(t / 0.5)
    off = int((1 - k) * 80)
    name_size = 104 if len(p.name) <= 7 else 84
    text(d, (x0 + off, 420), p.name, name_size, TEXT)
    text(d, (x0 + off, 560), f"{p.ticker} · KOSPI", 36, MUTED, bold=False)

    col = UP if p.change_pct >= 0 else DOWN
    tri = "▲" if p.change_pct >= 0 else "▼"
    text(d, (x0, 700), won(p.close), 84, TEXT, anchor="ls")
    text(d, (W - x0, 700), f"{tri} {pct(p.change_pct)}", 64, col, anchor="rs")

    box = (x0, 760, W - x0, 1250)
    prog = ease_out((t - 0.25) / 1.6)
    L.alpha_composite(draw_chart(p, box, max(prog, 0.02), t), (box[0], box[1]))

    # 지표 카드 2개
    cw = (W - 2 * x0 - 30) // 2
    stats = [("직전 최고 대비", pct(p.gap_pct), UP if p.gap_pct >= 0 else GOLD),
             ("20일 평균 거래대금", eok(p.avg_value20), TEXT)]
    for i, (lab, val, c) in enumerate(stats):
        kk = ease_out((t - 0.9 - i * 0.15) / 0.45)
        if kk <= 0:
            continue
        bx = x0 + i * (cw + 30)
        layer = Image.new("RGBA", (cw, 190), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        rrect(ld, (0, 0, cw - 1, 189), 30, fill=CARD, outline=CARD_LINE)
        text(ld, (36, 40), lab, 32, MUTED, bold=False)
        text(ld, (36, 92), val, 60, c)
        L.alpha_composite(fade_layer(layer, kk), (bx, 1290 + int((1 - kk) * 30)))
    return L


def draw_outro(r: Report, t: float) -> Image.Image:
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    cx = W // 2
    k = ease_out(t / 0.6)
    y0 = 470 + int((1 - k) * 50)
    text(d, (cx, y0), "매일 장 마감 후", 76, TEXT, anchor="mm")
    text(d, (cx, y0 + 110), "신고가 종목", 96, GOLD, anchor="mm")
    text(d, (cx, y0 + 220), "자동 업데이트", 76, TEXT, anchor="mm")

    rest = r.picks[MAX_PICKS:]
    if rest:
        names = ", ".join(p.name for p in rest[:5]) + (f" 외 {len(rest) - 5}" if len(rest) > 5 else "")
        rrect(d, (80, 860, W - 80, 1060), 30, fill=CARD, outline=CARD_LINE)
        text(d, (cx, 915), "이 밖의 종목", 34, MUTED, bold=False, anchor="mm")
        f = font(40)
        while d.textlength(names, font=f) > W - 220 and f.size > 26:
            f = font(f.size - 2)
        d.text((cx, 990), names, font=f, fill=TEXT, anchor="mm")

    if t > 0.8:
        pulse = 1 + 0.04 * math.sin((t - 0.8) * 7)
        bw, bh = 560 * pulse, 120 * pulse
        rrect(d, (cx - bw / 2, 1200 - bh / 2, cx + bw / 2, 1200 + bh / 2), int(bh / 2), fill=UP)
        text(d, (cx, 1200), "팔로우하고 내일도 받기", 46, TEXT, anchor="mm")

    text(d, (cx, 1380), "본 영상은 정보 제공 목적이며 투자 권유가 아닙니다.", 30, MUTED, bold=False, anchor="mm")
    text(d, (cx, 1425), "투자 판단과 책임은 투자자 본인에게 있습니다.", 30, MUTED, bold=False, anchor="mm")
    return L


# ---------------------------------------------------------------- timeline

def build_timeline(r: Report):
    scenes = [(INTRO, lambda t: draw_intro(r, t))]
    top = r.picks[:MAX_PICKS]
    for i, p in enumerate(top):
        scenes.append((PER_PICK, lambda t, p=p, i=i: draw_pick(r, p, i + 1, len(top), t)))
    scenes.append((OUTRO, lambda t: draw_outro(r, t)))
    return scenes


def iter_frames(r: Report):
    bg = make_background()
    scenes = build_timeline(r)
    total = sum(d for d, _ in scenes)
    elapsed = 0.0
    for dur, fn in scenes:
        for f in range(int(round(dur * FPS))):
            t = f / FPS
            frame = bg.copy().convert("RGBA")
            frame.alpha_composite(fade_layer(fn(t), scene_alpha(t, dur)))
            # 상단 진행바
            g = ImageDraw.Draw(frame)
            prog = (elapsed + t) / total
            g.rounded_rectangle((80, 236, W - 80, 244), 4, fill=(255, 255, 255, 40))
            g.rounded_rectangle((80, 236, 80 + (W - 160) * prog, 244), 4, fill=GOLD)
            yield frame.convert("RGB")
        elapsed += dur


def duration(r: Report) -> float:
    return sum(d for d, _ in build_timeline(r))


def render(r: Report, out: Path, bgm: Path | None = None) -> Path:
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg가 필요합니다")
    out.parent.mkdir(parents=True, exist_ok=True)
    total = duration(r)
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if bgm and bgm.exists():
        cmd += ["-stream_loop", "-1", "-i", str(bgm),
                "-af", f"volume=0.6,afade=t=out:st={total - 1.5:.2f}:d=1.5"]
    else:
        # 무음 트랙 (오디오 없는 영상은 업로드 호환성이 떨어질 수 있음)
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    cmd += ["-map", "0:v", "-map", "1:a", "-t", f"{total:.2f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-profile:v", "high", "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
            "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for frame in iter_frames(r):
            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg 인코딩 실패")
    return out


def render_preview(r: Report, out: Path, at: list[float]) -> list[Path]:
    """검수용 정지 이미지 (전체 타임라인 기준 초)."""
    bg = make_background()
    scenes = build_timeline(r)
    paths = []
    for sec in at:
        acc = 0.0
        for dur, fn in scenes:
            if sec < acc + dur:
                t = sec - acc
                frame = bg.copy().convert("RGBA")
                frame.alpha_composite(fade_layer(fn(t), scene_alpha(t, dur)))
                p = out.with_name(f"{out.stem}_{sec:05.2f}s.png")
                frame.convert("RGB").save(p)
                paths.append(p)
                break
            acc += dur
    return paths
