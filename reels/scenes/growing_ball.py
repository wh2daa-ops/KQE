"""
커지는 공: 원 안에서 튈 때마다 공이 조금씩 커지고 음이 한 칸씩 올라간다.
원을 꽉 채우는 순간 터진다.
"""

from __future__ import annotations

import math

import numpy as np

from ..common import CX, CY, FPS, Audio, Canvas, ease_out, hook, hsv, lerp_color, note_freq, BG

SUB = 8
GRAV = 1300.0
TAIL = 2.2


class GrowingBall:
    name = "growing_ball"
    hashtags = ["#satisfying", "#oddlysatisfying", "#bouncingball", "#physics", "#asmr",
                "#simulation", "#relaxing", "#fyp", "#reels", "#viral"]

    def __init__(self, seed: int):
        self.rng = np.random.default_rng(seed)
        self.R = 440.0
        self.r0 = 26.0
        self.grow = float(self.rng.uniform(1.06, 1.075))
        self.hue0 = float(self.rng.uniform(0, 1))
        self.hook = "Every bounce makes it BIGGER"
        self.caption = ("Every bounce makes it bigger… wait for the end 😳\n"
                        "Sound on 🔊")

    def simulate(self, max_sec: float = 58.0) -> bool:
        dt = 1 / (FPS * SUB)
        pos = np.array([self.rng.uniform(-60, 60), self.rng.uniform(-200, -100)])
        vel = np.array([self.rng.uniform(-500, 500), 0.0])
        r = self.r0
        bounces = 0
        self.audio = Audio()
        self.popups = []
        marks = [(0.25, "25%!"), (0.5, "HALF WAY!"), (0.75, "75%!"), (0.9, "ALMOST!")]
        self.states = []
        pop = None
        f = 0
        while True:
            t0 = f / FPS
            if pop is None:
                for s in range(SUB):
                    t = t0 + s * dt
                    vel[1] += GRAV * dt
                    pos += vel * dt
                    dist = math.hypot(*pos)
                    if dist + r >= self.R:
                        n = pos / dist
                        vn = vel @ n
                        if vn > 0:
                            vel -= 2 * vn * n
                            tang = np.array([-n[1], n[0]])
                            vel += tang * self.rng.normal(0, 40)
                            # 공간이 좁아질수록 에너지 유지가 어려우므로 살짝 보정
                            sp = math.hypot(*vel)
                            vel *= max(1.0, 700 / max(sp, 1))
                            bounces += 1
                            r = min(self.R, r * self.grow)
                            while marks and (r / self.R) ** 2 >= marks[0][0]:
                                self.popups.append((t, CX + pos[0], CY + pos[1] - r - 30, marks[0][1],
                                                    hsv(self.hue0 + bounces * 0.037, 0.6, 1.0)))
                                marks.pop(0)
                            self.audio.add(t, "pluck", note_freq(min(bounces, 24), 130.8), 0.6,
                                           min_gap=0.03, pan=pos[0] / 440)
                            if r >= self.R - 6:
                                pop = f
                                self.audio.add(t, "pop", 90.0, 1.0)
                                self.audio.add(t + 0.15, "win", 261.6, 0.8)
                                break
                        pos[:] = n * (self.R - r)
            self.states.append((pos.copy(), r, bounces))
            f += 1
            if pop is not None and f - pop > TAIL * FPS:
                break
            if f / FPS > max_sec:
                break
        self.pop = pop
        self.n_frames = f
        self.bounces = bounces
        return pop is not None and 15 <= pop / FPS <= 27

    def frames(self):
        for f in range(self.n_frames):
            t = f / FPS
            pos, r, b = self.states[f]
            col = hsv(self.hue0 + b * 0.037, 0.8, 1.0)
            cv = Canvas(tint=lerp_color((18, 14, 40), col, 0.15))
            fill_ratio = (r / self.R) ** 2
            cv.circle(CX, CY, self.R + 10, outline=(235, 235, 245), width=6)
            if self.pop is None or f < self.pop:
                bx, by = CX + pos[0], CY + pos[1]
                cv.ball(bx, by, r, col, glow=True)
                if r > 60:
                    cv.text(bx, by, str(b), min(r * 0.9, 200), fill=(15, 15, 25))
                cv.text(CX, 1530, f"{fill_ratio * 100:.0f}%", 110, fill=col, stroke=4)
                cv.text(CX, 1615, "filled", 40, fill=(180, 180, 200))
            else:
                age = (f - self.pop) / FPS
                rr = np.random.default_rng(7)
                for _ in range(90):
                    a = rr.uniform(0, 2 * math.pi)
                    sp = rr.uniform(200, 1100)
                    d = self.R * 0.6 * rr.uniform(0, 1) + sp * age
                    x, y = CX + math.cos(a) * d, CY + math.sin(a) * d + 600 * age * age
                    pc = hsv(self.hue0 + rr.uniform(0, 1), 0.8, 1.0)
                    cv.circle(x, y, max(2, 16 * (1 - age / TAIL)), fill=lerp_color(pc, BG, age / TAIL))
                k = ease_out(age / 0.4)
                cv.text(CX, 1530, "POP!", 90 + 60 * k, fill=hsv(t * 0.7), stroke=5)
                cv.text(CX, 1635, f"{self.bounces} bounces", 44, fill=(210, 210, 225))
            hook(cv, t, self.hook, size=58)
            yield cv.frame()
