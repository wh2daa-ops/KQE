"""
이미 렌더링된 영상 업로드: python -m reels.upload output/20261210_ring_escape_*.mp4 [--platforms youtube]
같은 이름의 .json(제목·설명·태그)을 함께 읽는다.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .main import publish


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("videos", nargs="+")
    ap.add_argument("--platforms", default=os.environ.get("REELS_PLATFORMS", "youtube"))
    a = ap.parse_args(argv)
    for v in a.videos:
        v = Path(v)
        meta = json.loads(v.with_suffix(".json").read_text(encoding="utf-8"))
        print(f"[upload] {v.name}: {meta['title']}")
        publish(v, meta, [x.strip() for x in a.platforms.split(",") if x.strip()])
    return 0


if __name__ == "__main__":
    sys.exit(main())
