"""
Reels - music.py
1) 공이 튈 때마다 다음 음이 나오는 저작권 만료 클래식 멜로디
2) 클라이맥스(탈출/팡/승리) 순간에 '드롭'이 터지도록 맞춘 EDM 배경 비트 (전부 코드로 합성)
"""

from __future__ import annotations

import math

import numpy as np

SR = 44100
BPM = 128
BEAT = 60 / BPM
BAR = BEAT * 4

# 저작권이 만료된 곡들 (작곡 100년 이상). MIDI 번호, 모두 A단조/C장조 근처로 맞춤.
MELODIES = {
    "Für Elise": [76, 75, 76, 75, 76, 71, 74, 72, 69, 60, 64, 69, 71, 64, 68, 71, 72,
                  64, 76, 75, 76, 75, 76, 71, 74, 72, 69, 60, 64, 69, 71, 64, 72, 71, 69],
    "Turkish March": [71, 69, 68, 69, 72, 74, 72, 71, 72, 76, 77, 76, 75, 76, 83, 81, 80, 81,
                      83, 81, 80, 81, 84, 81, 84, 83, 81, 79, 81, 83, 81, 79, 81, 83, 81, 79, 78, 76],
    "Ode to Joy": [76, 76, 77, 79, 79, 77, 76, 74, 72, 72, 74, 76, 76, 74, 74,
                   76, 76, 77, 79, 79, 77, 76, 74, 72, 72, 74, 76, 74, 72, 72],
    "In the Hall of the Mountain King": [69, 71, 72, 74, 76, 72, 76, 75, 71, 75, 74, 70, 74,
                                         69, 71, 72, 74, 76, 72, 76, 81, 79, 76, 72, 76, 79],
    "Twinkle Twinkle Little Star": [72, 72, 79, 79, 81, 81, 79, 77, 77, 76, 76, 74, 74, 72,
                                    79, 79, 77, 77, 76, 76, 74, 79, 79, 77, 77, 76, 76, 74],
    "Canon in D": [76, 74, 72, 71, 69, 67, 69, 71, 72, 71, 69, 67, 65, 64, 65, 62,
                   72, 76, 79, 77, 76, 72, 76, 74, 72, 69, 72, 71, 69, 67, 65, 67],
}

# vi-IV-I-V (Am F C G): 위 멜로디들과 무난하게 어울리는 팝 진행
PROGRESSION = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]


def midi_freq(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def lead_voice(f: float) -> np.ndarray:
    """밝은 벨+신스 리드 (멜로디용)."""
    t = np.arange(int(0.7 * SR)) / SR
    env = np.exp(-t * 5) * (1 - np.exp(-t * 900))
    w = (np.sin(2 * np.pi * f * t) + 0.55 * np.sin(2 * np.pi * f * 1.003 * t)
         + 0.35 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 9)
         + 0.2 * np.sin(2 * np.pi * 3 * f * t) * np.exp(-t * 14)
         + 0.12 * np.sin(2 * np.pi * 4.01 * f * t) * np.exp(-t * 25))
    return (w * env * 0.42).astype(np.float32)


# ---------------------------------------------------------------- drums & synths

def _kick():
    t = np.arange(int(0.4 * SR)) / SR
    f = 45 + 110 * np.exp(-t * 28)
    ph = 2 * np.pi * np.cumsum(f) / SR
    click = np.random.default_rng(0).normal(0, 1, len(t)) * np.exp(-t * 400) * 0.3
    return (np.sin(ph) * np.exp(-t * 7) + click).astype(np.float32)


def _clap():
    t = np.arange(int(0.25 * SR)) / SR
    n = np.random.default_rng(1).normal(0, 1, len(t))
    n = np.diff(n, prepend=0) * 0.6
    env = np.exp(-t * 22) + 0.5 * np.exp(-((t - 0.012) ** 2) / 2e-5)
    return (n * env * 0.7 + np.sin(2 * np.pi * 190 * t) * np.exp(-t * 30) * 0.3).astype(np.float32)


def _hat(open_: bool = False):
    t = np.arange(int((0.18 if open_ else 0.05) * SR)) / SR
    n = np.random.default_rng(2).normal(0, 1, len(t))
    n = np.diff(np.diff(n, prepend=0), prepend=0) * 0.35
    return (n * np.exp(-t * (18 if open_ else 70))).astype(np.float32)


def _crash():
    t = np.arange(int(2.0 * SR)) / SR
    n = np.random.default_rng(3).normal(0, 1, len(t))
    n = np.diff(n, prepend=0) * 0.5
    return (n * np.exp(-t * 2.2)).astype(np.float32)


def _saw(f, t, k=8, detune=1.0):
    return sum(np.sin(2 * np.pi * f * detune * j * t) / j for j in range(1, k + 1))


def _add(buf, snd, t0, gain=1.0):
    i = int(t0 * SR)
    if i >= len(buf) or i + len(snd) <= 0:
        return
    s = snd
    if i < 0:
        s, i = snd[-i:], 0
    j = min(len(buf), i + len(s))
    buf[i:j] += s[: j - i] * gain


