"""
노 히트 보스전: 목숨 1개인 비행선이 적 웨이브를 뚫고 파워업을 먹은 뒤, 탄막을 쏘는 보스를
한 대도 안 맞고 격파한다 (종스크롤 슈팅 장르, 디자인·그래픽은 전부 자작 네온 도형).
비행선은 회피 AI가 조종: 0.4초 앞까지 총알 궤적을 내다보고 가장 안전한 방향을 고른다.
"""

from __future__ import annotations

import math

import numpy as np

from ..common import (CX, FPS, SR, W, H, Audio, Canvas, BG, _reverb, _voice, ease_back, ease_out, font,
                      hsv, lerp_color)
from ..music import build_track

SUB = 2
DT = 1 / (FPS * SUB)
P_SPEED = 860.0
P_HIT = 9.0
GRAZE_R = 46.0
MARGIN = 40.0
X_MIN, X_MAX, Y_MIN, Y_MAX = 60, W - 60, 760, 1760

CYAN = (60, 230, 255)
PINK = (255, 70, 150)
ORANGE = (255, 150, 40)
YELLOW = (255, 225, 70)
VIOLET = (175, 110, 255)
GREEN = (90, 255, 140)


# ---------------------------------------------------------------- audio
class GameAudio(Audio):
    """EDM 트랙(보스 전투 시작에 드롭) + 효과음. postprocess용 climax는 보스 격파 순간."""

    def __init__(self):
        super().__init__()
        self.drop_t = 15.0
        self.boss_kill = None

    def render(self, duration, melody=None, music=True):
        n = int(duration * SR) + 3 * SR
        L = np.zeros(n, np.float32)
        R = np.zeros(n, np.float32)
        rng = np.random.default_rng(2)
        boom_cache = {}

        def boom(size):
            if size not in boom_cache:
                t = np.arange(int(0.5 * SR)) / SR
                nz = rng.normal(0, 1, len(t))
                nz = np.convolve(nz, np.ones(3 + size * 4) / (3 + size * 4), "same")
                thump = np.sin(2 * np.pi * (90 + 60 * np.exp(-t * 20)) * t) * np.exp(-t * (14 - size * 3))
                boom_cache[size] = ((nz * 1.6 * np.exp(-t * (18 - size * 4)) + thump * 0.6) * 0.5).astype(np.float32)
            return boom_cache[size]

        for t0, kind, f, vol, pan in sorted(self.events):
            if kind == "boom":
                snd = boom(int(f)) * vol
            elif kind == "zap":
                t = np.arange(int(0.12 * SR)) / SR
                snd = (np.sin(2 * np.pi * np.cumsum(1400 * np.exp(-t * 25) + 300) / SR) * np.exp(-t * 30) * vol).astype(np.float32)
            else:
                snd = _voice(kind, f) * vol
            i = int(t0 * SR)
            j = min(n, i + len(snd))
            a = (pan + 1) * math.pi / 4
            L[i:j] += snd[: j - i] * math.cos(a) * 1.41
            R[i:j] += snd[: j - i] * math.sin(a) * 1.41
        m = int(duration * SR)
        sfx = np.stack([L[:m], R[:m]], 1)
        sfx += 0.18 * np.stack([_reverb(sfx[:, 0], 5), _reverb(sfx[:, 1], 6)], 1)
        out = sfx * 0.9
        self.kicks, self.climax, self.build_start = [], None, None
        if music:
            track, kicks, _ = build_track(duration, self.drop_t)
            out = out + track[:m] * 0.85
            self.kicks = kicks
        self.climax = self.boss_kill
        self.build_start = self.rage_t if getattr(self, "rage_t", None) else None
        t = np.arange(m) / SR
        out *= np.clip((duration - t) / 0.4, 0, 1)[:, None]
        out = np.tanh(out * 1.1) * 0.93
        return (out * 32767).astype(np.int16)


