"""
색깔 땅따먹기: 4개 팀의 공이 상대 타일을 자기 색으로 바꾸며 튕긴다.
제한 시간이 끝났을 때 가장 넓은 땅을 가진 색이 승리. ("누가 이길까?" 댓글 유도)
"""

from __future__ import annotations

import math

import numpy as np

from ..common import CX, FPS, Audio, Canvas, ease_out, hook, lerp_color, note_freq, BG

SUB = 6
GRID = 30
ARENA = 960
TILE = ARENA / GRID
X0, Y0 = CX - ARENA / 2, 470

TEAMS = [
    ("RED", (255, 90, 105), (190, 35, 55)),
    ("BLUE", (90, 170, 255), (30, 85, 200)),
    ("GREEN", (90, 235, 140), (25, 145, 70)),
    ("YELLOW", (255, 220, 90), (205, 145, 15)),
]


class ColorBattle:
    name = "color_battle"
    hashtags = ["#satisfying", "#colorbattle", "#whichwins", "#simulation", "#oddlysatisfying",
                "#marblerace", "#asmr", "#fyp", "#reels", "#viral"]

    def __init__(self, seed: int):
        self.rng = np.random.default_rng(seed)
        self.duration = 16.0
        self.hook = "PICK A COLOR\nBEFORE IT STARTS"
        self.caption = ("Which color wins? 🔴🔵🟢🟡\n"
                        "Pick one in the comments BEFORE the end 👇 Sound on 🔊")
        g = np.zeros((GRID, GRID), np.int8)
        h = GRID // 2
        g[:h, :h], g[:h, h:], g[h:, :h], g[h:, h:] = 0, 1, 2, 3
        self.grid0 = g
        starts = [(0.25, 0.25), (0.75, 0.25), (0.25, 0.75), (0.75, 0.75)]
        self.balls = []
        for k, (sx, sy) in enumerate(starts):
            a = self.rng.uniform(0, 2 * math.pi)
            self.balls.append([sx * ARENA, sy * ARENA, math.cos(a), math.sin(a)])
        self.speed0 = 900.0
        self.r = 17.0

    def _tile(self, x, y):
        i, j = int(y // TILE), int(x // TILE)
        if 0 <= i < GRID and 0 <= j < GRID:
            return i, j
        return None

    def simulate(self) -> bool:
        dt = 1 / (FPS * SUB)
        g = self.grid0.copy()
        balls = [b[:] for b in self.balls]
        self.audio = Audio()
        self.popups = []
        leader, last_pop = None, -9.0
        self.grids, self.pos, self.shares = [], [], []
        n_frames = int(self.duration * FPS)
        flips = 0
        for f in range(n_frames):
            t = f / FPS
            speed = self.speed0 * (1 + 0.5 * t / self.duration)   # 갈수록 빨라짐
            for _ in range(SUB):
                for k, b in enumerate(balls):
                    x, y, vx, vy = b
                    x += vx * speed * dt
                    y += vy * speed * dt
                    # 벽
                    if x < self.r:
                        x, vx = self.r, abs(vx)
                    if x > ARENA - self.r:
                        x, vx = ARENA - self.r, -abs(vx)
                    if y < self.r:
                        y, vy = self.r, abs(vy)
                    if y > ARENA - self.r:
                        y, vy = ARENA - self.r, -abs(vy)
                    # 상대 타일 충돌 (원 둘레 8점)
                    for ang in range(0, 360, 45):
                        a = math.radians(ang)
                        px, py = x + math.cos(a) * self.r, y + math.sin(a) * self.r
                        ij = self._tile(px, py)
                        if ij is None or g[ij] == k:
                            continue
                        g[ij] = k
                        flips += 1
                        if abs(math.cos(a)) > abs(math.sin(a)):
                            vx = -vx
                        else:
                            vy = -vy
                        self.audio.add(t, "pluck", note_freq(int(self.rng.integers(0, 10)) + 3 * k % 5, 220.0),
                                       0.22, min_gap=0.07, key=f"team{k}", pan=(x / ARENA) * 2 - 1)
                        break
                    # 각도 고정 루프 방지용 미세 회전
                    a = math.atan2(vy, vx) + self.rng.normal(0, 0.004)
                    if abs(math.cos(a)) < 0.15 or abs(math.sin(a)) < 0.15:
                        a += 0.03
                    vx, vy = math.cos(a), math.sin(a)
                    b[:] = [x, y, vx, vy]
            counts = np.bincount(g.ravel(), minlength=4)
            self.grids.append(g.copy())
            self.pos.append([(b[0], b[1]) for b in balls])
            self.shares.append(counts / counts.sum())
            lead = int(np.argmax(counts))
            if leader is not None and lead != leader and t > 2.5 and t - last_pop > 1.2 and t < self.duration - 0.5:
                self.popups.append((t, CX, Y0 + ARENA / 2, f"{TEAMS[lead][0]} LEADS!", TEAMS[lead][1]))
                last_pop = t
            leader = lead
            # 마지막 5초 카운트다운
            if t >= self.duration - 5 and f % FPS == 0:
                self.audio.add(t, "tick", 1200.0, 0.5)
        self.final = self.shares[-1]
        self.winner = int(np.argmax(self.final))
        self.tail = int(2.5 * FPS)
        self.n_frames = n_frames + self.tail
        self.audio.add(self.duration, "win", 261.6, 0.9)
        leaders = [int(np.argmax(s)) for s in self.shares[FPS * 3:]]
        changes = sum(1 for a, b in zip(leaders, leaders[1:]) if a != b)
        top2 = sorted(self.final)[-2:]
        self.lead_changes = changes
        # 흥미 조건: 선두가 자주 바뀌고, 막판까지 박빙
        return changes >= 4 and 2 / GRID**2 <= (top2[1] - top2[0]) < 0.05

    def frames(self):
        n_main = len(self.grids)
        for f in range(self.n_frames):
            ff = min(f, n_main - 1)
            t = f / FPS
            over = f >= n_main
            g = self.grids[ff]
            cv = Canvas(tint=(24, 20, 44))
            # 타일
            pal = np.array([c[2] for c in TEAMS], np.uint8)
            if over:
                k = ease_out((f - n_main) / (0.8 * FPS))
                dim = np.array([lerp_color(c[2], BG, 0 if i == self.winner else 0.75 * k)
                                for i, c in enumerate(TEAMS)], np.uint8)
                pal = dim
            tile_px = int(TILE)
            arr = pal[g].repeat(tile_px, 0).repeat(tile_px, 1)
            cv.paste_array(arr, X0, Y0)
            # 공
            for k, (x, y) in enumerate(self.pos[ff]):
                col = TEAMS[k][1]
                cv.circle(X0 + x, Y0 + y, self.r + 7, fill=(12, 12, 20))
                cv.circle(X0 + x, Y0 + y, self.r + 4, fill=(255, 255, 255))
                cv.ball(X0 + x, Y0 + y, self.r, lerp_color(col, (255, 255, 255), 0.25))
            cv.rect(X0 - 4, Y0 - 4, X0 + ARENA + 4, Y0 + ARENA + 4, outline=(230, 230, 240), width=3,
                    radius=6)
            # 점유율 바
            s = self.shares[ff]
            bx, by, bw, bh = X0, 380, ARENA, 46
            x = bx
            for k in range(4):
                w = bw * s[k]
                cv.rect(x, by, x + w, by + bh, fill=TEAMS[k][1])
                if s[k] > 0.08:
                    cv.text(x + w / 2, by + bh / 2, f"{s[k] * 100:.0f}%", 28, fill=(10, 10, 15))
                x += w
            hook(cv, t, self.hook, y=215, size=88)
            # 타이머 / 결과
            remain = max(0.0, self.duration - t)
            if not over:
                urgent = remain <= 5
                col = (255, 80, 80) if urgent else (235, 235, 245)
                size = 92 + (14 * (1 - (t % 1)) if urgent else 0)
                cv.text(CX, 1530, f"0:{math.ceil(remain):02d}", size, fill=col, stroke=4)
            else:
                k = ease_out((f - n_main) / (0.5 * FPS))
                name, col, _ = TEAMS[self.winner]
                cv.text(CX, 1530, f"{name} WINS!", 80 + 40 * k, fill=col, stroke=5)
                cv.text(CX, 1635, f"{self.final[self.winner] * 100:.1f}% of the board",
                        42, fill=(210, 210, 225))
            yield cv.frame()
