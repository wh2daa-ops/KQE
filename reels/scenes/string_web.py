"""
줄 거미줄 탈출: 원 안에서 튀는 공. 벽에 닿을 때마다 그 자리에서 공까지 줄이 하나씩 생기고,
공은 튈 때마다 조금씩 커진다. 회전하는 틈으로 빠져나가면 모든 줄이 한꺼번에 끊어진다.
"""

from __future__ import annotations

import math

import numpy as np

from ..common import (CX, CY, FPS, Audio, Canvas, BG, angle_diff, deg, ease_out, hook, hsv,
                      lerp_color, note_freq)

SUB = 8
GRAV = 1150.0
MAX_SPEED = 2200.0
TAIL = 2.6
R = 430.0
THICK = 10.0
MILESTONES = {10: "10 STRINGS!", 25: "25!", 40: "40 STRINGS!", 60: "INSANE!"}


class StringWeb:
    name = "string_web"
    hashtags = ["#satisfying", "#oddlysatisfying", "#physics", "#simulation", "#bouncingball",
                "#stringart", "#asmr", "#escape", "#fyp", "#viral"]

    def __init__(self, seed: int):
        rng = np.random.default_rng(seed)
        self.rng = rng
        self.gap = float(rng.uniform(40, 50))
        self.gap0 = float(rng.uniform(0, 360))
        self.gap_speed = float(rng.uniform(55, 85)) * (1 if rng.random() < 0.5 else -1)
        self.hue0 = float(rng.uniform(0, 1))
        self.open_t = 14.0          # 이 시간까지는 출구가 잠겨 있음
        self.r0 = 14.0
        self.grow = 0.42
        self.pos = np.array([rng.uniform(-60, 60), rng.uniform(-120, -40)])
        self.vel = np.array([rng.uniform(-900, 900), rng.uniform(-300, 100)])
        self.hook = "Every bounce adds a string"
        self.hook2 = "Can it still escape?"
        self.caption = ("Every bounce ties a new string to the ball 🕸️ Can it still escape?\n"
                        "Sound on 🔊 Watch till the end!")

    def gap_angle(self, t: float) -> float:
        return (self.gap0 + self.gap_speed * t) % 360

    def string_color(self, i: int):
        return hsv(self.hue0 + i * 0.037, 0.8, 1.0)

    # ------------------------------------------------------------ physics
    def simulate(self, max_sec: float = 30.0) -> bool:
        dt = 1 / (FPS * SUB)
        pos, vel = self.pos.copy(), self.vel.copy()
        r = self.r0
        self.audio = Audio()
        self.popups = []
        self.anchors: list[tuple[int, float]] = []    # (생긴 프레임, 각도 rad)
        self.states = []                              # (pos, r, 줄 개수)
        passing = False
        escape_frame = None
        f = 0
        self.popups.append((self.open_t, CX, CY - R - 90, "EXIT OPEN!", (120, 255, 160)))
        self.audio.add(self.open_t, "chord", 329.6, 0.5)
        while True:
            t0 = f / FPS
            for s in range(SUB):
                t = t0 + s * dt
                vel[1] += GRAV * dt
                pos += vel * dt
                if escape_frame is not None:
                    continue
                dist = math.hypot(*pos)
                Ri = R - THICK / 2
                if dist + r >= Ri and not passing:
                    a = deg(math.atan2(pos[1], pos[0]))
                    half = self.gap / 2 - math.degrees(math.asin(min(1.0, r / Ri))) * 1.1
                    if t >= self.open_t and half > 0 and abs(angle_diff(a, self.gap_angle(t))) < half:
                        passing = True
                    else:
                        n = pos / dist
                        vn = vel @ n
                        if vn > 0:
                            vel -= 2 * vn * n
                            vel += np.array([-n[1], n[0]]) * self.rng.normal(0, 30)
                            vel *= 1.012
                            sp = math.hypot(*vel)
                            if sp > MAX_SPEED:
                                vel *= MAX_SPEED / sp
                            self.anchors.append((f, math.atan2(n[1], n[0])))
                            k = len(self.anchors)
                            r = self.r0 + self.grow * k
                            self.audio.add(t, "pluck", note_freq(k % 15, 220.0), 0.55,
                                           min_gap=0.04, pan=pos[0] / R)
                            if k in MILESTONES:
                                self.audio.add(t, "chord", note_freq(k % 10, 220.0), 0.45)
                                self.popups.append((t, CX + pos[0], CY + pos[1] - 70, MILESTONES[k],
                                                    self.string_color(k)))
                        pos[:] = n * (Ri - r)
                if passing:
                    dist = math.hypot(*pos)
                    if dist - r > R + THICK / 2:
                        escape_frame = f
                        self.audio.add(t, "win", 261.6, 0.85)
                        self.popups.append((t, CX + pos[0], CY + pos[1] - 80, "FREE!", (255, 230, 90)))
                    elif dist + r < Ri - 2:
                        passing = False
            self.states.append((pos.copy(), r, len(self.anchors)))
            f += 1
            if escape_frame is not None and f - escape_frame > TAIL * FPS:
                break
            if f / FPS > max_sec:
                break
        self.escape_frame = escape_frame
        self.n_frames = f
        # 흥미 조건: 줄이 충분히 쌓인 뒤(긴장감) 30초 안에 탈출
        return escape_frame is not None and 17 <= escape_frame / FPS <= 26.0 and len(self.anchors) >= 28

    # ------------------------------------------------------------ render
    def frames(self):
        trail: list = []
        sparks_rng = np.random.default_rng(7)
        spark_dirs = sparks_rng.uniform(0, 2 * math.pi, (80, 6))
        spark_sp = sparks_rng.uniform(120, 420, (80, 6))
        for f in range(self.n_frames):
            t = f / FPS
            pos, r, n = self.states[f]
            bx, by = CX + pos[0], CY + pos[1]
            esc = self.escape_frame is not None and f >= self.escape_frame
            tint_k = min(1.0, n / 60)
            cv = Canvas(tint=lerp_color((18, 14, 46), self.string_color(n), 0.10 + 0.12 * tint_k))
            # 줄
            for i, (af, ang) in enumerate(self.anchors[:n]):
                ax, ay = CX + math.cos(ang) * R, CY + math.sin(ang) * R
                col = self.string_color(i + 1)
                if not esc:
                    age = (f - af) / FPS
                    k = ease_out(age / 0.12)
                    ex, ey = ax + (bx - ax) * k, ay + (by - ay) * k
                    w = 4.5 if i >= n - 1 and age < 0.3 else 2.6
                    cv.d.line((ax * 2, ay * 2, ex * 2, ey * 2), fill=lerp_color(col, BG, 0.15), width=int(w * 2))
                else:
                    # 끊어진 줄이 앵커 쪽으로 감겨 들어감 (순서대로 약간씩 지연)
                    sx, sy = self.states[self.escape_frame][0]
                    sx, sy = CX + sx, CY + sy
                    age = (f - self.escape_frame) / FPS - (i % 12) * 0.012
                    k = ease_out(max(0.0, age) / 0.45)
                    if k < 1:
                        ex, ey = sx + (ax - sx) * k, sy + (ay - sy) * k
                        cv.d.line((ax * 2, ay * 2, ex * 2, ey * 2), fill=col, width=5)
                    if 0 < age < 0.8:
                        for j in range(6):
                            a = spark_dirs[i % 80, j]
                            sp = spark_sp[i % 80, j]
                            px = ax + math.cos(a) * sp * age
                            py = ay + math.sin(a) * sp * age + 500 * age * age
                            cv.circle(px, py, max(1.5, 5 * (1 - age / 0.8)), fill=lerp_color(col, BG, age / 0.8))
            # 원 테두리 (틈 포함)
            g = self.gap_angle(t)
            ring_col = hsv(self.hue0 + t * 0.03, 0.55, 1.0)
            if not esc:
                cv.arc(CX, CY, R + 5, g + self.gap / 2, g - self.gap / 2 + 360, lerp_color(ring_col, BG, 0.65), THICK + 10)
                cv.arc(CX, CY, R, g + self.gap / 2, g - self.gap / 2 + 360, ring_col, THICK)
                # 잠긴 출구(게이트): 열리기 직전 깜빡이고, 열리면 사라짐
                gk = 1.0 if t < self.open_t - 1.5 else max(0.0, (self.open_t - t) / 1.5)
                if gk > 0:
                    blink = 0.5 + 0.5 * math.cos((t - self.open_t) * 18) if t > self.open_t - 1.5 else 1.0
                    cv.arc(CX, CY, R, g - self.gap / 2, g + self.gap / 2,
                           lerp_color(BG, (255, 70, 90), 0.85 * blink * max(gk, 0.3)), THICK)
                elif t < self.open_t + 0.6:
                    cv.arc(CX, CY, R + 6, g - self.gap / 2, g + self.gap / 2, (120, 255, 160), 4)
            else:
                age = (f - self.escape_frame) / FPS
                fade = max(0.0, 1 - age / 0.6)
                if fade > 0:
                    cv.arc(CX, CY, R + 40 * ease_out(age / 0.6), g + self.gap / 2, g - self.gap / 2 + 360,
                           lerp_color(ring_col, BG, 1 - fade), THICK)
            # 앵커 점
            if not esc:
                for i, (af, ang) in enumerate(self.anchors[:n]):
                    cv.circle(CX + math.cos(ang) * R, CY + math.sin(ang) * R, 6, fill=(255, 255, 255))
            # 꼬리 + 공
            trail.append((bx, by))
            trail = trail[-22:]
            bc = self.string_color(n)
            for k, (tx, ty) in enumerate(trail[:-1]):
                kk = (k + 1) / len(trail)
                cv.circle(tx, ty, r * (0.3 + 0.6 * kk), fill=lerp_color(BG, bc, kk * 0.75))
            cv.ball(bx, by, r, lerp_color(bc, (255, 255, 255), 0.45), glow=True)
            # UI
            hook(cv, t, self.hook, y=300, size=58)
            hook(cv, t - 0.35, self.hook2, y=380, size=50)
            if not esc:
                last = self.anchors[n - 1][0] if n else -999
                bump = 1 + 0.3 * (1 - ease_out((f - last) / (0.2 * FPS)))
                cv.text(CX, 1530, str(n), 120 * bump, fill=self.string_color(n), stroke=4)
                cv.text(CX, 1615, "strings", 42, fill=(185, 185, 205))
                if t < self.open_t:
                    cv.text(CX, 1700, f"exit opens in {math.ceil(self.open_t - t)}", 38, fill=(255, 110, 120))
            else:
                k = ease_out((f - self.escape_frame) / (0.5 * FPS))
                cv.text(CX, 1530, "ESCAPED!", 90 + 40 * k, fill=hsv(t * 0.6), stroke=5)
                cv.text(CX, 1635, f"{n} strings · {getattr(self, 'T', lambda x: x)(self.escape_frame / FPS):.1f}s", 44, fill=(205, 205, 225))
            yield cv.frame()
