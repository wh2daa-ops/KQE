"""
카오스 게임: "아무 꼭짓점이나 골라 절반만 이동, 반복" → 무작위인데 시에르핀스키 삼각형이 나타남.
같은 규칙을 사각형에 쓰면 그냥 잡음. 규칙 하나("같은 꼭짓점 두 번 금지")를 더하면 새 프랙털.
기획: reels/plans/chaos_game.scenes.md / 디자인: reels/plans/chaos_game.design.md
"""

from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from ..common import FPS, SR, W, H, _reverb, _voice

SS = 2
X0 = 90                      # 모든 제목의 왼쪽 기준선
TITLE_Y = (250, 335)
FIG_C = (W / 2, 1000)        # 도형 중심

ACTS = {
    "A": dict(field=(12, 13, 18), ink=(236, 236, 240), dots=(255, 181, 71), accent=(255, 181, 71)),
    "B": dict(field=(52, 58, 72), ink=(236, 236, 240), dots=(236, 236, 240), accent=(236, 236, 240)),
    "C": dict(field=(242, 238, 230), ink=(20, 22, 28), dots=(20, 22, 28), accent=(214, 120, 26)),
}

_FB = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
_FR = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
_fc: dict = {}


def _font(size, bold=True):
    k = (size, bold)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(_FB if bold else _FR, size, index=1)
    return _fc[k]


def _tabular(d: ImageDraw.ImageDraw, x, y, s: str, size: int, fill):
    """숫자를 고정폭 칸에 그려 카운터가 흔들리지 않게 (왼쪽 정렬)."""
    f = _font(size)
    cell = f.getlength("0")
    for ch in s:
        w = f.getlength(ch)
        if ch.isdigit():
            d.text((x + (cell - w) / 2, y), ch, font=f, fill=fill, anchor="ls")
            x += cell
        else:
            d.text((x, y), ch, font=f, fill=fill, anchor="ls")
            x += w
    return x


def _ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


class _Seg:
    """한 막(act)의 점 생성 + 화면 시간표."""

    def __init__(self, act, verts, rule, t0, t_slow, n_slow, t_ramp_end, n_total, rng, start):
        self.act, self.verts, self.rule = act, np.array(verts, float), rule
        self.t0, self.t_slow, self.n_slow = t0, t_slow, n_slow
        self.t_ramp_end, self.n_total = t_ramp_end, n_total
        nv = len(verts)
        pts = np.empty((n_total + 1, 2))
        ch = np.empty(n_total + 1, int)
        p = np.array(start, float)
        pts[0], ch[0] = p, -1
        draws = rng.integers(0, nv, n_total * 3)
        k, prev = 0, -1
        for i in range(1, n_total + 1):
            c = draws[k]; k += 1
            while rule and c == prev:
                c = draws[k]; k += 1
            p = (p + self.verts[c]) / 2
            pts[i], ch[i], prev = p, c, c
        self.pts, self.choice = pts, ch

    def count(self, t: float) -> float:
        """t초까지 찍힌 점 개수(소수 = 이동 중)."""
        u = t - self.t0
        if u <= 0:
            return 0.0
        if u < self.t_slow:
            return u / self.t_slow * self.n_slow
        v = min(1.0, (u - self.t_slow) / (self.t_ramp_end - self.t0 - self.t_slow))
        a = 7.0
        return self.n_slow + (self.n_total - self.n_slow) * (math.exp(a * v) - 1) / (math.exp(a) - 1)


