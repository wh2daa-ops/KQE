"""
KQE Reels - 실행 진입점

  python -m reels.main --demo --no-upload     # 합성 데이터로 영상만 생성
  python -m reels.main --no-upload            # 실제 데이터로 영상만 생성
  python -m reels.main                        # 생성 + 인스타그램 업로드
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

from .caption import build_caption
from .data_source import get_report
from .render import render, render_preview

KST = ZoneInfo("Asia/Seoul")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="52주 신고가 릴스 자동 생성/업로드")
    ap.add_argument("--demo", action="store_true", help="합성 데이터 사용 (네트워크 불필요)")
    ap.add_argument("--no-upload", action="store_true", help="업로드하지 않음")
    ap.add_argument("--force", action="store_true", help="오늘 거래일이 아니어도 업로드")
    ap.add_argument("--preview", action="store_true", help="검수용 PNG도 저장")
    ap.add_argument("--out", default="output", help="출력 폴더")
    ap.add_argument("--bgm", default="reels/assets/bgm.mp3", help="배경음악 (없으면 무음)")
    a = ap.parse_args(argv)

    report = get_report(demo=a.demo)
    today = dt.datetime.now(KST).date()
    print(f"[main] 기준일 {report.date} · 모드 {report.mode} · {len(report.picks)}종목")

    if not report.picks:
        print("[main] 해당 종목이 없어 영상을 만들지 않습니다.")
        return 0

    out_dir = Path(a.out)
    stem = f"reel_{report.date:%Y%m%d}"
    video = render(report, out_dir / f"{stem}.mp4", Path(a.bgm))
    caption = build_caption(report)
    (out_dir / f"{stem}.txt").write_text(caption, encoding="utf-8")
    (out_dir / f"{stem}.json").write_text(json.dumps({
        "date": str(report.date), "mode": report.mode,
        "picks": [{k: v for k, v in p.__dict__.items() if k != "history"} for p in report.picks],
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[main] 영상 저장: {video}")
    if a.preview:
        for p in render_preview(report, out_dir / f"{stem}.png", [2.5, 5.8, 15.0]):
            print(f"[main] 미리보기: {p}")

    if a.no_upload:
        return 0
    if report.date != today and not a.force and not a.demo:
        print(f"[main] 오늘({today})은 거래일이 아니거나 데이터가 아직 없습니다 → 업로드 건너뜀")
        return 0
    if a.demo and not a.force:
        print("[main] 데모 데이터는 --force 없이는 업로드하지 않습니다.")
        return 0

    from .instagram import upload_reel
    upload_reel(video, caption)
    return 0


if __name__ == "__main__":
    sys.exit(main())
