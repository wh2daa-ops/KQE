"""
나비효과: 0.0000001°씩만 다르게 놓은 이중 진자 1,000개.
처음엔 한 줄로 겹쳐 움직이다가 몇 초 만에 완전히 흩어지고(혼돈),
마지막엔 테이프를 되감듯 시간이 거꾸로 흘러 다시 하나로 모인다.

소리도 같은 이야기를 한다: 진자 36개가 바닥을 지날 때마다 종이 울리는데,
같이 움직일 땐 하나의 화음, 흩어지면 반짝이는 소리 구름, 되감기 땐 거꾸로 재생.
"""

from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from ..common import FPS, SR, W, H, hsv, ease_out

N = 1000
SUB = 8
GROUPS = 6
EPS_DEG = 1e-7
L_PX = 300.0
PIV = (W / 2, 840.0)
TRAIL = 16
REW_SPEED = 2
FREEZE = 0.6
HOLD = 2.4
SOUND_N = 36
# D 리디안 계열: 동시에 울리면 화음, 흩어지면 반짝이는 아르페지오
SCALE = [50, 57, 62, 64, 66, 69, 71, 73, 74, 76, 78, 81, 83, 85, 86, 88]

_FB = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
_FR = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
_fc: dict = {}


def _font(size: int, bold: bool = False):
    k = (size, bold)
    if k not in _fc:
        try:
            _fc[k] = ImageFont.truetype(_FB if bold else _FR, size, index=1)
        except OSError:
            from ..common import font
            _fc[k] = font(size)
    return _fc[k]


def _deriv(s, g):
    t1, t2, w1, w2 = s
    d = t1 - t2
    den = 3 - np.cos(2 * d)
    a1 = (-g * 3 * np.sin(t1) - g * np.sin(t1 - 2 * t2) - 2 * np.sin(d) * (w2 * w2 + w1 * w1 * np.cos(d))) / den
    a2 = (2 * np.sin(d) * (2 * w1 * w1 + 2 * g * np.cos(t1) + w2 * w2 * np.cos(d))) / den
    return np.array([w1, w2, a1, a2])


def _bell(f: float) -> np.ndarray:
    t = np.arange(int(1.8 * SR)) / SR
    env = np.exp(-t * 2.6) * (1 - np.exp(-t * 400))
    w = (np.sin(2 * np.pi * f * t) + 0.32 * np.sin(2 * np.pi * 2.76 * f * t) * np.exp(-t * 4)
         + 0.12 * np.sin(2 * np.pi * 5.4 * f * t) * np.exp(-t * 9))
    return (w * env).astype(np.float32)


def _midi(m):
    return 440.0 * 2 ** ((m - 69) / 12)