class ChaosGame:
    name = "chaos_game"
    melody_ok = False
    raw = True               # 블룸·흔들림 후처리 없이 (design.md: 글로우 금지)
    hashtags = ["#chaosgame", "#fractal", "#math", "#sierpinski", "#randomness",
                "#satisfying", "#science", "#mathematics", "#mindblowing", "#fyp"]
    hook = "Pick a random corner. Jump halfway"
    caption = ("Pick a random corner. Jump halfway. Repeat.\n"
               "Pure randomness draws a perfect fractal — then one extra rule draws a new one. 🔊\n"
               "This is the chaos game.")

    T_END = 29.5

    def __init__(self, seed: int):
        self.rng = np.random.default_rng(seed)
        self.popups = []

    def simulate(self) -> bool:
        cx, cy = FIG_C
        s = 900.0
        h = s * math.sqrt(3) / 2
        tri = [(cx, cy - h / 2 - 40), (cx - s / 2, cy + h / 2 - 40), (cx + s / 2, cy + h / 2 - 40)]
        q = 430.0
        sq = [(cx - q, cy - q), (cx + q, cy - q), (cx + q, cy + q), (cx - q, cy + q)]
        r = self.rng
        self.segs = [
            _Seg("A", tri, False, 0.4, 3.8, 8, 12.5, 420_000, r, (cx + 40, cy + 60)),
            _Seg("B", sq, False, 15.3, 0.9, 2, 18.0, 420_000, r, (cx + 30, cy - 50)),
            _Seg("C", sq, True, 20.6, 2.7, 5, 26.6, 650_000, r, (cx - 60, cy + 20)),
        ]
        self.cuts = [0.0, 15.0, 19.6]
        self.n_frames = int(self.T_END * FPS)
        self.audio = _Sound(self)
        return True

    # ------------------------------------------------------------ render
    def _seg_at(self, t):
        i = 0 if t < self.cuts[1] else 1 if t < self.cuts[2] else 2
        return self.segs[i]

    def _titles(self, t):
        if t < 12.5:
            return ("Pick a random corner.", "Jump halfway. Repeat."), 0.0
        if t < 15.0:
            return ("Randomness", "drew this."), 12.5
        if t < 18.2:
            return ("Now try", "4 corners."), 15.0
        if t < 19.6:
            return ("Now try 4 corners.", "Just noise."), 18.2
        if t < 27.0:
            return ("One more rule: never", "the same corner twice."), 19.6
        return ("Same dice.", "New rule."), 27.0

    def frames(self):
        hist = None
        cur = None
        drawn = 0
        for f in range(self.n_frames):
            t = f / FPS
            seg = self._seg_at(t)
            pal = ACTS[seg.act]
            if seg is not cur:                       # 막 전환: 하드 컷, 밀도 초기화
                cur, drawn = seg, 0
                hist = np.zeros((H * SS, W * SS), np.float32)
            n = seg.count(t)
            ni = min(int(n), seg.n_total)
            if ni > drawn:
                p = seg.pts[drawn + 1: ni + 1] * SS
                ix = np.clip(p[:, 0].astype(int), 0, W * SS - 1)
                iy = np.clip(p[:, 1].astype(int), 0, H * SS - 1)
                hist += np.bincount(iy * W * SS + ix, minlength=H * SS * W * SS).reshape(H * SS, W * SS)
                drawn = ni
            dens = hist.reshape(H, SS, W, SS).mean(axis=(1, 3))
            # 점이 드물 땐 3px로 퍼뜨림: 1px 점은 영상 압축에서 뭉개짐
            w = min(1.0, max(0.0, (80000 - ni) / 80000))
            if w > 0:
                pad = np.pad(dens, 1)
                box = sum(pad[1 + dy:H + 1 + dy, 1 + dx:W + 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1))
                dens = (1 - w) * dens + w * box * 0.6
            # 점이 적을 땐 한 점도 또렷하게, 많아지면 밀도 그대로 (빈 화면 방지)
            gain = (1.6 if seg.act != "B" else 0.9) * max(1.0, (20000 / max(ni, 1)) ** 0.5)
            gain = min(gain, 9.0)
            k = (1 - np.exp(-dens * gain))[..., None]
            field = np.array(pal["field"], np.float32)
            img = field + (np.array(pal["dots"], np.float32) - field) * k
            fr = Image.fromarray(img.astype(np.uint8), "RGB")
            d = ImageDraw.Draw(fr)
            self._draw_overlay(d, seg, pal, t, n, ni)
            yield fr

    def _draw_overlay(self, d, seg, pal, t, n, ni):
        ink, acc = pal["ink"], pal["accent"]
        slow = n <= seg.n_slow + 0.999
        # 꼭짓점
        cur_c = seg.choice[min(int(math.ceil(n)), seg.n_total)] if n > 0 else -1
        prev_c = seg.choice[max(0, int(math.ceil(n)) - 1)] if n > 0 else -1
        for i, (vx, vy) in enumerate(seg.verts):
            on = slow and i == cur_c and n > 0
            r = 16 if on else 11
            d.ellipse((vx - r, vy - r, vx + r, vy + r), fill=acc if on else ink)
            # 새 규칙: 방금 쓴 꼭짓점에 X 표시
            if seg.rule and slow and n > 0 and i == prev_c:
                o = 26
                d.line((vx - o, vy - o, vx + o, vy + o), fill=acc, width=6)
                d.line((vx - o, vy + o, vx + o, vy - o), fill=acc, width=6)
        # 천천히 보여주는 구간: 이동 중인 점 + 점선 안내
        if slow and n > 0:
            i = min(int(n), seg.n_total - 1)
            frac = _ease((n - int(n)) / 0.8)
            a, b = seg.pts[i], seg.pts[i + 1]
            v = seg.verts[seg.choice[i + 1]]
            for k in range(0, 20, 2):                # 꼭짓점까지 점선
                p0 = a + (v - a) * k / 20
                p1 = a + (v - a) * (k + 1) / 20
                d.line((*p0, *p1), fill=ink, width=3)
            p = a + (b - a) * frac
            for j in range(1, i + 1):                # 지금까지 찍힌 점 (크게)
                q = seg.pts[j]
                d.ellipse((q[0] - 6, q[1] - 6, q[0] + 6, q[1] + 6), fill=pal["dots"])
            d.ellipse((p[0] - 13, p[1] - 13, p[0] + 13, p[1] + 13), fill=acc, outline=ink, width=3)
        # 제목 (왼쪽 기준선 고정, 두 줄)
        (l1, l2), t0 = self._titles(t)
        k = _ease((t - t0) / 0.35)
        dy = 24 * (1 - k)
        col = tuple(int(pal["field"][c] + (ink[c] - pal["field"][c]) * k) for c in range(3))
        d.text((X0, TITLE_Y[0] + dy), l1, font=_font(68), fill=col, anchor="ls")
        d.text((X0, TITLE_Y[1] + dy), l2, font=_font(68), fill=col, anchor="ls")
        # 카운터 (고정폭 숫자) + 라벨
        x = _tabular(d, X0, 1700, f"{ni:,}", 120, ink)
        d.text((X0, 1765), "points", font=_font(34, False), fill=ink, anchor="ls")
        if seg.act == "A" and t < 15:
            d.text((X0, 1850), "each one: a random corner, halfway there", font=_font(28, False), fill=ink, anchor="ls")


