"""
Circus night short (~51 s) from phone clips: title only at the start, original BGM + live sound together.

- Cold open on the aerial acts (title over them), then the light show, then the acts in show order
- Shots of 1 / 1.5 / 2 bars mixed, hard cuts on the beat, punched in on the act
- Colour: shot-by-shot grade with the film-colorist skill, recipes in circus_grade.json
- BGM: original, D minor, 123 BPM (most of the live show music measures as D minor), hushed under the
  light show, light in the dog act, tense on the wire, full elsewhere
- Live sound: each shot levelled on its own, lows removed so it does not fight the BGM bass;
  shots whose live music is in another key keep mainly the crowd / upper range

Usage:  python -m reels.footage.circus base  <clips> --work DIR            (cut + stabilise, ungraded)
        python -m reels.footage.circus final <clips> --work DIR -o out.mp4 (grade, title, sound)
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from ..common import _reverb
from .terenkur_night_upbeat import F, SANS_B, soft_text

W, H, FPS, SR = 1080, 1920, 30, 44100
XF = 0.25
BEAT = 60 / 123
BAR = 4 * BEAT
GOLD = (255, 214, 120)
LIVE, LIVE_OFFKEY = -18.5, -20.5      # LUFS per shot
BGM_LUFS = -16.0
HERE = Path(__file__).parent
COLORIST = HERE.parents[1] / ".claude/skills/film-colorist/scripts/render.py"

# (time stamp, source start, beats, zoom, centre x, centre y, live music in another key)
SEGS = [
    ("161811", 4.0, 4, 1.35, .45, .47, False),   # cold open: aerial straps duo + title
    ("162101", 6.0, 4, 1.4, .47, .47, False),    # spinning in the air + title
    ("160744", 1.0, 8, 1.0, .5, .5, False),      # light show
    ("161729", 1.0, 6, 1.25, .5, .42, False),    # flying over the ring
    ("161811", 0.3, 6, 1.5, .47, .46, False),    # straps duo, closer
    ("162037", 0.0, 8, 1.3, .55, .55, False),    # winter ensemble
    ("162101", 3.0, 4, 1.6, .47, .45, False),    # spin, closer
    ("162539", 2.0, 4, 1.5, .45, .45, False),    # poodles on pedestals
    ("162453", 4.0, 6, 1.7, .65, .4, False),     # poodle on the barrel
    ("162655", 2.0, 6, 1.6, .6, .65, False),     # poodles standing
    ("163042", 1.5, 4, 1.6, .45, .62, False),    # poodle train
    ("163500", 2.0, 4, 1.6, .55, .5, True),      # roller-skate spin
    ("163537", 1.0, 6, 1.4, .5, .53, True),      # three roller duos
    ("163500", 6.0, 6, 1.8, .42, .5, True),      # skate spin, closer
    ("165435", 2.0, 6, 1.6, .65, .6, True),      # hand balance
    ("165817", 2.5, 6, 1.5, .5, .52, False),     # wire walk
    ("165832", 0.0, 4, 1.5, .62, .5, False),     # balance on the pedestal
    ("170733", 9.5, 12, 1.15, .5, .45, True),    # aerial finale
]
BEATS = [sum(x[2] for x in SEGS[:i]) for i in range(len(SEGS) + 1)]
TOTAL = BEATS[-1] * BEAT
CUTS = [round(b * BEAT * FPS) for b in BEATS]    # first frame of every shot, then the end
TITLE_END = BEATS[2] * BEAT


def ff(*a):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, a)], check=True)


def lufs(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True)
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)[-1])


def cut(src, i, td):
    _, s0, beats, z, cx, cy, off = SEGS[i]
    frames = CUTS[i + 1] - CUTS[i]
    cw, ch = W / z, H / z
    x, y = min(max(cx * W - cw / 2, 0), W - cw), min(max(cy * H - ch / 2, 0), H - ch)
    raw, trf = td / f"r{i}.mp4", td / f"{i}.trf"
    ff("-ss", s0, "-i", src, "-an", "-vf",
       f"fps={FPS},scale={W}:{H},crop={cw:.0f}:{ch:.0f}:{x:.0f}:{y:.0f},scale={W}:{H}:flags=lanczos,"
       "hqdn3d=2:2:4:4,unsharp=5:5:0.3", "-frames:v", frames, "-c:v", "libx264", "-crf", 10, "-preset", "veryfast", raw)
    ff("-i", raw, "-vf", f"vidstabdetect=shakiness=6:accuracy=12:result={trf}", "-f", "null", "-")
    ff("-i", raw, "-vf", f"vidstabtransform=input={trf}:smoothing=20:zoom=4:interpol=bicubic",
       "-c:v", "libx264", "-crf", 10, "-preset", "veryfast", "-pix_fmt", "yuv420p", td / f"v{i}.mp4")


def sound(src, i, td):
    _, s0, beats, _, _, _, off = SEGS[i]
    dur = beats * BEAT + (XF if i < len(SEGS) - 1 else 0)
    pre = td / f"p{i}.wav"
    ff("-ss", s0, "-t", dur, "-i", src, "-vn", "-af", f"highpass=f={700 if off else 180}:p=2,"
       "acompressor=threshold=-16dB:ratio=2.5:attack=10:release=200", "-ar", SR, "-ac", 2, pre)
    ff("-i", pre, "-af", f"volume={(LIVE_OFFKEY if off else LIVE) - lufs(pre):.2f}dB", td / f"a{i}.wav")


def title(path):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    soft_text(im, (540, 600), "CIRCUS NIGHT", F(SANS_B, 88), 1.0, fill=GOLD, tracking=1)
    soft_text(im, (540, 720), "오늘은 서커스 보는 날", F(SANS_B, 64), 1.0)
    soft_text(im, (540, 800), "2026. 12. 27", F(SANS_B, 34), .95, tracking=1)
    im.save(path)


# ---------------------------------------------------------------- music
def bgm(total):
    n = int(total * SR)
    t = np.arange(n) / SR
    out = np.zeros((n, 2), np.float32)
    rng = np.random.default_rng(27)

    def put(t0, x, g=1.0, pan=0.0):
        i = int(t0 * SR)
        x = x[: max(0, n - i)]
        if 0 <= i < n:
            out[i:i + len(x), 0] += x * g * (1 - max(0, pan))
            out[i:i + len(x), 1] += x * g * (1 + min(0, pan))

    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    tt = lambda d: np.arange(int(d * SR)) / SR

    def pizz(m, d=.45):
        x = tt(d)
        return sum(a * np.sin(2 * np.pi * hz(m) * k * x) * np.exp(-x * (7 + 4 * k))
                   for k, a in enumerate((1, .6, .35, .2, .1), 1)) * np.clip(x / .003, 0, 1)

    def glock(m, d=1.3):
        x = tt(d)
        return (np.sin(2 * np.pi * hz(m) * x) * np.exp(-x * 4)
                + .35 * np.sin(2 * np.pi * hz(m) * 2.76 * x) * np.exp(-x * 11)) * np.clip(x / .002, 0, 1)

    def section(m, d, bright=8, att=.03):          # strings / brass: detuned band-limited saws
        x = tt(d)
        s = sum(np.sin(2 * np.pi * hz(m) * (1 + det) * k * x + det * 900 * k) / k
                for det in (-.003, 0, .003) for k in range(1, bright) if hz(m) * k < 9000) / 3
        return s * np.clip(x / att, 0, 1) * np.clip((d - x) / .07, 0, 1)

    def drum(f, d, dec, noise=.1):
        x = tt(d)
        return (np.sin(2 * np.pi * np.cumsum(f * (1 + .8 * np.exp(-x * 35))) / SR)
                + noise * rng.normal(0, 1, len(x)) * np.exp(-x * 40)) * np.exp(-x * dec)

    def hiss(d, dec):
        return np.diff(rng.normal(0, 1, int(d * SR)), prepend=0) * np.exp(-tt(d) * dec) * .5

    # Dm  Bb  F  C | Dm  Gm  Bb  A   (one chord per bar)
    chords = [(38, (62, 65, 69)), (34, (62, 65, 70)), (41, (60, 65, 69)), (36, (60, 64, 67)),
              (38, (62, 65, 69)), (43, (62, 67, 70)), (34, (62, 65, 70)), (33, (61, 64, 69))]
    # original 8-bar tune, eighth notes (None = rest)
    tune = [[74, None, 77, 74, 81, None, 77, None], [82, None, 81, 77, 74, None, None, None],
            [72, None, 77, 79, 81, None, 77, None], [79, None, 76, 72, 76, None, None, None],
            [74, None, 77, 74, 81, None, 86, None], [82, 81, 79, None, 74, None, 79, None],
            [77, 74, 77, 82, 81, None, 77, None], [76, None, 73, None, 76, 79, 81, None]]
    bars = round(total / BAR)
    for b in range(bars):
        t0, (root, ch) = b * BAR, chords[b % 8]
        intro, dogs, wire = 2 <= b < 4, 10 <= b < 15, 19 <= b < 23
        full = not (intro or dogs or wire)
        for q in range(4):                          # oom-pah: bass on the beat, chord off the beat
            tq = t0 + q * BEAT
            put(tq, pizz(root + (7 if q % 2 else 0) + (12 if dogs else 0), .6), .42)
            for j, m in enumerate(ch):
                put(tq + BEAT / 2, pizz(m + (12 if dogs else 0), .3), .13, (-.4, 0, .4)[j])
            if full:
                put(tq, drum(52, .35, 11), .5 if q % 2 == 0 else .28)
                if q % 2:
                    put(tq, hiss(.16, 28), .3)
            if full or dogs:
                for e in range(2):
                    put(tq + e * BEAT / 2, hiss(.05, 90), .10 if e else .05, .3)
        if not intro and not wire:                  # tune
            for e, m in enumerate(tune[b % 8]):
                if m is None:
                    continue
                te = t0 + e * BEAT / 2
                put(te, glock(m + 12), .13 if full else .16, .25)
                if full:
                    put(te, section(m, .30, 9), .11, -.2)
        if full or intro:                           # held strings, brass stab on bar line
            for j, m in enumerate(ch):
                put(t0, section(m - 12, BAR + .05, 6, .25), .07, (-.5, 0, .5)[j])
                if full and b % 2 == 0:
                    put(t0, section(m, .35, 12), .10, (.3, 0, -.3)[j])
        if wire:                                    # ticking tension + swelling snare roll
            for s in range(16):
                rise = (b - 19 + s / 16) / 4
                put(t0 + s * BEAT / 4, hiss(.07, 45), .05 + .22 * rise ** 1.5, .1 * (-1) ** s)
            for m in ch[:2]:
                put(t0, section(m, BAR + .05, 5, .3), .05)
            for e in (0, 3, 6):
                put(t0 + e * BEAT / 2, glock(ch[e % 3] + 24), .08, -.3)
        if intro and b == 3:                        # roll into the first drop
            for s in range(16):
                put(t0 + s * BEAT / 4, hiss(.07, 45), .04 + .2 * (s / 16) ** 1.5)
    for b in (0, 4, 15, 23):                        # cymbal + timpani on section starts
        put(b * BAR, hiss(2.2, 2.2), .22)
        put(b * BAR, drum(73.4, 1.0, 4), .5)
    out = out * .85 + .22 * np.stack([_reverb(out[:, 0], 5), _reverb(out[:, 1], 6)], 1)
    out *= np.clip((total - t) / 2.0, 0, 1)[:, None] ** .7
    out = np.tanh(out / np.abs(out).max() * 1.6) * .8
    return (out * 32767).astype(np.int16)


# ---------------------------------------------------------------- render
def base(srcs, td: Path):
    by = {p.stem.rsplit("_", 1)[-1]: p for p in srcs}
    td.mkdir(parents=True, exist_ok=True)
    n = len(SEGS)
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(lambda i: cut(by[SEGS[i][0]], i, td), range(n)))
    ff(*[a for i in range(n) for a in ("-i", td / f"v{i}.mp4")], "-filter_complex",
       "".join(f"[{i}:v]" for i in range(n)) + f"concat=n={n}:v=1[o]", "-map", "[o]",
       "-c:v", "libx264", "-crf", 10, "-preset", "veryfast", td / "base.mp4")


def grade_file(td: Path):
    """grade.json for film-colorist: our own cut list + the recipes kept in circus_grade.json."""
    g = json.loads((HERE / "circus_grade.json").read_text())
    g["video"] = str((td / "base.mp4").resolve())
    g["shots"] = [{"start": a, "end": b, "recipe": g["shots"].get(str(i), {}), "windows": []}
                  for i, (a, b) in enumerate(zip(CUTS, CUTS[1:]))]
    (td / "grade.json").write_text(json.dumps(g))
    return td / "grade.json"


def final(srcs, td: Path, out: Path):
    by = {p.stem.rsplit("_", 1)[-1]: p for p in srcs}
    n = len(SEGS)
    subprocess.run([sys.executable, COLORIST, "export", grade_file(td), "--out", td / "graded.mp4", "--force"], check=True)
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(lambda i: sound(by[SEGS[i][0]], i, td), range(n)))
    with wave.open(str(td / "bgm.wav"), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(bgm(TOTAL).tobytes())
    chain, pa = [], "0:a"
    for i in range(1, n):
        chain.append(f"[{pa}][{i}:a]acrossfade=d={XF}[x{i}]")
        pa = f"x{i}"
    chain.append(f"[{pa}]afade=t=out:st={TOTAL - .6:.3f}:d=0.6[o]")
    ff(*[a for i in range(n) for a in ("-i", td / f"a{i}.wav")], "-filter_complex", ";".join(chain),
       "-map", "[o]", td / "live.wav")
    ff("-i", td / "bgm.wav", "-i", td / "live.wav", "-filter_complex",
       f"[0:a]volume={BGM_LUFS - lufs(td / 'bgm.wav'):.2f}dB[b];[b][1:a]amix=inputs=2:normalize=0[o]",
       "-map", "[o]", "-c:a", "pcm_f32le", td / "mix.wav")
    title(td / "t.png")
    out.parent.mkdir(parents=True, exist_ok=True)
    ff("-i", td / "graded.mp4", "-loop", 1, "-framerate", FPS, "-t", f"{TITLE_END:.3f}", "-i", td / "t.png",
       "-i", td / "mix.wav", "-filter_complex",
       f"[1:v]format=rgba,fade=t=out:st={TITLE_END - .45:.3f}:d=0.4:alpha=1[t];"
       f"[0:v][t]overlay=eof_action=pass,fade=t=out:st={TOTAL - .8:.3f}:d=0.8,format=yuv420p[o]",
       "-map", "[o]", "-map", "2:a",
       "-af", f"volume={-13.7 - lufs(td / 'mix.wav'):.2f}dB,aresample=192000,"
       "alimiter=limit=0.72:level=false:attack=2:release=60,aresample=48000", "-t", f"{TOTAL:.3f}",
       "-c:v", "libx264", "-preset", "fast", "-crf", 19, "-maxrate", "16M", "-bufsize", "32M",
       "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
       "-c:a", "aac", "-b:a", "256k", "-ar", 48000, "-movflags", "+faststart", out)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=("base", "final"))
    ap.add_argument("clips", nargs="+", type=Path)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("-o", dest="out", type=Path, default=Path("output/circus.mp4"))
    a = ap.parse_args()
    print(base(a.clips, a.work) if a.stage == "base" else final(a.clips, a.work, a.out))
