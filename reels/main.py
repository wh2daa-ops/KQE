"""
Reels - 실행 진입점 (대사 없는 물리 시뮬레이션 숏폼 자동 생성/업로드)

  python -m reels.main --no-upload                 # 오늘 차례의 장면으로 영상만 생성
  python -m reels.main --scene color_battle --no-upload
  python -m reels.main                             # 생성 + 인스타그램 업로드
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

from .common import FPS, encode, postprocess
from .music import MELODIES
from .scenes.ball_multiply import BallMultiply
from .scenes.butterfly import Butterfly
from .scenes.chaos_game import ChaosGame
from .scenes.color_battle import ColorBattle
from .scenes.sky_runner import SkyRunner
from .scenes.power_split import PowerSplit
from .scenes.growing_ball import GrowingBall
from .scenes.marble_race import MarbleRace
from .scenes.pendulum_wave import PendulumWave
from .scenes.ring_escape import RingEscape
from .scenes.string_web import StringWeb

SCENES = {c.name: c for c in (RingEscape, ColorBattle, GrowingBall, BallMultiply, MarbleRace, PendulumWave, StringWeb, Butterfly, ChaosGame, SkyRunner, PowerSplit)}
ROTATION = ["ring_escape", "marble_race", "growing_ball", "ball_multiply", "color_battle", "string_web", "butterfly", "chaos_game", "sky_runner"]


MAX_SEC = 29.5   # 시뮬레이션 길이 상한
TARGET_SEC = 17.0  # 실제 영상 길이 목표: 지루한 중간 구간을 빨리 감아 맞춤
# 중간을 빨리 감아도 이야기가 깨지지 않는 물리 장면들 (나머지는 연출 타이밍이 정해져 있음)
COMPRESSIBLE = {"ring_escape", "growing_ball", "ball_multiply", "marble_race", "string_web"}


def pick_scene(name: str | None, day: dt.date, seed: int | None, tries: int = 150):
    name = name or ROTATION[day.toordinal() % len(ROTATION)]
    cls = SCENES[name]
    base = seed if seed is not None else int(day.strftime("%Y%m%d")) * 100
    for k in range(tries):
        sc = cls(base + k)
        if sc.simulate() and sc.n_frames / FPS <= getattr(sc, "max_sec", MAX_SEC):
            return sc, base + k
    raise RuntimeError(f"{name}: 조건을 만족하는 시드를 찾지 못했습니다")


def speed_ramp(sc, target: float = TARGET_SEC) -> None:
    """앞 1.5초와 클라이맥스 1.2초 전부터 끝까지는 정상 속도, 그 사이를 빨리 감아 target초로 맞춤.
    프레임·효과음·팝업 시각을 같은 함수로 옮기고, 화면에 표시하는 초는 sc.T로 바꿔 보여줌."""
    D = sc.n_frames / FPS
    if sc.name not in COMPRESSIBLE or D <= target:
        return
    climax = sc.audio.climax_time() or D * 0.85
    a, b = 1.5, max(1.6, climax - 1.2)
    b2 = target - (D - b)
    if b2 <= a + 1 or b <= a:
        return
    s = (b - a) / (b2 - a)
    T = lambda t: t if t < a else a + (t - a) / s if t < b else b2 + (t - b)
    Tinv = lambda u: u if u < a else a + (u - a) * s if u < b2 else b + (u - b2)
    sc.audio.events = [(T(t), *rest) for t, *rest in sc.audio.events]
    sc.popups = [(T(p[0]), *p[1:]) for p in getattr(sc, "popups", [])]
    n_new = int(round(T(D) * FPS))
    src = [min(sc.n_frames - 1, int(round(Tinv(j / FPS) * FPS))) for j in range(n_new)]
    orig_frames = sc.frames

    orig_n = sc.n_frames

    def frames():
        want = iter(src)
        nxt = next(want, None)
        sc.n_frames = orig_n          # 장면의 frames()는 원래 길이만큼 돌아야 함
        for i, fr in enumerate(orig_frames()):
            while nxt is not None and nxt == i:
                yield fr
                nxt = next(want, None)
            if nxt is None:
                break

    sc.frames = frames
    sc.T = T
    sc.n_frames = n_new
    print(f"[main] speed ramp: {D:.1f}s -> {n_new / FPS:.1f}s (middle x{s:.2f})")


def pick_melody(sc, day: dt.date, name: str | None) -> str | None:
    if not getattr(sc, "melody_ok", True):
        return None
    titles = list(MELODIES)
    return name or titles[(day.toordinal() // 2) % len(titles)]


def build_caption(sc, song: str | None) -> str:
    music = f"\n🎵 Every bounce plays the next note of {song}" if song else ""
    tags = ["#shorts"] + sc.hashtags[:3]          # 해시태그는 3~4개만: 많으면 오히려 분산
    return f"{sc.caption}{music}\n\n{' '.join(tags)}"


def build_title(sc, song: str | None) -> str:
    title = sc.hook.replace("\n", " ").rstrip(".…")
    if song:
        title += f" 🎵 {song}"
    return f"{title} #shorts"


def publish(video: Path, meta: dict, platforms: list[str]) -> None:
    for pf in platforms:
        if pf == "youtube":
            from .youtube import check_channel, upload_short
            check_channel(os.environ.get("YT_CHANNEL_HANDLE"))
            upload_short(video, meta["title"], meta["description"], meta["tags"])
        elif pf == "instagram":
            from .instagram import upload_reel
            upload_reel(video, meta["description"], thumb_offset_ms=meta["thumb_ms"])
        else:
            raise ValueError(f"알 수 없는 플랫폼: {pf}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="대사 없는 시뮬레이션 릴스 자동 생성/업로드")
    ap.add_argument("--scene", choices=list(SCENES), help="장면 (기본: 날짜별 순환)")
    ap.add_argument("--seed", type=int, help="시드 고정")
    ap.add_argument("--date", help="기준 날짜 YYYY-MM-DD (기본: 오늘 UTC)")
    ap.add_argument("--melody", choices=list(MELODIES), help="공 튀는 소리로 연주할 곡 (기본: 날짜별 순환)")
    ap.add_argument("--no-music", action="store_true", help="배경 비트 끄기")
    ap.add_argument("--no-upload", action="store_true", help="업로드하지 않음")
    ap.add_argument("--narrate", action="store_true", help="내레이션 넣기 (ElevenLabs, 지원하는 장면만)")
    ap.add_argument("--out", default="output", help="출력 폴더")
    ap.add_argument("--platforms", default=os.environ.get("REELS_PLATFORMS", "youtube"),
                    help="업로드할 곳, 쉼표로 구분: youtube,instagram (기본: REELS_PLATFORMS 또는 youtube)")
    a = ap.parse_args(argv)

    if a.narrate:
        os.environ["REELS_NARRATE"] = "1"
    day = dt.date.fromisoformat(a.date) if a.date else dt.datetime.now(dt.timezone.utc).date()
    t0 = time.time()
    sc, seed = pick_scene(a.scene, day, a.seed)
    speed_ramp(sc)
    sec = sc.n_frames / FPS
    print(f"[main] scene={sc.name} seed={seed} length={sec:.1f}s")

    out_dir = Path(a.out)
    stem = f"{day:%Y%m%d}_{sc.name}_{seed}"
    song = pick_melody(sc, day, a.melody)
    audio = sc.audio.render(sec, melody=MELODIES[song] if song else None, music=not a.no_music)
    print(f"[main] melody={song} climax={sc.audio.climax}")
    frames = sc.frames() if getattr(sc, "raw", False) else postprocess(sc.frames(), sc.audio, getattr(sc, "popups", []),
                                                                       n_frames=sc.n_frames)
    video = encode(frames, audio, out_dir / f"{stem}.mp4", sc.n_frames)
    caption = build_caption(sc, song)
    (out_dir / f"{stem}.txt").write_text(caption, encoding="utf-8")
    meta = {"title": build_title(sc, song), "description": caption,
            "tags": sc.hashtags + (["ballmusic"] if song else []), "thumb_ms": int(sec * 0.45 * 1000)}
    (out_dir / f"{stem}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[main] 영상 저장: {video} ({time.time() - t0:.0f}s 소요)")

    if a.no_upload:
        return 0
    publish(video, meta, [x.strip() for x in a.platforms.split(",") if x.strip()])
    return 0


if __name__ == "__main__":
    sys.exit(main())
