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
from .scenes.growing_ball import GrowingBall
from .scenes.marble_race import MarbleRace
from .scenes.pendulum_wave import PendulumWave
from .scenes.ring_escape import RingEscape
from .scenes.string_web import StringWeb

SCENES = {c.name: c for c in (RingEscape, ColorBattle, GrowingBall, BallMultiply, MarbleRace, PendulumWave, StringWeb, Butterfly, ChaosGame, SkyRunner)}
ROTATION = ["ring_escape", "marble_race", "growing_ball", "ball_multiply", "color_battle", "pendulum_wave", "string_web", "butterfly", "chaos_game", "sky_runner"]


MAX_SEC = 29.5   # 릴스 30초 이내


def pick_scene(name: str | None, day: dt.date, seed: int | None, tries: int = 150):
    name = name or ROTATION[day.toordinal() % len(ROTATION)]
    cls = SCENES[name]
    base = seed if seed is not None else int(day.strftime("%Y%m%d")) * 100
    for k in range(tries):
        sc = cls(base + k)
        if sc.simulate() and sc.n_frames / FPS <= MAX_SEC:
            return sc, base + k
    raise RuntimeError(f"{name}: 조건을 만족하는 시드를 찾지 못했습니다")


def pick_melody(sc, day: dt.date, name: str | None) -> str | None:
    if not getattr(sc, "melody_ok", True):
        return None
    titles = list(MELODIES)
    return name or titles[(day.toordinal() // 2) % len(titles)]


def build_caption(sc, song: str | None) -> str:
    music = f"\n🎵 Every bounce plays the next note of {song}" if song else ""
    tags = sc.hashtags + ["#ballmusic", "#satisfyingmusic"] if song else sc.hashtags
    return f"{sc.caption}{music}\n\n{' '.join(tags)}"


def build_title(sc, song: str | None) -> str:
    title = sc.hook.rstrip(".…")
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
    ap.add_argument("--out", default="output", help="출력 폴더")
    ap.add_argument("--platforms", default=os.environ.get("REELS_PLATFORMS", "youtube"),
                    help="업로드할 곳, 쉼표로 구분: youtube,instagram (기본: REELS_PLATFORMS 또는 youtube)")
    a = ap.parse_args(argv)

    day = dt.date.fromisoformat(a.date) if a.date else dt.datetime.now(dt.timezone.utc).date()
    t0 = time.time()
    sc, seed = pick_scene(a.scene, day, a.seed)
    sec = sc.n_frames / FPS
    print(f"[main] scene={sc.name} seed={seed} length={sec:.1f}s")

    out_dir = Path(a.out)
    stem = f"{day:%Y%m%d}_{sc.name}_{seed}"
    song = pick_melody(sc, day, a.melody)
    audio = sc.audio.render(sec, melody=MELODIES[song] if song else None, music=not a.no_music)
    print(f"[main] melody={song} climax={sc.audio.climax}")
    frames = sc.frames() if getattr(sc, "raw", False) else postprocess(sc.frames(), sc.audio, getattr(sc, "popups", []))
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
