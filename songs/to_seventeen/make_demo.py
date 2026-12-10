"""
'열일곱의 나에게' 1분 데모: 록 발라드 편곡 + 보컬 대신 멜로디를 부르는 '아-' 신스.
python songs/to_seventeen/make_demo.py  →  songs/to_seventeen/out/demo.wav / demo.mp3
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

SR = 44100
BPM = 76
BEAT = 60 / BPM
BAR = 4 * BEAT
rng = np.random.default_rng(7)


def mf(m):
    return 440.0 * 2 ** ((m - 69) / 12)


# ---------------------------------------------------------------- song data (G major)
# 마디별 코드 (근음 MIDI, 구성음)
CH = {
    "G": (43, [55, 59, 62]), "D/F#": (42, [54, 57, 62]), "Em": (40, [52, 55, 59]),
    "C": (36, [48, 52, 55]), "D": (38, [50, 54, 57]), "Bm": (35, [47, 50, 54]),
    "Gsus": (43, [55, 60, 62]),
}
INTRO = ["G", "C"]
VERSE = ["G", "D/F#", "Em", "C", "G", "D", "C", "D"]
CHORUS = ["C", "D", "Bm", "Em", "C", "D", "Gsus", "G"]
OUTRO = ["G"]
BARS = INTRO + VERSE + CHORUS + OUTRO
V0, C0, O0 = len(INTRO), len(INTRO) + len(VERSE), len(INTRO) + len(VERSE) + len(CHORUS)

F = None  # 마지막 음: 2마디(8박)를 채움
LINES = [
    # verse
    [(None, .5), (71, .5), (71, .5), (69, .5), (67, .5), (69, .5), (71, .5), (74, 1), (71, .5), (69, .5), (67, .5), (69, .5), (71, F)],
    [(None, .5), (71, .5), (72, .5), (71, .5), (69, .5), (67, .5), (67, .5), (64, 1), (67, .5), (69, .5), (71, .5), (72, .5), (71, F)],
    [(None, .5), (71, .5), (71, .5), (74, .5), (74, .5), (76, .5), (74, .5), (71, .5), (72, .5), (74, .5), (76, .5), (79, .5), (78, .5), (76, F)],
    [(None, .5), (76, .5), (74, .5), (72, .5), (71, .5), (72, 1), (71, .5), (69, .5), (67, .5), (69, .5), (71, .5), (69, F)],
    # chorus
    [(74, .5), (76, .5), (79, .5), (79, .5), (78, .5), (76, .5), (78, .5), (79, 1), (78, .5), (76, .5), (74, .5), (76, .5), (74, F)],
    [(None, .5), (74, .5), (79, .5), (81, .5), (79, .5), (78, .5), (76, .5), (78, .5), (76, .5), (74, .5), (71, .5), (74, .5), (76, .5), (74, F)],
    [(None, .5), (76, .5), (79, .5), (83, 1), (81, .5), (79, .5), (81, .5), (79, .5), (78, .5), (79, .5), (81, .5), (83, .5), (81, F)],
    [(None, .5), (79, .5), (78, .5), (76, .5), (74, 1), (76, .5), (79, 1), (78, .5), (76, .5), (74, .5), (76, .5), (79, F)],
]


def melody_notes():
    notes = []
    for li, line in enumerate(LINES):
        t = (V0 + 2 * li) * BAR
        used = sum(d for _, d in line if d is not None)
        for m, d in line:
            if d is None:
                d = 8 - used + (4 if li == len(LINES) - 1 else 0)   # 마지막 음은 아웃트로까지
            if m is not None:
                notes.append((t, d * BEAT, m, li >= 4))
            t += d * BEAT
    return notes


# ---------------------------------------------------------------- instruments
def adsr(n, a, d, s, r):
    e = np.full(n, s, np.float32)
    ia, idd, ir = int(a * SR), int(d * SR), int(r * SR)
    ia = min(ia, n); e[:ia] = np.linspace(0, 1, ia, endpoint=False)
    j = min(n, ia + idd); e[ia:j] = np.linspace(1, s, j - ia, endpoint=False)
    if ir: e[-min(ir, n):] *= np.linspace(1, 0, min(ir, n))
    return e


def piano(f, dur, vel=0.5):
    n = int((dur + 1.2) * SR)
    t = np.arange(n) / SR
    w = sum(np.sin(2 * np.pi * f * k * (1 + 0.0004 * k * k) * t) * np.exp(-t * (1.2 + 0.9 * k)) / k ** 1.3
            for k in range(1, 8))
    w *= (1 - np.exp(-t * 900))
    rel = np.clip(1 - (t - dur) / 0.35, 0, 1)
    return (w * rel * vel).astype(np.float32)


def pad(f, dur, vel=0.2):
    n = int((dur + 0.8) * SR)
    t = np.arange(n) / SR
    w = sum(np.sin(2 * np.pi * f * dt * t + rng.uniform(0, 6)) for dt in (0.996, 1.0, 1.004))
    w += 0.3 * sum(np.sin(2 * np.pi * 2 * f * dt * t) for dt in (0.998, 1.002))
    env = np.clip(t / 0.9, 0, 1) * np.clip(1 - (t - dur) / 0.8, 0, 1)
    return (w * env * vel / 3).astype(np.float32)


def bass(f, dur, vel=0.45):
    n = int((dur + 0.1) * SR)
    t = np.arange(n) / SR
    w = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) + 0.12 * np.sin(2 * np.pi * 3 * f * t)
    return (w * adsr(n, 0.008, 0.15, 0.7, 0.08) * vel).astype(np.float32)


def guitar(root, dur, vel=0.18):
    """파워코드(근음+5도+옥타브) 디스토션."""
    n = int((dur + 0.3) * SR)
    t = np.arange(n) / SR
    w = np.zeros(n)
    for m in (root, root + 7, root + 12):
        for dt in (0.997, 1.003):
            ph = (mf(m) * dt * t + rng.uniform()) % 1
            w += 2 * ph - 1
    w = np.tanh(w * 2.5)
    # 간단한 저역통과 (박스 필터 두 번)
    k = np.ones(6) / 6
    w = np.convolve(np.convolve(w, k, "same"), k, "same")
    return (w * adsr(n, 0.01, 0.3, 0.75, 0.25) * vel).astype(np.float32)


def voice(f, dur, prev_f=None, vel=0.32):
    """'아-' 모음 포먼트 신스 + 비브라토 + 앞 음에서 미끄러져 들어오는 포르타멘토."""
    n = int((dur + 0.12) * SR)
    t = np.arange(n) / SR
    f0 = np.full(n, f)
    if prev_f:
        g = np.exp(-t / 0.045)
        f0 = f + (prev_f - f) * g
    vib = 1 + 0.012 * np.sin(2 * np.pi * 5.3 * t) * np.clip((t - 0.25) / 0.3, 0, 1)
    ph = 2 * np.pi * np.cumsum(f0 * vib) / SR
    w = np.zeros(n)
    formants = [(730, 90, 1.0), (1090, 110, 0.5), (2440, 160, 0.25)]   # 모음 'a'
    for h in range(1, 30):
        fh = f * h
        if fh > 5000:
            break
        amp = sum(a * np.exp(-((fh - fc) / bw) ** 2 / 2) for fc, bw, a in formants) + 0.03
        w += np.sin(ph * h) * amp / h ** 0.5
    w += rng.normal(0, 0.02, n) * np.exp(-t * 12)          # 숨소리
    env = adsr(n, 0.05, 0.2, 0.85, 0.12)
    return (w * env * vel).astype(np.float32)


def kick():
    t = np.arange(int(0.35 * SR)) / SR
    f = 48 + 90 * np.exp(-t * 30)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 8)).astype(np.float32)


def snare(vel=1.0):
    t = np.arange(int(0.3 * SR)) / SR
    s = rng.normal(0, 1, len(t)) * np.exp(-t * 16) * 0.6 + np.sin(2 * np.pi * 185 * t) * np.exp(-t * 22) * 0.5
    return (s * vel).astype(np.float32)


def hat(vel=0.15):
    t = np.arange(int(0.06 * SR)) / SR
    s = np.diff(rng.normal(0, 1, len(t) + 1)) * np.exp(-t * 70)
    return (s * vel).astype(np.float32)


def crash():
    t = np.arange(int(2.2 * SR)) / SR
    s = np.diff(rng.normal(0, 1, len(t) + 1)) * np.exp(-t * 2.2) * 0.22
    return s.astype(np.float32)


def reverb(x, seconds=2.2, seed=1):
    r = np.random.default_rng(seed)
    n_ir = int(seconds * SR)
    ti = np.arange(n_ir) / SR
    ir = r.normal(0, 1, n_ir) * np.exp(-ti * 3.0)
    ir[: int(0.025 * SR)] = 0
    ir /= np.sqrt((ir ** 2).sum())
    size = 1 << int(np.ceil(np.log2(len(x) + n_ir)))
    return np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[: len(x)].astype(np.float32)


# ---------------------------------------------------------------- arrange
def main():
    total = len(BARS) * BAR + 3.0
    N = int(total * SR)
    trk = {k: np.zeros(N, np.float32) for k in ("piano", "pad", "bass", "gtr", "drums", "vox")}
    pans = {"piano": -0.15, "pad": 0.0, "bass": 0.0, "gtr": 0.35, "drums": 0.0, "vox": 0.0}

    def put(name, t, snd, g=1.0):
        i = int(t * SR)
        j = min(N, i + len(snd))
        if i < N:
            trk[name][i:j] += snd[: j - i] * g

    for b, name in enumerate(BARS):
        t0 = b * BAR
        root, tones = CH[name]
        chorus = C0 <= b < O0
        verse2 = V0 + 4 <= b < C0
        # 피아노: 인트로·벌스는 8분음 아르페지오, 코러스는 박마다 화음
        if b < C0:
            pat = [tones[0], tones[1], tones[2], tones[1] + 12, tones[2], tones[1], tones[0] + 12, tones[1]]
            for k, m in enumerate(pat):
                soft = 0.75 if b < V0 + 4 else 1.0
                put("piano", t0 + k * BEAT / 2, piano(mf(m + 12), BEAT * 0.9, (0.2 + 0.06 * (k == 0)) * soft))
            put("piano", t0, piano(mf(root + 12), BAR * 0.95, 0.26 * (0.75 if b < V0 + 4 else 1.0)))
        elif b < O0:
            for k in range(4):
                for m in tones:
                    put("piano", t0 + k * BEAT, piano(mf(m + 12), BEAT * 0.95, 0.16))
            put("piano", t0, piano(mf(root + 12), BAR, 0.28))
        else:   # 아웃트로: 마지막 화음 길게
            for k, m in enumerate([root + 12] + [x + 12 for x in tones] + [tones[0] + 24]):
                put("piano", t0 + k * 0.09, piano(mf(m), BAR + 2.5, 0.25))
        # 스트링 패드: 벌스 후반부터, 코러스에서 크게
        if verse2 or chorus or b >= O0:
            g = 0.13 if verse2 else 0.22
            for m in tones:
                put("pad", t0, pad(mf(m), BAR, g))
        # 베이스
        if verse2:
            put("bass", t0, bass(mf(root), BAR * 0.95, 0.4))
        elif chorus:
            for k in range(8):
                put("bass", t0 + k * BEAT / 2, bass(mf(root), BEAT / 2 * 0.9, 0.42))
        elif b >= O0:
            put("bass", t0, bass(mf(root), BAR + 1.5, 0.4))
        # 기타: 코러스 파워코드
        if chorus:
            put("gtr", t0, guitar(root + 12, BAR * 0.98))
        # 드럼
        if verse2:
            put("drums", t0, kick(), 0.55)
            put("drums", t0 + 2 * BEAT, snare(0.25), 1)
            if b == C0 - 1:   # 코러스 직전 필인
                for k in range(8):
                    put("drums", t0 + 2 * BEAT + k * BEAT / 4, snare(0.15 + 0.08 * k), 1)
        elif chorus:
            for k in (0, 1.5, 2.5):
                put("drums", t0 + k * BEAT, kick(), 0.8)
            for k in (1, 3):
                put("drums", t0 + k * BEAT, snare(0.75), 1)
            for k in range(8):
                put("drums", t0 + k * BEAT / 2, hat(0.12 + 0.05 * (k % 2 == 0)), 1)
            if b in (C0, C0 + 4):
                put("drums", t0, crash(), 1)
        elif b == O0:
            put("drums", t0, crash(), 0.9)
            put("drums", t0, kick(), 0.7)

    prev = None
    for t, d, m, chorus in melody_notes():
        put("vox", t, voice(mf(m), d * 0.97, prev, 0.36 if chorus else 0.3))
        prev = mf(m)

    # 믹스
    vol = {"piano": 0.8, "pad": 0.8, "bass": 0.95, "gtr": 0.85, "drums": 1.0, "vox": 1.45}
    send = {"piano": 0.35, "pad": 0.5, "bass": 0.05, "gtr": 0.25, "drums": 0.15, "vox": 0.45}
    L = np.zeros(N, np.float32)
    R = np.zeros(N, np.float32)
    wet = np.zeros(N, np.float32)
    for k, x in trk.items():
        a = (pans[k] + 1) * np.pi / 4
        L += x * vol[k] * np.cos(a) * 1.41
        R += x * vol[k] * np.sin(a) * 1.41
        wet += x * vol[k] * send[k]
    # 기타는 좌우로 더블링
    g2 = np.roll(trk["gtr"], int(0.018 * SR)) * vol["gtr"] * 0.8
    L += g2
    rl, rr = reverb(wet, seed=1), reverb(wet, seed=2)
    L += rl * 0.5
    R += rr * 0.5
    t = np.arange(N) / SR
    fade = np.clip((total - t) / 2.0, 0, 1)
    out = np.stack([L * fade, R * fade], 1)
    out = np.tanh(out / np.percentile(np.abs(out), 99.95) * 0.75)    # 피크만 살짝 눌러 다이내믹 유지
    out_dir = Path(__file__).parent / "out"
    out_dir.mkdir(exist_ok=True)
    import wave
    wav = out_dir / "demo.wav"
    with wave.open(str(wav), "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((out * 32767).astype(np.int16).tobytes())
    # 믹스 단계에서 이미 약 -14 LUFS: 라우드니스 정규화는 구간별로 눌러 다이내믹을 없애므로 쓰지 않음
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(wav), "-af", "volume=-0.7dB",
                    "-ar", "44100", "-b:a", "256k", str(out_dir / "demo.mp3")], check=True)
    print(f"{wav} ({total:.1f}s)")


if __name__ == "__main__":
    main()
