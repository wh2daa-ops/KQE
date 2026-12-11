"""
구슬 경주: 8색 구슬이 핀 → 경사로 → 회전 막대 → 병목 깔때기 코스를 내려간다.
카메라가 선두를 따라가고, 상단에 실시간 순위가 표시된다. ("누가 1등?" 댓글 유도)
"""

from __future__ import annotations

import math

import numpy as np

from ..common import FPS, Audio, Canvas, ease_out, hook, lerp_color, note_freq, BG

SUB = 8
GRAV = 1150.0
R = 20.0
WALL_L, WALL_R = 40.0, 1040.0
FINISH_Y = 4720.0
FLOOR_Y = 4920.0
TAIL = 2.5

MARBLES = [
    ("RED", (255, 75, 85)), ("ORANGE", (255, 150, 50)), ("YELLOW", (255, 225, 70)),
    ("GREEN", (70, 220, 110)), ("CYAN", (60, 220, 235)), ("BLUE", (70, 130, 255)),
    ("PURPLE", (170, 100, 255)), ("PINK", (255, 110, 200)),
]


def _seg_hit(p, v, a, b, e, seg_vel=None):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    u = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
    qx, qy = ax + u * dx, ay + u * dy
    nx, ny = p[0] - qx, p[1] - qy
    d = math.hypot(nx, ny)
    if d >= R or d == 0:
        return False
    nx, ny = nx / d, ny / d
    p[0], p[1] = qx + nx * R, qy + ny * R
    sv = seg_vel(qx, qy) if seg_vel else (0.0, 0.0)
    rx, ry = v[0] - sv[0], v[1] - sv[1]
    vn = rx * nx + ry * ny
    if vn < 0:
        rx -= (1 + e) * vn * nx
        ry -= (1 + e) * vn * ny
        v[0], v[1] = rx + sv[0], ry + sv[1]
        return -vn
    return False