class _Sound:
    """postprocess가 읽는 속성(events/kicks/climax)은 비워 둠: 흔들림·컨페티 없이 절제된 연출."""

    def __init__(self, scene: "Butterfly"):
        self.sc = scene
        self.events, self.kicks, self.climax, self.build_start = [], [], None, None

    def render(self, duration: float, melody=None, music: bool = True) -> np.ndarray:
        sc = self.sc
        tf = sc.n_fwd / FPS
        n = int((tf + 2) * SR)
        L = np.zeros(n, np.float32)
        R = np.zeros(n, np.float32)
        gain = 0.55 / math.sqrt(SOUND_N)
        for t0, k, pan in sc.crossings:
            snd = _bell(_midi(SCALE[k % len(SCALE)])) * gain
            i = int(t0 * SR)
            j = min(n, i + len(snd))
            a = (pan + 1) * math.pi / 4
            L[i:j] += snd[: j - i] * math.cos(a) * 1.4
            R[i:j] += snd[: j - i] * math.sin(a) * 1.4
        fwd = np.stack([L, R], 1)
        # 잔향
        rng = np.random.default_rng(3)
        ir_n = int(2.4 * SR)
        ti = np.arange(ir_n) / SR
        for c in range(2):
            ir = rng.normal(0, 1, ir_n) * np.exp(-ti * 2.2)
            ir[: int(0.03 * SR)] = 0
            ir /= np.sqrt((ir ** 2).sum())
            size = 1 << int(np.ceil(np.log2(n + ir_n)))
            wet = np.fft.irfft(np.fft.rfft(fwd[:, c], size) * np.fft.rfft(ir, size), size)[:n]
            fwd[:, c] += 0.45 * wet.astype(np.float32)

        m = int(duration * SR)
        out = np.zeros((m, 2), np.float32)
        nf = int(tf * SR)
        out[:nf] += fwd[:nf]
        # 정지: 꼬리만 남기고 테이프 멈춤
        i0 = nf
        fr = int(FREEZE * SR)
        tail = fwd[nf:nf + fr] * np.linspace(1, 0, fr)[:, None] ** 2
        out[i0:i0 + len(tail)] += tail
        # 되감기: 앞 구간을 거꾸로, 2배속(한 옥타브 위)
        i1 = i0 + fr
        rev = fwd[:nf][::-1][::REW_SPEED] * 0.8
        j1 = min(m, i1 + len(rev))
        out[i1:j1] += rev[: j1 - i1]
        # 다시 하나가 되는 순간: 전체 화음
        tm = np.arange(int(4 * SR)) / SR
        chord = sum(_bell(_midi(x))[: len(tm)] for x in (50, 57, 62, 66, 69, 74, 78)) * 0.16
        j2 = min(m, j1 + len(chord))
        out[j1:j2] += chord[: j2 - j1, None]
        # 바닥에 깔리는 패드: 혼돈이 커질수록 낮은 공기음이 올라감
        t = np.arange(m) / SR
        pad = sum(np.sin(2 * np.pi * _midi(x) * t + 0.4 * np.sin(2 * np.pi * 0.21 * t * (k + 1)))
                  for k, x in enumerate((38, 45, 50, 57)))
        chaos = np.interp(t, sc.timeline_t, sc.timeline_chaos)
        noise = np.convolve(np.random.default_rng(9).normal(0, 1, m), np.ones(400) / 400, "same") * 6
        bed = pad * 0.035 * (0.6 + 0.8 * chaos) + noise * 0.05 * chaos
        out += bed[:, None].astype(np.float32)
        out *= np.clip(t / 0.3, 0, 1)[:, None] * np.clip((duration - t) / 0.5, 0, 1)[:, None]
        out = np.tanh(out * 1.1) * 0.92
        return (out * 32767).astype(np.int16)


