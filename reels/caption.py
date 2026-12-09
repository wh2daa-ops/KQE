"""KQE Reels - caption.py: 인스타그램 캡션/해시태그 생성."""

from __future__ import annotations

from .data_source import Report
from .render import MAX_PICKS, WEEKDAY, pct

HASHTAGS = ["#52주신고가", "#신고가", "#주식", "#코스피", "#KOSPI200",
            "#주식공부", "#국내주식", "#돌파매매", "#주식투자", "#오늘의주식"]


def build_caption(r: Report) -> str:
    head = f"📈 {r.date:%m/%d}({WEEKDAY[r.date.weekday()]}) "
    if r.mode == "breakout":
        head += f"52주 신고가 돌파 {len(r.picks)}종목"
    else:
        head += f"신고가 돌파 종목 없음 → 52주 고가 3% 이내 임박 {len(r.picks)}종목"

    lines = [head, ""]
    for i, p in enumerate(r.picks[:10], 1):
        star = "🔥 " if i <= MAX_PICKS else ""
        lines.append(f"{i}. {star}{p.name} {p.close:,.0f}원 ({pct(p.change_pct)})")
    if len(r.picks) > 10:
        lines.append(f"…외 {len(r.picks) - 10}종목")
    lines += [
        "",
        f"기준: {r.universe_name} · 종가가 직전 252거래일 최고 종가 돌파 · 20일 평균 거래대금 20억 이상",
        "매일 장 마감 후 자동 업데이트됩니다. 팔로우해 두세요!",
        "",
        "※ 정보 제공 목적이며 투자 권유가 아닙니다.",
        "",
        " ".join(HASHTAGS),
    ]
    return "\n".join(lines)[:2200]  # 인스타그램 캡션 최대 2,200자
