"""
공 증식: 회전하는 틈이 있는 원. 공 하나가 틈으로 빠져나갈 때마다 가운데에서 공 2개가 새로 생긴다.
원 안의 공이 목표 수에 도달하면 원이 터진다.
"""

from __future__ import annotations

import math

import numpy as np

from ..common import CX, CY, FPS, Audio, Canvas, angle_diff, deg, ease_out, hook, hsv, lerp_color, note_freq, BG

SUB = 4
GRAV = 1000.0
TAIL = 2.2


class BallMultiply:
    name = "ball_multiply"
    hashtags = ["#satisfying", "#oddlysatisfying", "#simulation", "#physics", "#bouncingballs",
                "#asmr", "#chaos", "#fyp", "#reels", "#viral"]

    def __init__(self, seed: int):
        self.rng = np.random.default_rng(seed)
        self.R = 430.0
        self.r = 11.0
        self.gap = float(self.rng.uniform(58, 72))
        self.rot = float(self.rng.uniform(70, 110)) * self.rng.choice([-1, 1])
        self.phase = float(self.rng.uniform(0, 360))
        self.target = int(self.rng.choice([100, 128, 150]))
        self.hue0 = float(self.rng.uniform(0, 1))
        self.hook = "1 ESCAPES\n= 2 MORE"
        self.caption = (f"Every ball that escapes spawns 2 more… can it reach {self.target}? 🤯\n"
                        "Sound on 🔊")

    def gap_angle(self, t):
        return (self.phase + self.rot * t) % 360

    def _spawn(self, idx):
        a = self.rng.uniform(0, 2 * math.pi)
        sp = self.rng.uniform(500, 900)
        return [0.0, -40.0, math.cos(a) * sp, math.sin(a) * sp - 200, idx]

    def simulate(self, max_sec: float = 55.0) -> bool:
        dt = 1 / (FPS * SUB)
        inside = [self._spawn(0)]
        falling = []       # 빠져나간 공 (화면 밖으로 떨어짐)
        made = 1
        self.audio = Audio()
        self.popups = []
        last_pop = -9.0
        self.states = []
        burst = None
        f = 0
        while True:
            t0 = f / FPS
            if burst is None:
                for s in range(SUB):
                    t = t0 + s * dt
                    g = self.gap_angle(t)
                    keep = []
                    for b in inside:
                        b[3] += GRAV * dt
                        b[0] += b[2] * dt
                        b[1] += b[3] * dt
                        d = math.hypot(b[0], b[1])
                        if d + self.r >= self.R:
                            a = deg(math.atan2(b[1], b[0]))
                            if abs(angle_diff(a, g)) < self.gap / 2 - 2:
                                if d - self.r > self.R + 6:
                                    falling.append([b[0], b[1], b[2], b[3], b[4], t])
                                    for _ in range(2):
                                        keep.append(self._spawn(made))
                                        made += 1
                                    if t - last_pop > 0.12:
                                        last_pop = t
                                        self.popups.append((t, CX + b[0] * 1.05, CY + b[1] * 1.05, "+2",
                                                            hsv(self.hue0 + b[4] * 0.013, 0.5, 1.0)))
                                    self.audio.add(t, "pluck", note_freq(min(made // 5, 22), 196.0),
                                                   0.5, min_gap=0.05, key="esc", pan=b[0] / 430)
                                    continue
                            else:
                                nx, ny = b[0] / d, b[1] / d
                                vn = b[2] * nx + b[3] * ny
                                if vn > 0:
                                    b[2] -= 2 * vn * nx
                                    b[3] -= 2 * vn * ny
                                    self.audio.add(t, "tick", 900 + 60 * (b[4] % 8), 0.12, min_gap=0.035,
                                                   key="bounce")
                                b[0], b[1] = nx * (self.R - self.r), ny * (self.R - self.r)
                        keep.append(b)
                    inside = keep
                    if len(inside) >= self.target and burst is None:
                        burst = f
                        self.audio.add(t, "pop", 80.0, 1.0)
                        self.audio.add(t + 0.1, "win", 261.6, 0.9)
                        # 터지는 순간 모든 공을 바깥으로 날림
                        for b in inside:
                            d = math.hypot(b[0], b[1]) or 1
                            b[2] += b[0] / d * 900
                            b[3] += b[1] / d * 900 - 300
                        falling += [[*b, t] for b in inside]
                        inside = []
                        break
            else:
                pass
            # 떨어지는 공 이동 (프레임 단위)
            for b in falling:
                b[3] += GRAV / FPS
                b[0] += b[2] / FPS
                b[1] += b[3] / FPS
            falling = [b for b in falling if b[1] < 1100 and abs(b[0]) < 700]
            self.states.append(([(b[0], b[1], b[4]) for b in inside],
                                [(b[0], b[1], b[4]) for b in falling], len(inside)))
            f += 1
            if burst is not None and f - burst > TAIL * FPS:
                break
            if f / FPS > max_sec:
                break
        self.burst = burst
        self.n_frames = f
        return (burst is not None and 14 <= burst / FPS <= 27
                and self.states[4 * FPS][2] >= 3)   # 첫 5초 안에 증식이 시작돼야 함

    def frames(self):
        for f in range(self.n_frames):
            t = f / FPS
            inside, falling, n = self.states[f]
            cv = Canvas(tint=lerp_color((20, 14, 44), hsv(self.hue0 + n / 300), 0.12))
            if self.burst is None or f < self.burst:
                g = self.gap_angle(t)
                cv.arc(CX, CY, self.R + 7, g + self.gap / 2, g - self.gap / 2 + 360, (240, 240, 250), 8)
            for x, y, i in falling:
                cv.circle(CX + x, CY + y, self.r, fill=lerp_color(hsv(self.hue0 + i * 0.013), BG, 0.35))
            for x, y, i in inside:
                cv.ball(CX + x, CY + y, self.r + 1, hsv(self.hue0 + i * 0.013))
            hook(cv, t, self.hook)
            if self.burst is None or f < self.burst:
                k = n / self.target
                cv.text(CX, 1530, f"{n}", 120, fill=hsv(self.hue0 + n / 300), stroke=4)
                cv.text(CX, 1615, f"/ {self.target} balls", 40, fill=(180, 180, 200))
                cv.rect(CX - 300, 1660, CX + 300, 1674, fill=(50, 50, 70), radius=7)
                cv.rect(CX - 300, 1660, CX - 300 + 600 * k, 1674, fill=hsv(self.hue0 + n / 300), radius=7)
            else:
                k = ease_out((f - self.burst) / (0.5 * FPS))
                cv.text(CX, 1530, f"{self.target}!", 100 + 50 * k, fill=hsv(t * 0.7), stroke=5)
                cv.text(CX, 1635, f"in {getattr(self, 'T', lambda x: x)(self.burst / FPS):.1f} seconds", 44, fill=(210, 210, 225))
            yield cv.frame()