class Butterfly:
    name = "butterfly"
    melody_ok = False
    hashtags = ["#chaostheory", "#butterflyeffect", "#physics", "#doublependulum", "#simulation",
                "#satisfying", "#science", "#math", "#mindblowing", "#fyp"]

    def __init__(self, seed: int):
        rng = np.random.default_rng(seed)
        self.t1 = float(rng.uniform(1.7, 2.6)) * (1 if rng.random() < 0.5 else -1)
        self.t2 = float(rng.uniform(1.9, 3.0)) * (1 if rng.random() < 0.5 else -1)
        self.g = 9.81 * float(rng.uniform(2.0, 2.6))
        h0 = float(rng.uniform(0, 1))
        span = float(rng.uniform(0.45, 0.7))
        self.colors = np.array([hsv(h0 + span * k / (GROUPS - 1), 0.72, 1.0) for k in range(GROUPS)],
                               np.float32) / 255
        self.audio = _Sound(self)
        self.popups = []
        self.hook = "1,000 pendulums"
        self.caption = ("1,000 double pendulums, each released just 0.0000001° apart.\n"
                        "Watch order turn into chaos — then rewind it. 🦋 Sound on 🔊\n"
                        "This is the butterfly effect.")

    # ------------------------------------------------------------ physics
    def simulate(self) -> bool:
        eps = math.radians(EPS_DEG)
        s = np.array([np.full(N, self.t1), self.t2 + np.arange(N) * eps, np.zeros(N), np.zeros(N)])
        dt = 1 / (FPS * SUB)
        sound_idx = np.linspace(0, N - 1, SOUND_N).astype(int)
        prev = np.sin(s[1][sound_idx])
        pos, diff, crossings = [], [], []
        f, t_chaos = 0, None
        while True:
            for k in range(SUB):
                k1 = _deriv(s, self.g)
                k2 = _deriv(s + dt / 2 * k1, self.g)
                k3 = _deriv(s + dt / 2 * k2, self.g)
                k4 = _deriv(s + dt * k3, self.g)
                s = s + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
                cur = np.sin(s[1][sound_idx])
                low = np.cos(s[1][sound_idx]) > 0          # 아래쪽(바닥 근처)을 지날 때만
                hit = np.nonzero((np.sign(cur) != np.sign(prev)) & low)[0]
                tt = f / FPS + k * dt
                for h in hit:
                    x = math.sin(s[0][sound_idx[h]]) + cur[h]
                    crossings.append((tt, int(h), max(-1.0, min(1.0, x / 2))))
                prev = cur
            x1, y1 = np.sin(s[0]), np.cos(s[0])
            x2, y2 = x1 + np.sin(s[1]), y1 + np.cos(s[1])
            pos.append(np.stack([x1, y1, x2, y2]).astype(np.float32))
            d = np.degrees(np.abs((s[1] - s[1][0] + np.pi) % (2 * np.pi) - np.pi))
            d = np.maximum(d, np.degrees(np.abs((s[0] - s[0][0] + np.pi) % (2 * np.pi) - np.pi)))
            diff.append(float(d.max()) if f else EPS_DEG * (N - 1))
            spread = float(np.hypot(x2.std(), y2.std()))
            if t_chaos is None and spread > 1.0:
                t_chaos = f / FPS
            f += 1
            if t_chaos is not None and f / FPS >= t_chaos + 3.2:
                break
            if f / FPS > 16:
                break
        if t_chaos is None:
            return False
        self.pos, self.diff, self.crossings = pos, diff, crossings
        self.n_fwd = len(pos)
        self.t_chaos = t_chaos
        # 재생 순서(정방향 프레임 인덱스): 정방향 → 정지 → 2배속 되감기 → 처음 상태에서 정지
        seq = list(range(self.n_fwd))
        seq += [self.n_fwd - 1] * int(FREEZE * FPS)
        self.rew_start = len(seq)
        seq += list(range(self.n_fwd - 1, -1, -REW_SPEED))
        self.rew_end = len(seq)
        seq += [0] * int(HOLD * FPS)
        self.seq = seq
        self.n_frames = len(seq)
        spread_t = [float(np.hypot(p[2].std(), p[3].std())) for p in pos]
        self.timeline_t = np.arange(self.n_frames) / FPS
        self.timeline_chaos = np.array([min(1.0, spread_t[i] / 1.2) for i in seq])
        # 흥미 조건: 처음 4초는 완벽히 하나, 혼돈은 6~10초 사이에 시작
        return 6.0 <= t_chaos <= 10.0 and self.n_frames / FPS <= 29

    # ------------------------------------------------------------ render
    def _bg(self):
        if not hasattr(self, "_bgc"):
            yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
            d = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - PIV[1]) / (H * 0.6)) ** 2)
            k = np.clip(1 - d * 1.5, 0, 1) ** 2
            base = np.array([5, 6, 12], np.float32)
            glow = np.array([22, 20, 40], np.float32)
            self._bgc = base + (glow - base) * k[..., None]
        return self._bgc

    def _layers(self, p: int) -> np.ndarray:
        """그룹별 흑백 레이어를 2배 해상도로 그린 뒤 축소, 색을 곱해 더함(가산 혼합)."""
        idx = self.seq[p]
        P = self.pos[idx]
        ss = 2
        px, py = PIV[0] * ss, PIV[1] * ss
        Ls = L_PX * ss
        x1, y1 = px + P[0] * Ls, py + P[1] * Ls
        x2, y2 = px + P[2] * Ls, py + P[3] * Ls
        hist = [self.pos[self.seq[q]] for q in range(max(0, p - TRAIL), p)]
        acc = np.zeros((H, W, 3), np.float32)
        per = N // GROUPS
        for g in range(GROUPS):
            sl = slice(g * per, (g + 1) * per if g < GROUPS - 1 else N)
            im = Image.new("L", (W * ss, H * ss), 0)
            d = ImageDraw.Draw(im)
            # 끝점 궤적(잔상)
            for q in range(1, len(hist)):
                a, b = hist[q - 1], hist[q]
                v = int(18 + 70 * q / len(hist))
                ax, ay = px + a[2][sl] * Ls, py + a[3][sl] * Ls
                bx, by = px + b[2][sl] * Ls, py + b[3][sl] * Ls
                for i in range(len(ax)):
                    d.line((ax[i], ay[i], bx[i], by[i]), fill=v, width=3)
            xs1, ys1, xs2, ys2 = x1[sl], y1[sl], x2[sl], y2[sl]
            for i in range(len(xs1)):
                d.line((px, py, xs1[i], ys1[i], xs2[i], ys2[i]), fill=120, width=3)
            for i in range(len(xs2)):
                d.ellipse((xs2[i] - 5, ys2[i] - 5, xs2[i] + 5, ys2[i] + 5), fill=255)
            lay = np.asarray(im.reduce(ss), np.float32) / 255
            acc += lay[..., None] * self.colors[g]
        return acc

    @staticmethod
    def _fmt(deg: float) -> str:
        if deg < 0.001:
            return f"{deg:.7f}°"
        if deg < 1:
            return f"{deg:.4f}°"
        return f"{deg:.1f}°"

    def frames(self):
        bg = self._bg()
        for p in range(self.n_frames):
            t = p / FPS
            idx = self.seq[p]
            acc = self._layers(p)
            img = bg + 255 * (1 - np.exp(-acc * 1.25))
            rewinding = self.rew_start <= p < self.rew_end
            if rewinding:   # 되감기: 차갑게 식은 색 + 아주 옅은 주사선
                img = img * np.array([0.82, 0.92, 1.08], np.float32)
                img[(np.arange(H) + p * 3) % 6 < 1] *= 0.88
            fr = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")
            d = ImageDraw.Draw(fr)
            # 피벗
            d.ellipse((PIV[0] - 7, PIV[1] - 7, PIV[0] + 7, PIV[1] + 7), fill=(235, 235, 245))
            # 상단 타이틀
            k = ease_out(t / 0.6)
            col = tuple(int(255 * k) for _ in range(3))
            d.text((W / 2, 150 - 20 * (1 - k)), self.hook, font=_font(66, True), fill=col, anchor="mm")
            sub = "each released 0.0000001° apart"
            if self.n_fwd / FPS - 2.2 <= t and p < self.rew_start + 10:
                sub = "Can chaos be undone?"
            if rewinding:
                sub = "◀◀  REWIND"
            if p >= self.rew_end:
                sub = "Back to one."
            k2 = ease_out((t - 0.35) / 0.6)
            d.text((W / 2, 225), sub, font=_font(40), fill=tuple(int(c * k2) for c in (170, 175, 200)), anchor="mm")
            # 하단: 최대 각도 차이 (실제 계산값)
            diff = self.diff[idx]
            d.text((W / 2, 1585), "largest difference", font=_font(34), fill=(130, 135, 160), anchor="mm")
            chaos = self.timeline_chaos[p]
            vcol = tuple(int(a + (b - a) * chaos) for a, b in zip((235, 238, 250), (255, 120, 140)))
            d.text((W / 2, 1660), self._fmt(diff), font=_font(78, True), fill=vcol, anchor="mm")
            # 질서→혼돈 바
            x0, x1b, yb = 240, 840, 1760
            d.line((x0, yb, x1b, yb), fill=(55, 58, 80), width=4)
            xe = x0 + (x1b - x0) * chaos
            for i in range(GROUPS):
                a = x0 + (xe - x0) * i / GROUPS
                b = x0 + (xe - x0) * (i + 1) / GROUPS
                c = tuple(int(v * 255) for v in self.colors[i])
                d.line((a, yb, b, yb), fill=c, width=4)
            d.text((x0, yb + 36), "ORDER", font=_font(28), fill=(130, 135, 160), anchor="lm")
            d.text((x1b, yb + 36), "CHAOS", font=_font(28), fill=(130, 135, 160), anchor="rm")
            # 시간 코드
            tc = idx / FPS
            d.text((W - 70, 70), f"{tc:05.2f}s", font=_font(30), fill=(110, 115, 140), anchor="rm")
            yield fr
