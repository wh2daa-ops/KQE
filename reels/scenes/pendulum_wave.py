"""
진자 웨이브: 한 점에 매달린 길이가 다른 진자들. 주기가 조금씩 달라 물결·혼돈·대칭 무늬를
만들다가 마지막에 전부 다시 한 줄로 맞춰진다. 각 진자가 가운데를 지날 때 자기 음을 낸다.
(무한 반복 재생에 잘 어울림)
"""

from __future__ import annotations

import math

import numpy as np

from ..common import CX, FPS, Audio, Canvas, hook, hsv, lerp_color, note_freq, BG

PIVOT_Y = 430
HOLD = 1.0


class PendulumWave:
    melody_ok = False   # 진자마다 고유음이 핵심이라 멜로디로 바꾸지 않음
    name = "pendulum_wave"
    hashtags = ["#satisfying", "#pendulumwave", "#physics", "#oddlysatisfying", "#hypnotic",
                "#relaxing", "#asmr", "#fyp", "#reels", "#viral"]

    def __init__(self, seed: int):
        rng = np.random.default_rng(seed)
        self.n = int(rng.integers(16, 25))
        self.cycle = float(rng.choice([24.0, 26.0, 28.0]))     # 모두 다시 맞춰지는 시간
        n0 = int(rng.integers(14, 19))
        # 진자 k는 cycle 동안 (n0 + k)번 왕복 → cycle 시점에 정확히 정렬
        self.periods = [self.cycle / (n0 + k) for k in range(self.n)]
        T0 = self.periods[0]
        self.lengths = [1100 * (T / T0) ** 2 for T in self.periods]   # L ∝ T²
        self.amp = math.radians(24)
        self.hue0 = float(rng.uniform(0, 1))
        self.hook = "Wait for the end…"
        self.caption = "They all line up again at the end 😮‍💨 Sound on 🔊\nWatch it loop ♾️"

    def angle(self, k, t):
        return self.amp * math.cos(2 * math.pi * t / self.periods[k])

    def simulate(self) -> bool:
        self.audio = Audio()
        for k, T in enumerate(self.periods):
            # 가운데 통과 시점: cos = 0 → t = T/4 + m*T/2
            m = 0
            while True:
                t = T / 4 + m * T / 2
                if t > self.cycle:
                    break
                self.audio.add(t, "pluck", note_freq(k, 196.0), 0.16, pan=(k / self.n) * 1.2 - 0.6)
                m += 1
        self.audio.add(self.cycle, "chord", 261.6, 0.7)
        self.popups = [(self.cycle, CX, 1600, "PERFECT SYNC!", (255, 230, 120))]
        self.n_frames = int((self.cycle + HOLD) * FPS)
        return True

    def frames(self):
        for f in range(self.n_frames):
            t = min(f / FPS, self.cycle)
            cv = Canvas(tint=(22, 16, 46))
            for k in range(self.n):
                L = self.lengths[k]
                col = hsv(self.hue0 + k / self.n * 0.8, 0.75, 1.0)
                # 잔상
                for j, lag in enumerate((0.09, 0.06, 0.03)):
                    th = self.angle(k, max(0, t - lag))
                    x, y = CX + L * math.sin(th), PIVOT_Y + L * math.cos(th)
                    cv.circle(x, y, 13, fill=lerp_color(BG, col, 0.2 + 0.2 * j))
                th = self.angle(k, t)
                x, y = CX + L * math.sin(th), PIVOT_Y + L * math.cos(th)
                cv.d.line([(CX * 2, PIVOT_Y * 2), (x * 2, y * 2)], fill=lerp_color(BG, col, 0.35), width=2)
                cv.ball(x, y, 19, col, glow=True)
            cv.circle(CX, PIVOT_Y, 10, fill=(235, 235, 245))
            hook(cv, f / FPS, self.hook, y=300)
            remain = self.cycle - t
            if remain > 0:
                cv.text(CX, 1640, f"{remain:4.1f}", 56, fill=(190, 190, 210))
            yield cv.frame()