# ---------------------------------------------------------------- game
class SkyRunner:
    name = "sky_runner"
    melody_ok = False
    hashtags = ["#gaming", "#shmup", "#bullethell", "#bossfight", "#nohit", "#arcade",
                "#gameplay", "#satisfying", "#fyp", "#viral"]
    hook = "1 LIFE. NO HITS."
    caption = ("1 life. Zero hits allowed. Can it beat the boss? 🚀💥\n"
               "Sound on 🔊 Watch till the end!")

    def __init__(self, seed: int):
        self.seed = seed
        self.rng = np.random.default_rng(seed)
        self.boss_hp_max = 330.0

    # ------------------------------------------------------------ waves
    def _schedule(self):
        r = self.rng
        sch = []
        sch += [(0.5 + 0.12 * i, "drone", 540 + (i - 2) * 150, dict(sx=0, amp=0)) for i in range(5)]
        sch += [(2.4 + 0.16 * i, "drone", 180 + i * 40, dict(amp=260, ph=i * 0.5)) for i in range(6)]
        sch += [(4.2, "tank", 300, {}), (4.4, "tank", 780, {})]
        sch += [(6.4 + 0.1 * i, "drone", float(r.uniform(150, 930)), dict(amp=float(r.uniform(80, 200)), ph=float(r.uniform(0, 6)))) for i in range(8)]
        sch += [(8.6, "tank", 540, {})]
        sch += [(9.0 + 0.08 * i, "drone", 120 + i * 92, dict(amp=60, ph=i)) for i in range(10)]
        sch += [(11.0 + 0.1 * i, "drone", 900 - i * 80, dict(amp=120, ph=i * 0.7)) for i in range(8)]
        return sorted(sch)

    def simulate(self) -> bool:
        r = self.rng
        self.audio = GameAudio()
        A = self.audio
        self.popups = []
        sched = self._schedule()
        si = 0
        px, py = 540.0, 1560.0
        power = 1
        shots = []          # [x, y, vx, vy]
        bullets = np.zeros((0, 6))   # x y vx vy r kind ; kind: 0 적, 1 보스A, 2 보스B, 3 보스C
        grazed = np.zeros(0, bool)
        enemies = []        # dict
        pups = []           # [x, y]
        booms = []          # (t, x, y, color, size)
        score, combo, last_kill, graze = 0, 0, -9.0, 0
        kills = 0
        boss = None
        warn_t, self.drop_t = 13.0, 15.0
        rage_t = None
        boss_dead_t = None
        fire_cd = 0.0
        last_graze_pop = -9
        self.frames_state = []
        f = 0
        alive = True
        target_hist = []
        while True:
            for s in range(SUB):
                t = f / FPS + s * DT
                # ---- 스폰
                while si < len(sched) and sched[si][0] <= t:
                    _, kind, x, kw = sched[si]
                    si += 1
                    if kind == "drone":
                        enemies.append(dict(kind=kind, x=x, x0=x, y=-60.0, hp=2, hpm=2, t0=t, cd=float(r.uniform(0.6, 1.6)),
                                            amp=kw.get("amp", 0), ph=kw.get("ph", 0), flash=0.0, r=34))
                    else:
                        enemies.append(dict(kind=kind, x=x, x0=x, y=-90.0, hp=12, hpm=12, t0=t, cd=1.0,
                                            amp=0, ph=0, flash=0.0, r=58))
                if boss is None and t >= warn_t + 1.0:
                    boss = dict(x=540.0, y=-320.0, hp=self.boss_hp_max, ang=0.0, flash=0.0, t0=t, spiral=0.0,
                                ring_cd=0.0, fan_cd=1.0, sp_cd=0.0, dead=False)
                # ---- 적 이동/사격
                new_b = []
                for e in enemies:
                    age = t - e["t0"]
                    if t >= warn_t:          # 경고가 뜨면 남은 적은 도망감
                        e["y"] -= 700 * DT
                        continue
                    e["flash"] = max(0.0, e["flash"] - DT * 6)
                    if e["kind"] == "drone":
                        e["y"] = -60 + 300 * age
                        e["x"] = e["x0"] + e["amp"] * math.sin(age * 2.2 + e["ph"])
                        e["cd"] -= DT
                        if e["cd"] <= 0 and 100 < e["y"] < 1100:
                            e["cd"] = 1.4
                            a = math.atan2(py - e["y"], px - e["x"])
                            new_b.append([e["x"], e["y"], math.cos(a) * 380, math.sin(a) * 380, 11, 0])
                    else:
                        e["y"] = -90 + min(age, 1.2) / 1.2 * 430 if age < 4.5 else 340 - (age - 4.5) * 400
                        e["x"] = e["x0"] + 140 * math.sin(age * 1.3)
                        e["cd"] -= DT
                        if e["cd"] <= 0 and age > 1.0:
                            e["cd"] = 0.85
                            a0 = math.atan2(py - e["y"], px - e["x"])
                            for k in (-2, -1, 0, 1, 2):
                                a = a0 + k * 0.22
                                new_b.append([e["x"], e["y"], math.cos(a) * 340, math.sin(a) * 340, 12, 0])
                enemies = [e for e in enemies if -200 < e["y"] < H + 100]
                # ---- 보스
                if boss is not None and not boss["dead"]:
                    age = t - boss["t0"]
                    boss["flash"] = max(0.0, boss["flash"] - DT * 6)
                    boss["y"] = -320 + ease_out(age / 1.6) * (430 + 320)
                    boss["x"] = 540 + (220 * math.sin((t - self.drop_t) * 0.6) if t > self.drop_t else 0)
                    boss["ang"] += DT * (0.8 if boss["hp"] > 0.25 * self.boss_hp_max else 2.2)
                    if t >= self.drop_t:
                        hpf = boss["hp"] / self.boss_hp_max
                        bx, by = boss["x"], boss["y"]
                        if hpf > 0.6:
                            boss["sp_cd"] -= DT
                            if boss["sp_cd"] <= 0:
                                boss["sp_cd"] = 0.075
                                boss["spiral"] += 0.37
                                for k in range(2):
                                    a = boss["spiral"] + k * math.pi
                                    new_b.append([bx, by, math.cos(a) * 300, math.sin(a) * 300, 12, 1])
                            boss["fan_cd"] -= DT
                            if boss["fan_cd"] <= 0:
                                boss["fan_cd"] = 1.5
                                a0 = math.atan2(py - by, px - bx)
                                for k in range(-3, 4):
                                    a = a0 + k * 0.16
                                    new_b.append([bx, by, math.cos(a) * 430, math.sin(a) * 430, 11, 1])
                        elif hpf > 0.25:
                            boss["ring_cd"] -= DT
                            if boss["ring_cd"] <= 0:
                                boss["ring_cd"] = 0.6
                                off = r.uniform(0, 2 * math.pi)
                                for k in range(20):
                                    a = off + k * 2 * math.pi / 20
                                    new_b.append([bx, by, math.cos(a) * 280, math.sin(a) * 280, 13, 2])
                            boss["sp_cd"] -= DT
                            if boss["sp_cd"] <= 0:
                                boss["sp_cd"] = 0.16
                                boss["spiral"] -= 0.5
                                a = boss["spiral"]
                                new_b.append([bx, by, math.cos(a) * 360, math.sin(a) * 360, 11, 2])
                        else:
                            if rage_t is None:
                                rage_t = t
                                self.popups.append((t, CX, 760, "RAGE MODE!", YELLOW))
                                A.add(t, "chord", 155.6, 0.6)
                            boss["sp_cd"] -= DT
                            if boss["sp_cd"] <= 0:
                                boss["sp_cd"] = 0.07
                                boss["spiral"] += 0.29
                                for k, sgn in ((0, 1), (1, -1)):
                                    a = sgn * boss["spiral"] + k * math.pi / 2
                                    new_b.append([bx, by, math.cos(a) * 330, math.sin(a) * 330, 11, 3])
                            boss["ring_cd"] -= DT
                            if boss["ring_cd"] <= 0:
                                boss["ring_cd"] = 1.0
                                off = r.uniform(0, 2 * math.pi)
                                for k in range(16):
                                    a = off + k * 2 * math.pi / 16
                                    new_b.append([bx, by, math.cos(a) * 250, math.sin(a) * 250, 13, 3])
                if new_b:
                    nb = np.array(new_b, float)
                    bullets = np.vstack([bullets, nb])
                    grazed = np.concatenate([grazed, np.zeros(len(nb), bool)])
                if len(bullets):
                    bullets[:, 0:2] += bullets[:, 2:4] * DT
                    keep = (bullets[:, 0] > -40) & (bullets[:, 0] < W + 40) & (bullets[:, 1] > -40) & (bullets[:, 1] < H + 40)
                    bullets, grazed = bullets[keep], grazed[keep]
                # ---- 파워업 이동
                for p in pups:
                    p[1] += 170 * DT
                    p[0] += math.sin(t * 3 + p[2]) * 60 * DT
                pups = [p for p in pups if p[1] < H + 40]

                # ---- 회피 AI
                if pups:
                    tx, ty = pups[0][0], max(Y_MIN, min(Y_MAX, pups[0][1] + 30))
                elif boss is not None and not boss["dead"] and boss["y"] > 0:
                    tx, ty = boss["x"], 1480
                elif enemies:
                    vis = [e for e in enemies if 0 < e["y"] < 1250] or enemies
                    e = min(vis, key=lambda e: abs(e["x"] - px) * 0.6 - e["y"] * 0.4)
                    tx, ty = e["x"], 1500
                else:
                    tx, ty = 540, 1500
                angs = np.linspace(0, 2 * np.pi, 24, endpoint=False)
                cand = [(0.0, 0.0)] + [(math.cos(a) * sp, math.sin(a) * sp) for a in angs for sp in (P_SPEED, P_SPEED * 0.45)]
                cand = np.array(cand)
                best, best_v = None, None
                horizon = np.array([0.04, 0.09, 0.15, 0.22, 0.3, 0.4])
                if len(bullets):
                    bpos = bullets[:, None, 0:2] + bullets[:, None, 2:4] * horizon[None, :, None]   # (nb, nh, 2)
                for v in cand:
                    pp = np.stack([np.clip(px + v[0] * horizon, X_MIN, X_MAX), np.clip(py + v[1] * horizon, Y_MIN, Y_MAX)], 1)
                    sc = -abs(pp[-1, 0] - tx) * 1.6 - abs(pp[-1, 1] - ty) * 0.35
                    if len(bullets):
                        d = np.hypot(bpos[..., 0] - pp[None, :, 0], bpos[..., 1] - pp[None, :, 1]) - bullets[:, 4:5]
                        dmin = d.min(axis=0)
                        if dmin[0] < P_HIT + 6 or dmin[1] < P_HIT + 4:
                            sc -= 1e6
                        w = np.array([4.0, 3.0, 2.2, 1.5, 1.0, 0.7])
                        sc -= (w * np.clip(MARGIN - dmin, 0, None) ** 2).sum() * 0.12
                    if best is None or sc > best:
                        best, best_v = sc, v
                px = float(np.clip(px + best_v[0] * DT, X_MIN, X_MAX))
                py = float(np.clip(py + best_v[1] * DT, Y_MIN, Y_MAX))

                # ---- 피격 / 그레이즈
                if len(bullets):
                    d = np.hypot(bullets[:, 0] - px, bullets[:, 1] - py) - bullets[:, 4]
                    if (d < P_HIT).any():
                        alive = False
                        break
                    g = (d < GRAZE_R) & ~grazed
                    if g.any():
                        grazed |= g
                        graze += int(g.sum())
                        score += 20 * int(g.sum())
                        if t - last_graze_pop > 1.3 and boss is not None:
                            last_graze_pop = t
                            self.popups.append((t, px, py - 80, "CLOSE!", YELLOW))
                            A.add(t, "tick", 1760, 0.35, pan=(px - 540) / 540)
                # ---- 파워업 획득
                for p in list(pups):
                    if math.hypot(p[0] - px, p[1] - py) < 60:
                        pups.remove(p)
                        power = min(3, power + 1)
                        self.popups.append((t, px, py - 110, "POWER UP!", GREEN))
                        A.add(t, "chord", 392.0, 0.5)
                # ---- 사격
                fire_cd -= DT
                if fire_cd <= 0:
                    fire_cd = 0.06
                    spreads = {1: [(-14, 0), (14, 0)], 2: [(-14, 0), (14, 0), (-26, -0.12), (26, 0.12)],
                               3: [(-14, 0), (14, 0), (-26, -0.12), (26, 0.12), (-34, -0.25), (34, 0.25)]}[power]
                    for ox, a in spreads:
                        shots.append([px + ox, py - 30, math.sin(a) * 2300, -math.cos(a) * 2300])
                ns = []
                for sh in shots:
                    sh[0] += sh[2] * DT
                    sh[1] += sh[3] * DT
                    hit = False
                    for e in enemies:
                        if abs(sh[0] - e["x"]) < e["r"] and abs(sh[1] - e["y"]) < e["r"] and e["y"] > 0:
                            e["hp"] -= 1
                            e["flash"] = 1.0
                            hit = True
                            break
                    if not hit and boss is not None and not boss["dead"] and t >= self.drop_t:
                        if math.hypot(sh[0] - boss["x"], sh[1] - boss["y"]) < 125:
                            boss["hp"] -= 1
                            boss["flash"] = 1.0
                            score += 30
                            hit = True
                    if not hit and sh[1] > -30:
                        ns.append(sh)
                shots = ns
                for e in list(enemies):
                    if e["hp"] <= 0:
                        enemies.remove(e)
                        kills += 1
                        combo = combo + 1 if t - last_kill < 1.6 else 1
                        last_kill = t
                        mult = 1 + combo // 5
                        pts = (100 if e["kind"] == "drone" else 500) * mult
                        score += pts
                        big = e["kind"] == "tank"
                        col = PINK if not big else ORANGE
                        booms.append((t, e["x"], e["y"], col, 2 if big else 1))
                        A.add(t, "boom", 2 if big else 1, 0.55 if big else 0.32, pan=(e["x"] - 540) / 540)
                        self.popups.append((t, e["x"], e["y"] - 40, f"+{pts}", YELLOW if mult > 1 else (230, 230, 240)))
                        if big or kills == 14:
                            pups.append([e["x"], e["y"], float(r.uniform(0, 6))])
                if boss is not None and not boss["dead"] and boss["hp"] <= 0:
                    boss["dead"] = True
                    boss_dead_t = t
                    score += 50000
                    for k in range(7):    # 연쇄 폭발
                        tt = t + k * 0.11
                        ox, oy = r.uniform(-110, 110), r.uniform(-90, 90)
                        booms.append((tt, boss["x"] + ox, boss["y"] + oy, [PINK, YELLOW, VIOLET, CYAN][k % 4], 2))
                        A.add(tt, "boom", 2, 0.5, pan=ox / 300)
                    tb = t + 0.85
                    booms.append((tb, boss["x"], boss["y"], (255, 255, 255), 3))
                    A.add(tb, "boom", 3, 0.9)
                    A.add(tb, "pop", 80, 0.8)
                    A.add(tb + 0.05, "win", 261.6, 0.8)
                    self.boss_death_t = tb
                    # 보스 탄은 전부 점수 별로 바뀜
                    self.cleared_bullets = bullets.copy()
                    bullets, grazed = np.zeros((0, 6)), np.zeros(0, bool)
            if not alive:
                break
            if f == int(warn_t * FPS):
                A.add(warn_t, "chord", 146.8, 0.55)
                A.add(warn_t + 0.5, "chord", 146.8, 0.55)
            self.frames_state.append(dict(
                p=(px, py), power=power, shots=np.array(shots)[:, :2].copy() if shots else np.zeros((0, 2)),
                bullets=bullets[:, [0, 1, 4, 5]].copy(),
                enemies=[(e["kind"], e["x"], e["y"], e["hp"] / e["hpm"], e["flash"]) for e in enemies],
                pups=[tuple(p[:2]) for p in pups],
                boss=None if boss is None else (boss["x"], boss["y"], max(0, boss["hp"]) / self.boss_hp_max,
                                                boss["flash"], boss["ang"], boss["dead"]),
                score=score, combo=combo if t - last_kill < 1.6 else 0, graze=graze))
            f += 1
            if boss_dead_t is not None and f / FPS > self.boss_death_t + 2.8:
                break
            if f / FPS > 29.5:
                break
        self.booms = booms
        self.n_frames = f
        self.rage_t = rage_t
        A.drop_t = self.drop_t
        A.boss_kill = getattr(self, "boss_death_t", None)
        A.rage_t = rage_t
        self.warn_t = warn_t
        if not alive or boss_dead_t is None:
            self.fail = "hit" if not alive else "timeout"
            return False
        self.popups.append((self.drop_t - 0.1, CX, 760, "FIGHT!", CYAN))
        return 24.5 <= self.boss_death_t <= 26.7 and self.frames_state[-1]["graze"] >= 15

    # ------------------------------------------------------------ render
    def _ship(self, cv, x, y, t):
        fl = 34 + 14 * math.sin(t * 50) ** 2
        cv.d.polygon([(x * 2 - 14 * 2, (y + 22) * 2), (x * 2, (y + 22 + fl) * 2), (x * 2 + 14 * 2, (y + 22) * 2)],
                     fill=(255, 160, 60))
        cv.d.polygon([(x * 2 - 8 * 2, (y + 22) * 2), (x * 2, (y + 22 + fl * 0.6) * 2), (x * 2 + 8 * 2, (y + 22) * 2)],
                     fill=(255, 250, 200))
        pts = [(0, -44), (16, -8), (44, 22), (14, 18), (0, 26), (-14, 18), (-44, 22), (-16, -8)]
        cv.d.polygon([((x + a) * 2, (y + b) * 2) for a, b in pts], fill=(225, 245, 255), outline=CYAN, width=6)
        cv.circle(x, y - 6, 9, fill=CYAN)
        cv.circle(x, y, 6, fill=(255, 60, 90))          # 피격 판정(실제 크기)

    def _poly(self, cv, x, y, r, n, ang, fill, outline=None, width=0):
        pts = [((x + r * math.cos(ang + k * 2 * math.pi / n)) * 2, (y + r * math.sin(ang + k * 2 * math.pi / n)) * 2)
               for k in range(n)]
        cv.d.polygon(pts, fill=fill, outline=outline, width=int(width * 2))

    def frames(self):
        rr = np.random.default_rng(11)
        stars = [(rr.uniform(0, W, 70), rr.uniform(0, H, 70), sp, sz) for sp, sz in ((90, 1.5), (220, 2.5), (520, 3.5))]
        boss_bul = {0: PINK, 1: PINK, 2: VIOLET, 3: YELLOW}
        for f in range(self.n_frames):
            t = f / FPS
            S = self.frames_state[f]
            boss = S["boss"]
            rage = self.rage_t is not None and t >= self.rage_t and not (boss and boss[5])
            tint = (70, 10, 30) if rage else (14, 18, 52)
            cv = Canvas(tint=tint)
            # 별 (패럴랙스)
            for xs, ys, sp, sz in stars:
                yy = (ys + t * sp * (1.8 if boss and not boss[5] else 1.0)) % H
                for x, y in zip(xs, yy):
                    cv.circle(x, y, sz, fill=(120, 130, 170) if sz < 3 else (200, 210, 240))
            # 경고
            if self.warn_t <= t < self.warn_t + 1.8:
                k = (t - self.warn_t) / 1.8
                on = int(k * 8) % 2 == 0
                if on:
                    cv.rect(0, 860, W, 1060, fill=(120, 0, 30))
                    cv.text(CX, 960, "WARNING", 130, fill=(255, 220, 220), stroke=5, stroke_fill=(200, 0, 40))
            # 파워업
            for x, y in S["pups"]:
                pr = 30 + 4 * math.sin(t * 10)
                cv.circle(x, y, pr + 10, fill=lerp_color(GREEN, BG, 0.7))
                cv.circle(x, y, pr, fill=GREEN)
                cv.text(x, y + 2, "P", 40, fill=(10, 40, 20))
            # 적
            for kind, x, y, hpf, fl in S["enemies"]:
                if kind == "drone":
                    col = lerp_color(PINK, (255, 255, 255), fl)
                    self._poly(cv, x, y, 34, 4, t * 3, fill=lerp_color(col, BG, 0.25), outline=col, width=4)
                    cv.circle(x, y, 9, fill=(255, 255, 255))
                else:
                    col = lerp_color(ORANGE, (255, 255, 255), fl)
                    self._poly(cv, x, y, 60, 6, t * 1.5, fill=lerp_color(col, BG, 0.3), outline=col, width=5)
                    self._poly(cv, x, y, 30, 6, -t * 2, fill=col)
                    cv.rect(x - 50, y - 84, x - 50 + 100 * hpf, y - 76, fill=ORANGE)
            # 보스
            if boss is not None and not (boss[5] and t > self.boss_death_t):
                bx, by, hpf, fl, ang, dead = boss
                col = lerp_color(VIOLET if not rage else PINK, (255, 255, 255), fl * 0.7)
                shake = (math.sin(t * 90) * 8 if dead else 0)
                bx += shake
                for k in range(6):
                    a = ang + k * math.pi / 3
                    cv.circle(bx + math.cos(a) * 150, by + math.sin(a) * 150, 26, fill=lerp_color(col, BG, 0.2))
                self._poly(cv, bx, by, 130, 6, ang * 0.5, fill=lerp_color(col, BG, 0.55), outline=col, width=7)
                self._poly(cv, bx, by, 84, 6, -ang, fill=lerp_color(col, BG, 0.25), outline=(255, 255, 255), width=4)
                pulse = 40 + 8 * math.sin(t * 12)
                cv.circle(bx, by, pulse, fill=(255, 255, 255) if fl > 0.5 else (255, 230, 120))
            # 폭발
            for t0, x, y, col, size in self.booms:
                age = t - t0
                if not (0 <= age < 0.9):
                    continue
                k = age / 0.9
                rg = np.random.default_rng(int(t0 * 1000) % 99991)
                n = 18 * size
                for j in range(n):
                    a = rg.uniform(0, 2 * math.pi)
                    sp = rg.uniform(200, 520) * size ** 0.7
                    d = sp * ease_out(k) * 0.9
                    cv.circle(x + math.cos(a) * d, y + math.sin(a) * d, max(1.5, (5 + 3 * size) * (1 - k)),
                              fill=lerp_color(col, BG, k * 0.8))
                rad = 40 * size + 220 * size * ease_out(k)
                cv.circle(x, y, rad, outline=lerp_color(col, BG, k), width=max(1, int(10 * (1 - k))))
                if age < 0.12:
                    cv.circle(x, y, 30 * size * (1 + age * 6), fill=(255, 255, 255))
            # 내 총알
            for x, y in S["shots"]:
                cv.d.line((x * 2, y * 2, x * 2, (y + 34) * 2), fill=CYAN, width=12)
                cv.d.line((x * 2, y * 2, x * 2, (y + 34) * 2), fill=(230, 255, 255), width=5)
            # 적 탄
            for x, y, r, kind in S["bullets"]:
                c = boss_bul.get(int(kind), PINK)
                cv.circle(x, y, r + 4, fill=lerp_color(c, BG, 0.55))
                cv.circle(x, y, r, fill=c)
                cv.circle(x, y, r * 0.45, fill=(255, 255, 255))
            # 격파 후 지워진 탄 → 별 점수로 빨려 올라감
            if boss is not None and boss[5] and hasattr(self, "cleared_bullets"):
                age = t - (self.boss_death_t - 0.85)
                if 0 <= age < 1.2:
                    k = ease_out(age / 1.2)
                    for x, y, *_ in self.cleared_bullets[::2]:
                        cv.circle(x + (120 - x) * k, y + (95 - y) * k, 7 * (1 - k) + 2, fill=YELLOW)
            # 내 비행선
            px, py = S["p"]
            self._ship(cv, px, py, t)
            # HUD
            cv.text(60, 70, "SCORE", 30, fill=(150, 170, 210), anchor="lm")
            cv.text(60, 120, f"{S['score']:,}", 62, fill=(255, 255, 255), anchor="lm", stroke=3)
            cv.text(W - 60, 70, "LIFE", 30, fill=(150, 170, 210), anchor="rm")
            cv.text(W - 60, 120, "♥", 64, fill=(255, 70, 110), anchor="rm", stroke=3)
            if S["combo"] >= 3:
                c = S["combo"]
                cv.text(W - 60, 200, f"x{1 + c // 5}  {c} COMBO", 40, fill=YELLOW, anchor="rm", stroke=3)
            if boss is not None and boss[1] > -100 and not (boss[5] and t > self.boss_death_t):
                cv.text(60, 255, "BOSS", 32, fill=(255, 160, 200), anchor="lm", stroke=2)
                cv.rect(170, 240, W - 60, 270, fill=(50, 20, 40), radius=8)
                cv.rect(170, 240, 170 + (W - 230) * boss[2], 270, fill=PINK if rage else VIOLET, radius=8)
            cv.text(60, 1860, f"GRAZE {S['graze']}", 34, fill=(255, 225, 120), anchor="lm", stroke=2)
            cv.text(W - 60, 1860, "LV " + "▮" * S["power"] + "▯" * (3 - S["power"]), 34, fill=GREEN, anchor="rm", stroke=2)
            # 훅 (첫 2초)
            if t < 2.3:
                k = ease_back(t / 0.4)
                a = 1 if t < 1.9 else max(0, (2.3 - t) / 0.4)
                if k > 0.05 and a > 0:
                    col = lerp_color(BG, (255, 255, 255), a)
                    cv.text(CX, 560, "1 LIFE.", 120 * k, fill=col, stroke=6)
                    cv.text(CX, 690, "NO HITS.", 120 * k, fill=lerp_color(BG, (255, 80, 120), a), stroke=6)
            # 결과
            if hasattr(self, "boss_death_t") and t >= self.boss_death_t:
                age = t - self.boss_death_t
                k = ease_back(age / 0.4)
                cv.text(CX, 760, "BOSS DEFEATED!", 92 * k, fill=hsv(t * 0.7), stroke=6)
                if age > 0.5:
                    k2 = ease_back((age - 0.5) / 0.35)
                    cv.text(CX, 880, "NO DAMAGE  ✓", 64 * k2, fill=GREEN, stroke=5)
                if age > 0.9:
                    cv.text(CX, 990, f"GRAZE {S['graze']}  ·  {S['score']:,} PTS", 44, fill=(230, 230, 245), stroke=3)
            yield cv.frame()
