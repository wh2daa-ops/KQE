"""
시사 해설 숏폼: "삼권분립이 무너지면 내 하루는?"
1막(가상 시나리오, 어두운 화면) → 2막(실제 역사, 종이색 화면) → 3막(원리, 남색 화면) → 첫 장면으로 반복.
역사 사실은 판결·결정 날짜까지 확인된 것만 씀:
- 인혁당 재건위 사건: 1975.4.9 대법원 판결 18시간 만에 8명 사형 집행, 2007.1.23 재심 무죄 (서울중앙지법)
- 긴급조치 9호(1975.5.13): 헌법 비판 시 영장 없이 체포·구금, 2013.3.21 헌법재판소 전원일치 위헌
"""

from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from ..common import FPS, SR, W, H, _reverb, ease_back, ease_out

SS = 2
FB = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FR = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
_fc: dict = {}


def F(size, bold=True):
    k = (int(size), bold)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(FB if bold else FR, int(size), index=1)
    return _fc[k]


ACT1 = dict(field=(15, 17, 23), ink=(240, 240, 245), sub=(150, 155, 170), acc=(235, 64, 72))
ACT2 = dict(field=(236, 229, 214), ink=(28, 26, 24), sub=(110, 100, 88), acc=(168, 28, 32))
ACT3 = dict(field=(12, 24, 52), ink=(245, 246, 250), sub=(160, 175, 210), acc=(240, 192, 84))

# (시작, 끝, 장면 이름)
SEGS = [
    (0.0, 3.6, "hook"),
    (3.6, 8.8, "news"),
    (8.8, 14.2, "chat"),
    (14.2, 19.4, "arrest"),
    (19.4, 25.0, "court"),
    (25.0, 28.4, "turn"),
    (28.4, 34.6, "h_court"),
    (34.6, 40.4, "h_decree"),
    (40.4, 46.2, "principle"),
    (46.2, 50.6, "close"),
]
T_END = SEGS[-1][1]

# 내레이션 (숫자는 읽는 그대로 한글로 적어야 정확히 읽음). 장면 길이는 목소리 길이에 맞춰 늘어남
NARRATION = {
    "hook": "삼권분립이 무너지면, 내 하루는 어떻게 될까요?",
    "news": "아침 일곱 시. 자는 동안 법이 바뀌었습니다. 반대할 국회가 없으니까요.",
    "chat": "오전 아홉 시 반. 단톡방에 올린 농담 한 줄이, 증거가 됩니다.",
    "arrest": "저녁 여섯 시. 경찰이 찾아옵니다. 영장이요? 필요 없답니다.",
    "court": "밤 아홉 시. 억울해서 소송을 냈지만, 판사도 같은 편입니다. 기각.",
    "turn": "과장 같나요? 실제로 있었던 일입니다.",
    "h_court": "천구백칠십오년 사월 구일. 대법원 판결 열여덟 시간 만에, 여덟 명의 사형이 집행됐습니다. "
               "삼십이 년 뒤 재심에서, 전원 무죄가 선고됐습니다.",
    "h_decree": "같은 해 오월, 긴급조치 구호. 헌법을 비판하면 영장 없이 체포됐습니다. "
                "이천십삼년, 헌법재판소는 전원일치로 위헌을 결정했습니다.",
    "principle": "그래서 권력을 세 갈래로 나눴습니다. 국회는 법을 만들고, 정부는 집행하고, 법원은 심판합니다. "
                 "서로를 멈춰 세울 수 있도록.",
    "close": "누가 권력을 잡든, 이 기둥만은 지켜야 합니다. 가장 무서웠던 장면은 무엇이었나요?",
}
VOICE_LEAD = 0.25      # 장면 시작 후 목소리가 들어가는 시점
VOICE_TAIL = 0.55      # 목소리가 끝난 뒤 다음 장면까지 여유
LOOP = 0.5


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