class _Sound:
    """꼭짓점마다 고유음(천천히 할 때만), 빨라지면 상승음, 반전 순간 화음."""

    def __init__(self, sc: ChaosGame):
        self.sc = sc
        self.events, self.kicks, self.climax, self.build_start = [], [], None, None

    def render(self, duration, melody=None, music=True):
        m = int(duration * SR)
        L = np.zeros(m + 4 * SR, np.float32)
        notes = {"A": [293.7, 370.0, 440.0], "B": [293.7, 311.1, 415.3, 466.2], "C": [392.0, 493.9, 587.3, 740.0]}

        def put(t, snd, vol=1.0):
            i = int(t * SR)
            L[i:i + len(snd)] += snd * vol

        tt = np.arange(m) / SR
        riser = np.zeros(m, np.float32)
        for seg in self.sc.segs:
            # 점이 찍히는 순간마다 음 (초당 25개 이하일 때만)
            last = -1.0
            for i in range(1, seg.n_total + 1):
                # count(t) = i 가 되는 시점을 이분 탐색
                lo, hi = seg.t0, seg.t_ramp_end
                for _ in range(30):
                    mid = (lo + hi) / 2
                    if seg.count(mid) < i:
                        lo = mid
                    else:
                        hi = mid
                if hi - last < 0.04:
                    break
                vol = 0.5 if i <= seg.n_slow else 0.32
                put(hi, _voice("pluck", notes[seg.act][seg.choice[i] % len(notes[seg.act])]), vol)
                last = hi
            # 빨라지는 구간: 음높이가 올라가는 쉬머
            rate = np.zeros(m)
            mask = (tt > seg.t0 + seg.t_slow) & (tt < seg.t_ramp_end)
            if mask.any():
                u = (tt[mask] - (seg.t0 + seg.t_slow)) / (seg.t_ramp_end - seg.t0 - seg.t_slow)
                f0 = notes[seg.act][0] * (1 + u * 1.0)
                ph = 2 * np.pi * np.cumsum(f0) / SR
                tone = sum(np.sin(ph * r) / (j + 1) for j, r in enumerate((1, 1.5, 2, 3)))
                nz = np.random.default_rng(4).normal(0, 1, mask.sum())
                env = u ** 2 * 0.07
                riser[mask] += ((tone * 0.6 + nz * 0.25) * env).astype(np.float32)
        L[:m] += riser
        # 반전 순간
        put(12.5, _voice("chord", 293.7), 0.7)
        put(18.2, _voice("pop", 70.0), 0.8)
        put(27.0, _voice("win", 392.0), 0.8)
        # 막마다 낮은 드론
        drones = [(0.0, 15.0, (73.4, 110.0)), (15.0, 19.6, (73.4, 77.8)), (19.6, duration, (98.0, 146.8))]
        for a, b, fs in drones:
            sel = (tt >= a) & (tt < b)
            x = tt[sel] - a
            env = np.clip(x / 0.6, 0, 1) * np.clip((b - a - x) / 0.2, 0, 1)
            L[:m][sel] += (sum(np.sin(2 * np.pi * f * tt[sel]) for f in fs) * 0.05 * env).astype(np.float32)
        L = L[:m]
        wet = _reverb(L, 11)
        Lc = L + 0.35 * wet
        Rc = L + 0.35 * _reverb(L, 23)
        out = np.stack([Lc, Rc], 1)
        out *= np.clip((duration - tt) / 0.4, 0, 1)[:, None]
        out = np.tanh(out * 1.1) * 0.92
        return (out * 32767).astype(np.int16)