class MarbleRace:
    name = "marble_race"
    hashtags = ["#marblerace", "#satisfying", "#race", "#simulation", "#whowins",
                "#oddlysatisfying", "#asmr", "#fyp", "#reels", "#viral"]

    def __init__(self, seed: int):
        rng = np.random.default_rng(seed)
        self.rng = rng
        self.hook = "PICK ONE.\nWHO WINS?"
        self.caption = "Who finishes first? 🏁 Pick your marble in the comments 👇\nSound on 🔊"
        order = rng.permutation(8)
        self.start = [(200 + 97 * i + rng.uniform(-8, 8), 110 + rng.uniform(-10, 10)) for i in order]

        self.pegs = []
        for row, y in enumerate(range(350, 1100, 100)):
            off = 60 if row % 2 else 0
            for x in range(100 + off, 1000, 120):
                self.pegs.append((x + rng.uniform(-6, 6), y))
        for y in range(4220, 4570, 110):
            for x in range(130 + (y // 110 % 2) * 55, 980, 150):
                self.pegs.append((x + rng.uniform(-8, 8), y))

        self.segs = [((WALL_L, 0), (WALL_L, FLOOR_Y)), ((WALL_R, 0), (WALL_R, FLOOR_Y)),
                     ((WALL_L, FLOOR_Y), (WALL_R, FLOOR_Y))]
        for k, y in enumerate((1200, 1460, 1720, 1980, 2240, 2500)):
            if k % 2 == 0:
                self.segs.append(((WALL_L, y), (870, y + 190)))
            else:
                self.segs.append(((WALL_R, y), (210, y + 190)))
        self.segs += [((WALL_L, 3770), (480, 4080)), ((WALL_R, 3770), (600, 4080))]
        self.gate = ((WALL_L, 160), (WALL_R, 160))

        self.spinners = []
        for (cx, cy) in ((310, 2940), (770, 3170), (330, 3420), (760, 3620)):
            w = rng.uniform(2.0, 3.2) * rng.choice([-1, 1])
            self.spinners.append((cx, cy, 170.0, w, rng.uniform(0, math.pi)))

    def spinner_seg(self, s, t):
        cx, cy, hl, w, ph = s
        a = ph + w * t
        return (cx - math.cos(a) * hl, cy - math.sin(a) * hl), (cx + math.cos(a) * hl, cy + math.sin(a) * hl)

    def simulate(self, max_sec: float = 55.0) -> bool:
        dt = 1 / (FPS * SUB)
        P = [list(p) for p in self.start]
        V = [[self.rng.uniform(-30, 30), 0.0] for _ in P]
        finish = [None] * 8
        self.audio = Audio()
        self.popups = []
        prev_lead, last_pop = None, -9.0
        self.states = []
        self.ranks = []
        cam = 600.0
        f = 0
        done = None
        while True:
            t0 = f / FPS
            for s in range(SUB):
                t = t0 + s * dt
                spin = [self.spinner_seg(sp, t) for sp in self.spinners]
                for i, (p, v) in enumerate(zip(P, V)):
                    v[1] += GRAV * dt
                    p[0] += v[0] * dt
                    p[1] += v[1] * dt
                    if t < 1.2:
                        _seg_hit(p, v, *self.gate, 0.2)
                    for a, b in self.segs:
                        _seg_hit(p, v, a, b, 0.25)
                    for (a, b), sp in zip(spin, self.spinners):
                        cx, cy, _, w, _ = sp
                        hit = _seg_hit(p, v, a, b, 0.5, lambda qx, qy: (-w * (qy - cy), w * (qx - cx)))
                        if hit and hit > 150:
                            self.audio.add(t, "tick", 700.0, 0.35, min_gap=0.08, key=f"s{i}")
                    for (px, py) in self.pegs:
                        if abs(p[1] - py) > R + 10 or abs(p[0] - px) > R + 10:
                            continue
                        dx, dy = p[0] - px, p[1] - py
                        d = math.hypot(dx, dy)
                        if 0 < d < R + 10:
                            nx, ny = dx / d, dy / d
                            p[0], p[1] = px + nx * (R + 10), py + ny * (R + 10)
                            vn = v[0] * nx + v[1] * ny
                            if vn < 0:
                                v[0] -= 1.55 * vn * nx
                                v[1] -= 1.55 * vn * ny
                                if -vn > 120:
                                    self.audio.add(t, "pluck", note_freq(i + 4, 196.0), 0.3,
                                                   min_gap=0.09, key=f"p{i}", pan=p[0] / 540 - 1)
                    if finish[i] is None and p[1] > FINISH_Y:
                        finish[i] = t
                        place = sum(x is not None for x in finish)
                        if place == 2 and t - min(x for x in finish if x is not None) < 0.35:
                            self.popups.append((t, 540, 1000, "PHOTO FINISH!", (255, 230, 120)))
                        if place == 1:
                            self.audio.add(t, "win", 261.6, 0.9)
                        else:
                            self.audio.add(t, "chord", note_freq(place, 220.0), 0.35)
                # 구슬끼리 충돌
                for i in range(8):
                    for j in range(i + 1, 8):
                        dx, dy = P[j][0] - P[i][0], P[j][1] - P[i][1]
                        d = math.hypot(dx, dy)
                        if 0 < d < 2 * R:
                            nx, ny = dx / d, dy / d
                            push = (2 * R - d) / 2
                            P[i][0] -= nx * push; P[i][1] -= ny * push
                            P[j][0] += nx * push; P[j][1] += ny * push
                            rv = (V[j][0] - V[i][0]) * nx + (V[j][1] - V[i][1]) * ny
                            if rv < 0:
                                k = 0.9 * rv
                                V[i][0] += k * nx; V[i][1] += k * ny
                                V[j][0] -= k * nx; V[j][1] -= k * ny
                for v in V:
                    sp = math.hypot(*v)
                    if sp > 1800:
                        v[0] *= 1800 / sp; v[1] *= 1800 / sp
            # 순위: 완주자는 완주 시간 순, 나머지는 더 아래(y가 큰) 순
            order = sorted(range(8), key=lambda i: (0, finish[i]) if finish[i] is not None else (1, -P[i][1]))
            self.ranks.append(order)
            if prev_lead is not None and order[0] != prev_lead and t0 > 3.0 and t0 - last_pop > 1.0 \
                    and all(x is None for x in finish):
                self.popups.append((t0, 540, 420, "NEW LEADER!", MARBLES[order[0]][1]))
                last_pop = t0
            prev_lead = order[0]
            run = [P[i][1] for i in range(8) if finish[i] is None]
            target = max(run) if run else FINISH_Y
            cam += (min(max(target, 600.0), 4270.0) - cam) * 0.07
            self.states.append(([tuple(p) for p in P], cam, list(finish)))
            f += 1
            first = min((x for x in finish if x is not None), default=None)
            if done is None and (all(x is not None for x in finish)
                                 or (first is not None and t0 - first > 3.0)):
                done = f
            if done is not None and f - done > TAIL * FPS:
                break
            if f / FPS > max_sec:
                break
        self.finish = finish
        self.n_frames = f
        fin = sorted(x for x in finish if x is not None)
        if len(fin) < 2:
            return False
        leaders = [r[0] for r in self.ranks[int(2.5 * FPS):]]
        self.lead_changes = sum(1 for a, b in zip(leaders, leaders[1:]) if a != b)
        return 14 <= fin[0] <= 23 and fin[1] - fin[0] < 1.0 and self.lead_changes >= 3

    def frames(self):
        for f in range(self.n_frames):
            t = f / FPS
            P, cam, finish = self.states[f]
            off = 900 - cam
            cv = Canvas(tint=(22, 18, 44))
            top, bot = cam - 1000, cam + 1100
            line = (200, 200, 220)
            # 결승선 (체커)
            if top < FINISH_Y < bot:
                y = FINISH_Y + off
                for k in range(25):
                    for r in range(2):
                        c = (240, 240, 240) if (k + r) % 2 == 0 else (30, 30, 30)
                        x = WALL_L + k * 40
                        cv.rect(x, y + r * 20, x + 40, y + r * 20 + 20, fill=c)
            for a, b in self.segs:
                if max(a[1], b[1]) < top or min(a[1], b[1]) > bot:
                    continue
                cv.d.line([(a[0] * 2, (a[1] + off) * 2), (b[0] * 2, (b[1] + off) * 2)], fill=line, width=16)
            if t < 1.2:
                a, b = self.gate
                cv.d.line([(a[0] * 2, (a[1] + off) * 2), (b[0] * 2, (b[1] + off) * 2)],
                          fill=(255, 80, 80), width=10)
            for sp in self.spinners:
                if not (top < sp[1] < bot):
                    continue
                a, b = self.spinner_seg(sp, t)
                cv.d.line([(a[0] * 2, (a[1] + off) * 2), (b[0] * 2, (b[1] + off) * 2)],
                          fill=(255, 200, 80), width=18)
                cv.circle(sp[0], sp[1] + off, 12, fill=(255, 230, 150))
            for px, py in self.pegs:
                if top < py < bot:
                    cv.circle(px, py + off, 10, fill=(150, 150, 185))
            for i, (x, y) in enumerate(P):
                col = MARBLES[i][1]
                cv.ball(x, y + off, R, col, glow=True)
            # 상단 순위표
            order = self.ranks[f]
            cv.rect(0, 0, 1080, 320, fill=(10, 9, 20))
            cv.rect(60, 180, 1020, 300, fill=(26, 22, 50), radius=24)
            for k, i in enumerate(order):
                x = 120 + k * 120
                cv.ball(x, 225, 24, MARBLES[i][1])
                cv.text(x, 278, f"{k + 1}", 30, fill=(220, 220, 235))
            if t < 3.5:
                hook(cv, t, self.hook, y=380)
            nf = sum(x is not None for x in finish)
            if nf:
                w = min(order, key=lambda i: finish[i] if finish[i] is not None else 1e9)
                k = ease_out((t - finish[w]) / 0.5)
                name, col = MARBLES[w]
                cv.rect(0, 640, 1080, 860, fill=(10, 9, 20))
                cv.text(540, 725, f"{name} WINS!", 80 + 30 * k, fill=col, stroke=5)
                cv.text(540, 815, f"{finish[w]:.2f}s", 44, fill=(220, 220, 235))
            yield cv.frame()
