"""
KQE Reels - instagram.py
Instagram Graph API로 릴스 업로드 (resumable upload: 영상 공개 URL 호스팅 불필요).

필요 환경변수
  IG_USER_ID       인스타그램 프로페셔널(비즈니스/크리에이터) 계정 ID
  IG_ACCESS_TOKEN  instagram_content_publish 권한이 있는 장기 액세스 토큰
선택
  IG_GRAPH_HOST    기본 graph.facebook.com (Instagram 로그인 토큰이면 graph.instagram.com)
  IG_API_VERSION   기본 v21.0
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import requests


class InstagramError(RuntimeError):
    pass


def _env(name: str, default: str | None = None) -> str:
    v = os.environ.get(name, default)
    if not v:
        raise InstagramError(f"환경변수 {name} 가 없습니다")
    return v


def _check(resp: requests.Response) -> dict:
    try:
        data = resp.json()
    except ValueError:
        data = {"raw": resp.text}
    if resp.status_code >= 400 or "error" in data:
        raise InstagramError(f"{resp.status_code}: {data}")
    return data


def upload_reel(video: Path, caption: str, thumb_offset_ms: int = 3500,
                poll_sec: int = 10, timeout_sec: int = 600) -> str:
    user_id = _env("IG_USER_ID")
    token = _env("IG_ACCESS_TOKEN")
    host = _env("IG_GRAPH_HOST", "graph.facebook.com")
    ver = _env("IG_API_VERSION", "v21.0")
    base = f"https://{host}/{ver}"

    # 1) 업로드 컨테이너 생성
    c = _check(requests.post(f"{base}/{user_id}/media", data={
        "media_type": "REELS",
        "upload_type": "resumable",
        "caption": caption,
        "share_to_feed": "true",
        "thumb_offset": str(thumb_offset_ms),
        "access_token": token,
    }, timeout=60))
    container = c["id"]
    upload_uri = c.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{ver}/{container}"
    print(f"[ig] container {container}")

    # 2) 영상 바이트 업로드
    data = video.read_bytes()
    _check(requests.post(upload_uri, headers={
        "Authorization": f"OAuth {token}",
        "offset": "0",
        "file_size": str(len(data)),
    }, data=data, timeout=300))
    print(f"[ig] uploaded {len(data) / 1e6:.1f} MB")

    # 3) 처리 완료 대기
    deadline = time.time() + timeout_sec
    while True:
        s = _check(requests.get(f"{base}/{container}", params={
            "fields": "status_code,status", "access_token": token}, timeout=30))
        code = s.get("status_code")
        print(f"[ig] status {code}")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise InstagramError(f"처리 실패: {s}")
        if time.time() > deadline:
            raise InstagramError("처리 대기 시간 초과")
        time.sleep(poll_sec)

    # 4) 게시
    pub = _check(requests.post(f"{base}/{user_id}/media_publish", data={
        "creation_id": container, "access_token": token}, timeout=60))
    media_id = pub["id"]
    print(f"[ig] published media {media_id}")
    return media_id