class Frame:
    """2배 해상도로 그리고 축소 (안티앨리어싱). 좌표는 1080x1920 기준."""

    def __init__(self, field):
        self.img = Image.new("RGB", (W * SS, H * SS), field)
        self.d = ImageDraw.Draw(self.img)

    def text(self, x, y, s, size, fill, bold=True, anchor="mm", spacing=1.18):
        lines = s.split("\n")
        gap = size * spacing
        y0 = y - gap * (len(lines) - 1) / 2 if anchor[1] == "m" else y
        for i, ln in enumerate(lines):
            self.d.text((x * SS, (y0 + i * gap) * SS), ln, font=F(size * SS, bold), fill=fill, anchor=anchor)

    def rrect(self, x0, y0, x1, y1, r, fill=None, outline=None, width=0):
        self.d.rounded_rectangle((x0 * SS, y0 * SS, x1 * SS, y1 * SS), r * SS, fill=fill, outline=outline,
                                 width=int(width * SS))

    def rect(self, x0, y0, x1, y1, fill):
        self.d.rectangle((x0 * SS, y0 * SS, x1 * SS, y1 * SS), fill=fill)

    def paste(self, im: Image.Image, cx, cy, scale=1.0, rot=0.0):
        if scale <= 0.01:
            return
        w, h = im.size
        im2 = im.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.BICUBIC)
        if rot:
            im2 = im2.rotate(rot, Image.BICUBIC, expand=True)
        self.img.paste(im2, (int(cx * SS - im2.size[0] / 2), int(cy * SS - im2.size[1] / 2)), im2)

    def out(self):
        return self.img.reduce(SS)


def card(w, h, draw_fn, fill=(248, 248, 250), radius=36):
    """카드 한 장을 투명 배경 RGBA(2배 해상도)로 미리 그려 둠."""
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), radius * SS, fill=fill)
    draw_fn(d, lambda v: v * SS)
    return im


def typed(s: str, k: float) -> str:
    n = int(round(len(s) * clamp(k)))
    return s[:n]


