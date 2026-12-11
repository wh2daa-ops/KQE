"""
링 탈출: 회전하는 고리들 안에 갇힌 공. 틈으로 빠져나갈 때마다 고리가 부서진다.
공이 튈 때마다 펜타토닉 음이 올라가고, 고리가 깨지면 화음이 울린다.
"""

from __future__ import annotations

import math

import numpy as np

from ..common import (CX, CY, FPS, Audio, Canvas, angle_diff, deg, ease_back, ease_out, hook, hsv,
                      lerp_color, note_freq, BG)

SUB = 8                 # 프레임당 물리 서브스텝
GRAV = 1100.0
MAX_SPEED = 2300.0
TAIL = 2.2              # 탈출 후 여운(초)


class RingEscape:
    name = "ring_escape"
    hashtags = ["#satisfying", "#oddlysatisfying", "#physics", "#simulation",
                "#asmr", "#bouncingball", "#escape", "#fyp", "#reels", "#viral"]

    def __init__(self, seed: int):
        rng = np.random.default_rng(seed)
        self.rng = rng
        self.n_rings = int(rng.integers(10, 14))
        self.r_in, self.r_out = 95.0, 450.0
        self.radii = np.linspace(self.r_in, self.r_out, self.n_rings)
        self.thick = 9.0
        self.gap = float(rng.uniform(42, 56))                 # 틈 각도
        self.phase0 = rng.uniform(0, 360, self.n_rings)
        sp = rng.uniform(80, 150, self.n_rings)
        self.speed = sp * np.where(np.arange(self.n_rings) % 2 == 0, 1, -1)
        self.hue0 = float(rng.uniform(0, 1))
        self.ball_r = 15.0
        self.pos = np.array([rng.uniform(-30, 30), rng.uniform(-40, 0)])
        self.vel = np.array([rng.uniform(-420, 420), rng.uniform(-200, 100)])
        self.hook = f"{self.n_rings} RINGS.\nCAN IT ESCAPE?"
        self.caption = (f"Can the ball escape all {self.n_rings} rings? 🔴➡️⭕\n"
                        "Sound on 🔊 Watch till the end!")

    def gap_angle(self, i: int, t: float) -> float:
        return (self.phase0[i] + self.speed[i] * t) % 360

    def ring_color(self, i: int):
        return hsv(self.hue0 + i / self.n_rings * 0.85, 0.75, 1.0)

    # ------------------------------------------------------------ physics
    def simulate(self, max_sec: float = 58.0) -> bool:
        dt = 1 / (FPS * SUB)
        alive = self.n_rings
        inner = 0                     # 가장 안쪽 살아있는 고리
        passing = False
        self.audio = Audio()
        self.popups = []
        words = ["NICE!", "WOW!", "GREAT!", "PERFECT!", "INSANE!", "CLEAN!"]
        self.states = []              # 프레임별 (pos, inner, trail 위치)
        self.breaks = []              # (frame, ring index, gap angle)
        bounces = 0
        escape_frame = None
        pos, vel = self.pos.copy(), self.vel.copy()
        f = 0
        while True:
            t0 = f / FPS
            for s in range(SUB):
                t = t0 + s * dt
                vel[1] += GRAV * dt
                pos += vel * dt
                if inner >= self.n_rings:
                    continue
                R = self.radii[inner] - self.thick / 2
                dist = math.hypot(*pos)
                if dist + self.ball_r >= R and not passing:
                    a = deg(math.atan2(pos[1], pos[0]))
                    half = self.gap / 2 - math.degrees(math.asin(min(1, self.ball_r / R))) * 0.6
                    if abs(angle_diff(a, self.gap_angle(inner, t))) < half:
                        passing = True
                    else:
                        n = pos / dist
                        vn = vel @ n
                        if vn > 0:
                            vel -= 2 * vn * n
                            # 접선 방향으로 약간의 변화 + 미세 가속 (단조로움 방지)
                            tang = np.array([-n[1], n[0]])
                            vel += tang * self.rng.normal(0, 25)
                            vel *= 1.012
                            sp = math.hypot(*vel)
                            if sp > MAX_SPEED:
                                vel *= MAX_SPEED / sp
                            bounces += 1
                            pitch = (inner * 2 + bounces % 6)
                            self.audio.add(t, "pluck", note_freq(pitch % 20, 196.0),
                                           0.55, min_gap=0.05, pan=pos[0] / 450)
                        pos[:] = n * (R - self.ball_r)
                if passing:
                    dist = math.hypot(*pos)
                    if dist - self.ball_r > self.radii[inner] + self.thick / 2:
                        self.breaks.append((f, inner, self.gap_angle(inner, t)))
                        left = self.n_rings - inner - 1
                        if left > 0:
                            txt = "LAST ONE!" if left == 1 else "ALMOST!" if left == 2 else words[inner % len(words)]
                            self.popups.append((t, CX + pos[0], CY + pos[1] - 50, txt, self.ring_color(inner)))
                        self.audio.add(t, "chord", note_freq(inner * 2 % 15, 220.0), 0.6)
                        inner += 1
                        passing = False
                        if inner >= self.n_rings:
                            escape_frame = f
                            self.audio.add(t + 0.05, "win", 261.6, 0.8)
                    elif dist + self.ball_r < self.radii[inner] - self.thick / 2 - 2:
                        passing = False   # 틈에 닿았다가 다시 안으로 튕김
            self.states.append((pos.copy(), inner))
            f += 1
            if escape_frame is not None and f - escape_frame > TAIL * FPS:
                break
            if f / FPS > max_sec:
                break
        self.escape_frame = escape_frame
        self.n_frames = f
        self.bounces = bounces
        dur = f / FPS
        # 흥미 조건: 시간 안에 탈출, 너무 빠르지 않게
        return escape_frame is not None and 13 <= escape_frame / FPS <= 26.5

    # ------------------------------------------------------------ render
    def _particles(self, cv: Canvas, f: int):
        for bf, i, ga in self.breaks:
            age = (f - bf) / FPS
            if age < 0 or age > 1.4:
                continue
            rr = np.random.default_rng(i * 977 + 13)
            R = self.radii[i]
            col = self.ring_color(i)
            for _ in range(46):
                a = math.radians(rr.uniform(0, 360))
                sp = rr.uniform(150, 650)
                x = CX + math.cos(a) * R + math.cos(a) * sp * age
                y = CY + math.sin(a) * R + math.sin(a) * sp * age + 0.5 * 900 * age * age
                k = age / 1.4
                cv.circle(x, y, max(1.5, 7 * (1 - k)), fill=lerp_color(col, BG, k))

    def frames(self):
        trail: list = []
        for f in range(self.n_frames):
            t = f / FPS
            pos, inner = self.states[f]
            cv = Canvas(tint=lerp_color((20, 14, 50), self.ring_color(max(0, inner - 1)), 0.18))
            # 고리
            for i in range(inner, self.n_rings):
                g = self.gap_angle(i, t)
                col = self.ring_color(i)
                if i == inner:   # 현재 고리는 밝게 강조
                    cv.arc(CX, CY, self.radii[i] + 4, g + self.gap / 2, g - self.gap / 2 + 360,
                           lerp_color(col, BG, 0.6), self.thick + 8)
                cv.arc(CX, CY, self.radii[i], g + self.gap / 2, g - self.gap / 2 + 360, col, self.thick)
            self._particles(cv, f)
            # 꼬리 + 공
            bx, by = CX + pos[0], CY + pos[1]
            trail.append((bx, by))
            trail = trail[-26:]
            bcol = (255, 255, 255)
            for k, (tx, ty) in enumerate(trail[:-1]):
                kk = (k + 1) / len(trail)
                cv.circle(tx, ty, self.ball_r * (0.35 + 0.6 * kk),
                          fill=lerp_color(BG, self.ring_color(min(inner, self.n_rings - 1)), kk * 0.8))
            cv.ball(bx, by, self.ball_r + 2,
                    lerp_color(self.ring_color(min(inner, self.n_rings - 1)), bcol, 0.55), glow=True)
            # UI
            left = self.n_rings - inner
            hook(cv, t, self.hook)
            if self.escape_frame is None or f < self.escape_frame:
                last = max([bf for bf, *_ in self.breaks if bf <= f], default=-999)
                bump = 1 + 0.35 * (1 - ease_out((f - last) / (0.25 * FPS)))
                cv.text(CX, 1520, str(left), 120 * bump, fill=self.ring_color(inner), stroke=4)
                cv.text(CX, 1600, "rings left", 40, fill=(180, 180, 200))
            else:
                k = ease_out((f - self.escape_frame) / (0.5 * FPS))
                size = 90 + 40 * k
                cv.text(CX, 1530, "ESCAPED!", size, fill=hsv(t * 0.6), stroke=5)
                cv.text(CX, 1630, f"{getattr(self, 'T', lambda x: x)(self.escape_frame / FPS):.1f}s · {self.bounces} bounces",
                        42, fill=(200, 200, 220))
            yield cv.frame()