def build_track(duration: float, climax: float) -> tuple[np.ndarray, list[float], float]:
    """
    클라이맥스 시각에 드롭(첫 박)이 오도록 박자를 맞춘 배경음악.
    반환: (스테레오 float32 [n,2], 킥 시각 목록, 빌드업 시작 시각)
    """
    n = int(duration * SR) + SR
    L = np.zeros(n, np.float32)
    R = np.zeros(n, np.float32)
    kick, clap, hat, ohat, crash = _kick(), _clap(), _hat(), _hat(True), _crash()

    build_start = max(1.5, climax - 2 * BAR)
    silence = climax - BEAT / 2              # 드롭 직전 반 박 정적
    t0 = climax - math.floor(climax / BEAT) * BEAT
    kicks = []
    beats = np.arange(t0, duration, BEAT)
    for t in beats:
        idx = round((t - climax) / BEAT)     # 드롭 기준 박 번호
        bar_pos = idx % 4
        dropped = t >= climax - 1e-6
        building = build_start <= t < climax
        # 킥: 빌드업 후반(마지막 1마디)에는 빠짐
        if not (building and t >= climax - BAR):
            _add(L, kick, t, 0.9); _add(R, kick, t, 0.9)
            kicks.append(t)
        # 클랩 (2, 4박) — 드롭 이후 더 크게
        if bar_pos in (1, 3) and not building:
            g = 0.55 if dropped else 0.35
            _add(L, clap, t, g); _add(R, clap, t, g * 0.9)
        # 하이햇: 업비트 오픈햇 + 16분 클로즈드
        if not (t >= silence and t < climax):
            _add(L, ohat, t + BEAT / 2, 0.22); _add(R, ohat, t + BEAT / 2, 0.28)
            if dropped:
                for q in (0.25, 0.75):
                    _add(L, hat, t + BEAT * q, 0.16); _add(R, hat, t + BEAT * q, 0.12)

    # 빌드업: 점점 빨라지는 스네어 롤 + 라이저
    if climax > build_start + 0.5:
        t = build_start
        while t < silence:
            prog = (t - build_start) / (silence - build_start)
            step = BEAT if prog < 0.35 else BEAT / 2 if prog < 0.7 else BEAT / 4
            g = 0.15 + 0.45 * prog
            _add(L, clap, t, g); _add(R, clap, t, g)
            t += step
        m = int((silence - build_start) * SR)
        tt = np.arange(m) / SR
        prog = tt / max(tt[-1], 1e-6)
        noise = np.random.default_rng(4).normal(0, 1, m)
        bright = np.diff(noise, prepend=0)
        sweep = np.sin(2 * np.pi * np.cumsum(200 + 1800 * prog ** 2) / SR)
        riser = ((noise * (1 - prog) + bright * prog) * 0.12 + sweep * 0.05) * prog ** 1.5
        _add(L, riser.astype(np.float32), build_start, 1.0)
        _add(R, riser.astype(np.float32), build_start, 1.0)
    _add(L, crash, climax, 0.45); _add(R, crash, climax, 0.5)

    # 베이스 (8분 펌핑) + 패드 (사이드체인)
    t_all = np.arange(n) / SR
    duck = np.ones(n, np.float32)
    for k in kicks:
        i = int(k * SR)
        m = min(n - i, int(0.3 * SR))
        if m > 0:
            duck[i:i + m] = np.minimum(duck[i:i + m], 1 - 0.75 * np.exp(-np.arange(m) / SR * 9))
    bar_starts = np.arange(climax - math.ceil(climax / BAR) * BAR, duration, BAR)
    for bs in bar_starts:
        bar_idx = round((bs - climax) / BAR) % 4
        root, third, fifth = PROGRESSION[bar_idx]
        dropped = bs >= climax - 1e-6
        building = build_start <= bs < climax
        i0, i1 = max(0, int(bs * SR)), min(n, int((bs + BAR) * SR))
        if i1 <= i0:
            continue
        tt = t_all[i0:i1] - max(bs, 0)
        # 패드 (3음 x 2보이스 디튠)
        pad = np.zeros(i1 - i0, np.float32)
        for note in (root + 12, third + 12, fifth + 12):
            f = midi_freq(note)
            pad += (_saw(f, tt, 6, 0.997) + _saw(f, tt, 6, 1.003)) * 0.5
        pg = 0.05 if not dropped else 0.085
        if building:
            pg = 0.04
        L[i0:i1] += pad * pg * duck[i0:i1]
        R[i0:i1] += pad * pg * duck[i0:i1]
        # 베이스
        if not (building and bs >= climax - BAR):
            fb = midi_freq(root - 12)
            for e in range(8):
                st = bs + e * BEAT / 2
                m = int(BEAT / 2 * SR)
                te = np.arange(m) / SR
                env = np.exp(-te * (6 if dropped else 9)) * (1 - np.exp(-te * 300))
                note = (_saw(fb, te, 5) * env * (0.32 if dropped else 0.22)).astype(np.float32)
                _add(L, note, st); _add(R, note, st)
    # 드롭 이후 아르페지오 (신나는 느낌)
    t = climax
    arp_i = 0
    while t < duration:
        bar_idx = int(round((t - climax) // BAR)) % 4
        chord = PROGRESSION[bar_idx]
        note = chord[arp_i % 3] + 24 + (12 if arp_i % 6 >= 3 else 0)
        te = np.arange(int(0.18 * SR)) / SR
        s = (np.sin(2 * np.pi * midi_freq(note) * te) * np.exp(-te * 18) * 0.12).astype(np.float32)
        _add(L, s, t, 1.0 if arp_i % 2 else 0.6); _add(R, s, t, 0.6 if arp_i % 2 else 1.0)
        t += BEAT / 4
        arp_i += 1

    out = np.stack([L, R], 1)[: int(duration * SR)]
    return out, [k for k in kicks if k < duration], build_start