class PowerSplit:
    name = "power_split"
    melody_ok = False
    raw = True
    max_sec = 90.0          # 스토리형 해설: 내레이션 길이에 따라 50~70초
    hashtags = ["#삼권분립", "#시사", "#민주주의", "#역사"]
    hook = "삼권분립이 무너지면\n내 하루는?"
    caption = ("판사·국회·대통령이 모두 한 사람 편이 되면, 평범한 내 하루는 어떻게 바뀔까?\n"
               "가상 시나리오와, 실제로 있었던 일 (1975년 인혁당 재건위 사건 · 긴급조치 9호).\n"
               "특정 정당·인물과 무관합니다. 가장 무서웠던 장면은? 댓글로 👇")

    def __init__(self, seed: int, narrate: bool | None = None):
        import os
        self.seed = seed
        self.narrate = narrate if narrate is not None else os.environ.get("REELS_NARRATE") == "1"
        self.segs = list(SEGS)
        self.voice = {}
        if self.narrate:
            self.caption = self.caption + "\n🔊 내레이션은 AI 음성(Supertonic)입니다."

    def simulate(self) -> bool:
        if self.narrate:
            self._load_voice()
        self.t_end = self.segs[-1][1]
        self.n_frames = int(self.t_end * FPS)
        self.audio = _Sound(self)
        self._cards()
        return True

    def _load_voice(self, synth=None):
        """장면별 내레이션을 만들고, 목소리가 다 들어가도록 장면 길이를 다시 잡음."""
        from .. import tts
        synth = synth or (lambda text: tts.load(tts.synth(text), SR))
        t = 0.0
        segs = []
        for a, b, name in SEGS:
            clip = synth(NARRATION[name])
            self.voice[name] = clip
            dur = max(b - a, VOICE_LEAD + len(clip) / SR + VOICE_TAIL)
            segs.append((t, t + dur, name))
            t += dur
        self.segs = segs

    # ------------------------------------------------------------ assets
    def _cards(self):
        dark, sub, red = (25, 26, 32), (120, 124, 135), (220, 50, 60)

        def news(d, s):
            d.rounded_rectangle((s(40), s(40), s(130), s(130)), s(22), fill=(30, 90, 200))
            d.text((s(85), s(85)), "N", font=F(s(54)), fill="white", anchor="mm")
            d.text((s(160), s(62)), "뉴스 속보 · 방금", font=F(s(32), False), fill=sub, anchor="lm")
            d.text((s(160), s(110)), "새벽 3시, 국회 통과", font=F(s(40)), fill=dark, anchor="lm")
            d.text((s(40), s(200)), "'정부 비판 처벌법'", font=F(s(64)), fill=red, anchor="lm")
            d.text((s(40), s(275)), "찬성 300 · 반대 0 · 토론 없음", font=F(s(38), False), fill=dark, anchor="lm")
        self.c_news = card(900, 340, news)

        def ruling(d, s):
            d.text((s(450), s(80)), "판 결", font=F(s(60)), fill=dark, anchor="mm")
            d.line((s(60), s(140), s(840), s(140)), fill=(200, 200, 205), width=s(3))
            rows = [("사 건", "부당 체포 손해배상"), ("원 고", "나"), ("피 고", "국가")]
            for i, (a, b) in enumerate(rows):
                y = s(200 + i * 70)
                d.text((s(70), y), a, font=F(s(38), False), fill=sub, anchor="lm")
                d.text((s(230), y), b, font=F(s(40)), fill=dark, anchor="lm")
            d.text((s(70), s(440)), "주 문", font=F(s(38), False), fill=sub, anchor="lm")
            d.text((s(230), s(440)), "원고의 청구를", font=F(s(44)), fill=dark, anchor="lm")
            d.text((s(230), s(505)), "기각한다.", font=F(s(44)), fill=dark, anchor="lm")
        self.c_ruling = card(900, 580, ruling)

        st = Image.new("RGBA", (440 * SS, 220 * SS), (0, 0, 0, 0))
        dd = ImageDraw.Draw(st)
        dd.rounded_rectangle((8 * SS, 8 * SS, 432 * SS, 212 * SS), 26 * SS, outline=(215, 30, 40), width=14 * SS)
        dd.text((220 * SS, 112 * SS), "기 각", font=F(120 * SS), fill=(215, 30, 40), anchor="mm")
        self.c_stamp = st

    # ------------------------------------------------------------ drawing helpers
    def _chip(self, fr, label, k, pal):
        x = 70 - 300 * (1 - ease_out(k))
        fr.rrect(x, 150, x + 330, 250, 50, fill=(40, 42, 52))
        fr.text(x + 165, 200, label, 56, pal["ink"])
        fr.text(x + 360, 200, "가상 시나리오", 32, pal["sub"], bold=False, anchor="lm")

    def _caption(self, fr, s, k, pal, y=1330, size=84, color=None):
        """큰 자막: 글자가 빠르게 타이핑되듯 나타남."""
        fr.text(W / 2, y, typed(s, k), size, color or pal["ink"])

    def _note(self, fr, s, pal, y=1560):
        fr.text(W / 2, y, s, 30, pal["sub"], bold=False)

    def _pillars(self, fr, t, mode, pal):
        """mode: 'three' 세 기둥 / 'merge' 하나로 합쳐짐 / 'roles' 역할과 견제 화살표"""
        base_y, top_y = 1180, 640
        xs = [250, 540, 830]
        labels = ["입법", "행정", "사법"]
        roles = ["국회\n법을 만들고", "정부\n집행하고", "법원\n심판한다"]
        m = 0.0
        if mode == "merge":
            m = ease_out(clamp((t - 1.2) / 0.7))
        for i, x in enumerate(xs):
            xx = x + (540 - x) * m
            w = 150 + (1 if i == 1 else 0) * 0
            col = pal["ink"] if m < 0.95 else pal["acc"]
            if mode == "merge" and m >= 0.95 and i != 1:
                continue
            ww = w + (130 if (m >= 0.95 and i == 1) else 0)
            fr.rect(xx - ww / 2 - 22, top_y - 40, xx + ww / 2 + 22, top_y, col)        # 머리
            fr.rect(xx - ww / 2, top_y, xx + ww / 2, base_y, col)                      # 기둥
            for g in range(1, 4):                                                       # 홈
                gx = xx - ww / 2 + ww * g / 4
                fr.rect(gx - 4, top_y + 20, gx + 4, base_y - 20, (pal["field"]))
            fr.rect(xx - ww / 2 - 30, base_y, xx + ww / 2 + 30, base_y + 40, col)      # 받침
            if m < 0.5:
                lab = labels[i] if mode != "roles" else roles[i]
                fr.text(xx, base_y + 110 if mode != "roles" else base_y + 140, lab,
                        52 if mode != "roles" else 44, pal["ink"] if mode != "roles" else pal["acc"])
        if mode == "merge" and m >= 0.95:
            fr.text(540, base_y + 110, "한 사람", 64, pal["acc"])
        if mode == "roles":
            k = ease_out(clamp((t - 0.6) / 0.6))
            for a, b in ((250, 540), (540, 830)):
                y = 900
                x0, x1 = a + 95, a + 95 + (b - a - 190) * k
                if k > 0.05:
                    fr.d.line((x0 * SS, y * SS, x1 * SS, y * SS), fill=pal["ink"], width=6 * SS)
                    for xe, sgn in ((x0, 1), (x1, -1)):
                        fr.d.polygon([(xe * SS, y * SS), ((xe + 22 * sgn) * SS, (y - 14) * SS),
                                      ((xe + 22 * sgn) * SS, (y + 14) * SS)], fill=pal["ink"])
            if k > 0.9:
                fr.text(395, 860, "견제", 34, pal["sub"], bold=False)
                fr.text(685, 860, "견제", 34, pal["sub"], bold=False)

    # ------------------------------------------------------------ scenes
    def _scene(self, name, t, dur):
        if name == "hook":
            fr = Frame(ACT1["field"])
            fr.text(W / 2, 330, "삼권분립이 무너지면\n내 하루는?", 100, ACT1["ink"])
            self._pillars(fr, t, "merge", ACT1)
            if t > 2.0:
                fr.text(W / 2, 1480, "대통령 · 국회 · 법원이\n모두 한 사람 편이 된다면", 50, ACT1["sub"], bold=False)
            return fr, ACT1
        if name == "news":
            fr = Frame(ACT1["field"])
            self._chip(fr, "07:00", t / 0.4, ACT1)
            fr.paste(self.c_news, W / 2, 640, ease_back(clamp((t - 0.3) / 0.35)))
            self._caption(fr, "법은 자는 동안\n바뀝니다", (t - 1.1) / 0.6, ACT1)
            if t > 2.4:
                fr.text(W / 2, 1490, "반대할 국회가 없으니까", 46, ACT1["acc"])
            self._note(fr, "※ 가상 시나리오 · 특정 정당·인물과 무관", ACT1, y=1620)
            return fr, ACT1
        if name == "chat":
            fr = Frame(ACT1["field"])
            self._chip(fr, "09:30", t / 0.4, ACT1)
            fr.rrect(90, 330, 990, 1010, 36, fill=(178, 199, 218))
            fr.text(540, 380, "회사 동기방 (5)", 36, (40, 50, 60))
            if t > 0.3:
                fr.text(130, 470, "박대리", 30, (60, 70, 80), bold=False, anchor="lm")
                deleted = t > 2.6
                msg = "어젯밤 그 법 좀\n너무하지 않냐 ㅋㅋ" if not deleted else "삭제된 메시지입니다."
                h = 200 if not deleted else 110
                fr.rrect(130, 500, 730, 500 + h, 26, fill=(255, 255, 255))
                fr.text(160, 530, msg, 44, (25, 26, 32) if not deleted else (150, 150, 158), bold=not deleted,
                        anchor="la")
            if t > 1.2:
                fr.rrect(560, 760 - 40 * ease_out(clamp((t - 1.2) / 0.3)) + 40, 950, 850, 26, fill=(255, 233, 0))
                fr.text(755, 805, "ㅋㅋㅋ 인정", 44, (25, 26, 32))
            if t > 3.2:
                fr.rrect(220, 900, 860, 970, 35, fill=(150, 170, 190))
                fr.text(540, 935, "박대리님이 나갔습니다.", 34, (250, 250, 252), bold=False)
            self._caption(fr, "농담 한 줄도\n증거가 됩니다", (t - 1.6) / 0.6, ACT1)
            self._note(fr, "※ 가상 시나리오 · 특정 정당·인물과 무관", ACT1, y=1620)
            return fr, ACT1
        if name == "arrest":
            fr = Frame(ACT1["field"])
            self._chip(fr, "18:00", t / 0.4, ACT1)
            lines = [(0.3, "left", "경찰입니다.\n잠깐 같이 가시죠."), (1.3, "right", "영장 있으세요?"),
                     (2.3, "left", "필요 없습니다.")]
            y = 380
            for t0, side, s in lines:
                if t < t0:
                    break
                k = ease_out(clamp((t - t0) / 0.25))
                nlines = s.count("\n") + 1
                h = 60 + 62 * nlines
                if side == "left":
                    fr.rrect(90, y, 760, y + h, 30, fill=(48, 50, 62))
                    fr.text(130, y + 30, s, 50, ACT1["ink"] if s != "필요 없습니다." else ACT1["acc"], anchor="la")
                else:
                    fr.rrect(400, y, 990, y + h, 30, fill=(70, 110, 220))
                    fr.text(440, y + 30, s, 50, (255, 255, 255), anchor="la")
                y += h + 40 * k
            self._caption(fr, "영장은\n형식이 됩니다", (t - 2.9) / 0.5, ACT1)
            if t > 3.9:
                fr.text(W / 2, 1490, "막아 줄 법원이 없으니까", 46, ACT1["acc"])
            self._note(fr, "※ 가상 시나리오 · 특정 정당·인물과 무관", ACT1, y=1620)
            return fr, ACT1
        if name == "court":
            fr = Frame(ACT1["field"])
            self._chip(fr, "21:00", t / 0.4, ACT1)
            fr.paste(self.c_ruling, W / 2, 680, ease_back(clamp((t - 0.3) / 0.35)))
            if t > 1.5:
                k = clamp((t - 1.5) / 0.18)
                sc = 2.4 - 1.4 * k
                fr.paste(self.c_stamp, 760, 1035, sc * 0.75, rot=-12)
            self._caption(fr, "판사까지 같은 편이면\n억울해도 갈 곳이 없습니다", (t - 2.2) / 0.8, ACT1, size=72)
            self._note(fr, "※ 가상 시나리오 · 특정 정당·인물과 무관", ACT1, y=1620)
            return fr, ACT1
        if name == "turn":
            fr = Frame((0, 0, 0))
            if t < 1.6:
                fr.text(W / 2, 900, "과장 같나요?", 96, (235, 235, 240))
            else:
                k = ease_out(clamp((t - 1.6) / 0.4))
                fr.text(W / 2, 860, "실제로", 110, tuple(int(c * k) for c in (255, 255, 255)))
                fr.text(W / 2, 1000, "있었던 일입니다", 96, tuple(int(c * k) for c in (240, 70, 78)))
            return fr, ACT1
        if name == "h_court":
            p = ACT2
            fr = Frame(p["field"])
            fr.text(W / 2, 300, "1975. 4. 9", 120, p["ink"])
            fr.text(W / 2, 430, "인혁당 재건위 사건", 54, p["sub"])
            fr.rect(140, 500, 940, 504, p["sub"])
            self._caption(fr, "대법원 판결\n18시간 만에", (t - 0.5) / 0.6, p, y=680, size=92)
            if t > 1.6:
                fr.text(W / 2, 950, "8명 사형 집행", 110, p["acc"])
            if t > 3.2:
                k = ease_out(clamp((t - 3.2) / 0.4))
                fr.rrect(140, 1150, 940, 1350, 24, fill=(255, 252, 245), outline=p["ink"], width=3)
                fr.text(W / 2, 1210, "32년 뒤 재심", 50, p["sub"])
                fr.text(W / 2, 1290, "전원 무죄", 76, p["ink"])
            fr.text(W / 2, 1560, "출처: 서울중앙지법 재심 판결 (2007. 1. 23)", 30, p["sub"], bold=False)
            return fr, p
        if name == "h_decree":
            p = ACT2
            fr = Frame(p["field"])
            fr.text(W / 2, 300, "1975. 5. 13", 120, p["ink"])
            fr.text(W / 2, 430, "긴급조치 9호", 54, p["sub"])
            fr.rect(140, 500, 940, 504, p["sub"])
            self._caption(fr, "헌법을 비판하면", (t - 0.4) / 0.5, p, y=650, size=86)
            if t > 1.3:
                fr.text(W / 2, 800, "영장 없이", 120, p["acc"])
                fr.text(W / 2, 940, "체포 · 구금", 100, p["acc"])
            if t > 3.0:
                fr.rrect(140, 1150, 940, 1350, 24, fill=(255, 252, 245), outline=p["ink"], width=3)
                fr.text(W / 2, 1210, "38년 뒤 헌법재판소", 50, p["sub"])
                fr.text(W / 2, 1290, "전원일치 위헌", 76, p["ink"])
            fr.text(W / 2, 1560, "출처: 헌법재판소 결정 (2013. 3. 21)", 30, p["sub"], bold=False)
            return fr, p
        if name == "principle":
            p = ACT3
            fr = Frame(p["field"])
            fr.text(W / 2, 330, "그래서 권력을\n셋으로 나눴습니다", 92, p["ink"])
            self._pillars(fr, t, "roles", p)
            self._caption(fr, "서로를 멈춰 세울 수 있도록", (t - 2.0) / 0.6, p, y=1500, size=58, color=p["acc"])
            return fr, p
        if name == "close":
            p = ACT3
            fr = Frame(p["field"])
            self._pillars(fr, 9, "roles", p)
            fr.text(W / 2, 330, "누가 권력을 잡든\n이 기둥은 지켜야 합니다", 80, p["ink"])
            if t > 1.0:
                fr.rrect(150, 1440, 930, 1560, 60, fill=p["acc"])
                fr.text(W / 2, 1500, "가장 무서웠던 장면은? 댓글로", 44, (20, 24, 40))
            return fr, p
        raise ValueError(name)

    def frames(self):
        first = None
        n_loop = int(LOOP * FPS)
        for f in range(self.n_frames):
            t = f / FPS
            for a, b, name in self.segs:
                if a <= t < b:
                    break
            fr, _ = self._scene(name, t - a, b - a)
            img = fr.out()
            # 도장 찍힐 때 화면 흔들림
            if name == "court" and 1.68 <= t - a < 2.0:
                amp = 22 * math.exp(-(t - a - 1.68) * 14)
                moved = Image.new("RGB", (W, H), ACT1["field"])
                moved.paste(img, (int(amp * math.sin(t * 90)), int(amp * math.cos(t * 70))))
                img = moved
            if name == "hook" and 1.85 <= t < 2.2:
                amp = 16 * math.exp(-(t - 1.85) * 12)
                moved = Image.new("RGB", (W, H), ACT1["field"])
                moved.paste(img, (int(amp * math.sin(t * 80)), 0))
                img = moved
            if self.narrate:                          # 라이선스 조건: AI 음성임을 밝힘
                ImageDraw.Draw(img).text((W - 36, 64), "AI 음성", font=F(30, False),
                                         fill=(150, 150, 158), anchor="rm")
            if f == 0:
                first = img
            if f >= self.n_frames - n_loop:          # 끝 → 첫 화면으로 녹아듦 (반복 재생)
                k = (f - (self.n_frames - n_loop)) / n_loop
                img = Image.blend(img, first, k)
            yield img


