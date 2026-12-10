"""
Reels - youtube.py
YouTube Data API v3로 쇼츠 업로드 (resumable upload).

인증 (둘 중 하나)
  A) 장기 자동화용: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN
     (youtube.upload + youtube.readonly 범위로 발급한 OAuth 리프레시 토큰)
  B) 단발성: YT_ACCESS_TOKEN (1시간 유효)
  둘 다 없으면 Authorization 헤더 없이 요청한다 (프록시가 토큰을 넣어주는 환경용).

선택
  YT_CHANNEL_HANDLE  예: @만물공작소-f6s — 지정하면 업로드 전에 토큰의 채널과 일치하는지 확인
  YT_PRIVACY         public(기본) | unlisted | private
"""

from __future__ import annotations

import os
import time
import urllib.parse
from pathlib import Path

import requests

API = "https://www.googleapis.com/youtube/v3"
UPLOAD = "https://www.googleapis.com/upload/youtube/v3/videos"


class YouTubeError(RuntimeError):
    pass


def _token() -> str | None:
    if os.environ.get("YT_ACCESS_TOKEN"):
        return os.environ["YT_ACCESS_TOKEN"]
    cid, sec, ref = (os.environ.get(k) for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"))
    if cid and sec and ref:
        r = requests.post("https://oauth2.googleapis.com/token", data={
            "client_id": cid, "client_secret": sec, "refresh_token": ref,
            "grant_type": "refresh_token"}, timeout=30)
        if r.status_code != 200:
            raise YouTubeError(f"토큰 갱신 실패 {r.status_code}: {r.text[:300]}")
        return r.json()["access_token"]
    return None


def _headers(extra: dict | None = None) -> dict:
    h = dict(extra or {})
    tok = _token()
    if tok:
        h["Authorization"] = f"Bearer {tok}"
    return h


def my_channel() -> dict:
    r = requests.get(f"{API}/channels", params={"part": "snippet,status", "mine": "true"},
                     headers=_headers(), timeout=30)
    if r.status_code != 200:
        raise YouTubeError(f"채널 조회 실패 {r.status_code}: {r.text[:300]}")
    items = r.json().get("items", [])
    if not items:
        raise YouTubeError("이 토큰에 연결된 채널이 없습니다")
    return items[0]


def _norm(handle: str) -> str:
    return urllib.parse.unquote(handle).lstrip("@").lower()


def check_channel(expected_handle: str | None) -> dict:
    ch = my_channel()
    custom = ch["snippet"].get("customUrl", "")
    if expected_handle and _norm(custom) != _norm(expected_handle):
        raise YouTubeError(f"토큰의 채널({custom or ch['snippet']['title']})이 "
                           f"지정한 채널({expected_handle})과 다릅니다")
    return ch


def upload_short(video: Path, title: str, description: str, tags: list[str],
                 privacy: str | None = None, category: str = "24") -> dict:
    privacy = privacy or os.environ.get("YT_PRIVACY", "public")
    if "#shorts" not in (title + description).lower():
        description += "\n\n#Shorts"
    body = {
        "snippet": {"title": title[:100], "description": description[:5000],
                    "tags": [t.lstrip("#") for t in tags][:30], "categoryId": category},
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False,
                   "embeddable": True},
    }
    data = video.read_bytes()
    r = requests.post(UPLOAD, params={"uploadType": "resumable", "part": "snippet,status"},
                      json=body, headers=_headers({
                          "X-Upload-Content-Type": "video/mp4",
                          "X-Upload-Content-Length": str(len(data))}), timeout=60)
    if r.status_code != 200 or "Location" not in r.headers:
        raise YouTubeError(f"업로드 세션 생성 실패 {r.status_code}: {r.text[:500]}")
    loc = r.headers["Location"]
    for attempt in range(4):
        up = requests.put(loc, data=data, headers=_headers({"Content-Type": "video/mp4"}), timeout=600)
        if up.status_code in (200, 201):
            v = up.json()
            print(f"[yt] uploaded https://youtube.com/shorts/{v['id']} ({v['status']['privacyStatus']})")
            return v
        if up.status_code >= 500:
            time.sleep(2 ** attempt * 3)
            continue
        raise YouTubeError(f"업로드 실패 {up.status_code}: {up.text[:500]}")
    raise YouTubeError("업로드 재시도 초과")