# ---------------------------------------------------------------- sound
class _Sound:
    """긴장감 있는 저음 드론 + 심장박동(1막) → 타자기 소리(2막) → 따뜻한 화음(3막). 장면마다 효과음."""

    def __init__(self, sc):
        self.sc = sc
        self.events, self.kicks, self.climax, self.build_start = [], [], None, None

    def render(self, duration, melody=None, music=True):
        SEGS = self.sc.segs
        T_END = self.sc.t_end
        n = int(duration * SR)
        t = np.arange(n) / SR
        L = np.zeros(n, np.float32)
        rng = np.random.default_rng(5)

        def put(t0, snd, g=1.0):
            i = int(t0 * SR)
            j = min(n, i + len(snd))
            if i < n:
                L[i:j] += snd[: j - i] * g

        def hit(size=1.0):
            tt = np.arange(int(1.4 * SR)) / SR
            boom = np.sin(2 * np.pi * (42 + 70 * np.exp(-tt * 12)) * tt) * np.exp(-tt * 3.2)
            nz = np.convolve(rng.normal(0, 1, len(tt)), np.ones(30) / 30, "same") * np.exp(-tt * 9)
            return ((boom + nz * 1.5) * 0.55 * size).astype(np.float32)

        def tick():
            tt = np.arange(int(0.05 * SR)) / SR
            return (np.sin(2 * np.pi * 2400 * tt) * np.exp(-tt * 120) * 0.25).astype(np.float32)

        def click():
            tt = np.arange(int(0.03 * SR)) / SR
            return (rng.normal(0, 1, len(tt)) * np.exp(-tt * 260) * 0.12).astype(np.float32)

        def whoosh(d=0.5):
            m = int(d * SR)
            tt = np.arange(m) / SR
            nz = rng.normal(0, 1, m)
            k = max(3, 40)
            nz = np.convolve(nz, np.ones(k) / k, "same")
            env = np.sin(np.pi * tt / d) ** 2
            return (nz * env * 0.9).astype(np.float32)

        def heart(t0):
            tt = np.arange(int(0.25 * SR)) / SR
            th = (np.sin(2 * np.pi * 55 * tt) * np.exp(-tt * 18)).astype(np.float32)
            put(t0, th, 0.5)
            put(t0 + 0.22, th, 0.35)

        def chord(notes, d, g):
            tt = np.arange(int(d * SR)) / SR
            env = np.clip(tt / 0.8, 0, 1) * np.clip((d - tt) / 1.0, 0, 1)
            s = sum(np.sin(2 * np.pi * 440 * 2 ** ((m - 69) / 12) * tt) + 0.3 * np.sin(2 * np.pi * 880 * 2 ** ((m - 69) / 12) * tt)
                    for m in notes)
            return (s * env * g / len(notes)).astype(np.float32)

        seg = {name: (a, b) for a, b, name in SEGS}
        a1_end = seg["court"][1]
        # 1막: 낮은 드론 + 점점 빨라지는 심장박동
        dr = (np.sin(2 * np.pi * 55 * t) + 0.6 * np.sin(2 * np.pi * 82.4 * t + 0.4 * np.sin(2 * np.pi * 0.2 * t))
              + 0.3 * np.sin(2 * np.pi * 110 * t * 1.003))
        env1 = np.clip(t / 1.0, 0, 1) * np.clip((a1_end + 0.2 - t) / 0.4, 0, 1) * (0.5 + 0.5 * t / a1_end)
        L += (dr * env1 * 0.08).astype(np.float32)
        tb = 0.8
        while tb < a1_end - 0.3:
            heart(tb)
            tb += 1.0 - 0.35 * tb / a1_end
        # 장면 효과음
        put(seg["hook"][0] + 1.85, hit(1.2))
        for nm in ("news", "chat", "arrest", "court"):
            a = seg[nm][0]
            put(a, tick()); put(a + 0.12, tick(), 0.8)
            put(a + 0.2, whoosh(0.4), 0.5)
        put(seg["news"][0] + 0.35, hit(0.6))
        put(seg["chat"][0] + 2.6, hit(0.5))
        put(seg["chat"][0] + 3.2, hit(0.4))
        put(seg["arrest"][0] + 2.3, hit(0.8))
        put(seg["court"][0] + 1.68, hit(1.5))
        # 전환: 정적 → 한 방
        put(seg["turn"][0] + 1.6, hit(1.3))
        # 2막: 타자기 + 낮은 현악 느낌 화음 (단조)
        for nm in ("h_court", "h_decree"):
            a, b = seg[nm]
            put(a, hit(0.7))
            for k in range(18):
                put(a + 0.5 + k * 0.035, click())
            put(a + 1.6 if nm == "h_court" else a + 1.3, hit(0.9))
            put(a, chord([45, 52, 57, 60], b - a + 0.6, 0.12))
        # 3막: 따뜻한 장조 화음으로 해소
        a3 = seg["principle"][0]
        put(a3, whoosh(0.8), 0.6)
        put(a3, chord([50, 57, 62, 66, 69], T_END - a3 + 0.5, 0.3))
        put(seg["close"][0], chord([55, 62, 67, 71, 74], seg["close"][1] - seg["close"][0] + 0.5, 0.22))
        put(seg["close"][0] + 1.0, hit(0.6))
        put(a3 + 0.6, hit(0.5))
        wet = _reverb(L, 3)
        out = np.stack([L + 0.3 * wet, L + 0.3 * _reverb(L, 4)], 1)
        # 내레이션: 목소리가 나오는 동안 배경을 낮춤(더킹), 목소리는 가운데에 살짝 잔향
        if self.sc.voice:
            v = np.zeros(n, np.float32)
            for a, b, nm in SEGS:
                clip = self.sc.voice.get(nm)
                if clip is None:
                    continue
                clip = clip / (np.abs(clip).max() + 1e-9) * 0.8
                i = int((a + VOICE_LEAD) * SR)
                j = min(n, i + len(clip))
                v[i:j] += clip[: j - i]
            env = np.convolve(np.abs(v), np.ones(int(0.25 * SR)) / int(0.25 * SR), "same")
            duck = 1 - 0.55 * np.clip(env / 0.05, 0, 1)
            out *= duck[:, None]
            vv = v + 0.12 * _reverb(v, 7)
            out += np.stack([vv, vv], 1) * 1.15
        out *= np.clip((duration - t) / 0.5, 0, 1)[:, None]
        out = np.tanh(out * 1.2) * 0.9
        return (out * 32767).astype(np.int16)
