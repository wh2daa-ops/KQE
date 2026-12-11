"""
시사 해설 숏폼: "대법원장 탄핵, 삼권분립이 무너지면 내 하루는?"

0막(실제 뉴스): 2026.12.10 조희대 대법원장 탄핵소추안 국회 가결 → 찬성 측 / 반대 측 주장을 나란히
1막(가상 시나리오, 어두운 화면): '내 자유' 게이지가 100 → 0
2막(실제 역사, 종이색 화면) → 3막(원리, 남색 화면) → 첫 장면으로 반복.

사실 확인 (보도·판결 기준):
- 2026.12.10 국회 본회의 탄핵소추안 가결: 찬성 169 · 반대 4 · 기권 3 · 무효 4. 헌정사상 첫 대법원장 탄핵소추.
  국민의힘은 표결 불참. 찬성 측(민주당 등 범여권)은 12·3 비상계엄 당시 헌법적 책무 방기 등 6가지 사유,
  반대 측(국민의힘)은 "삼권분립에 대한 공격". 조 대법원장은 "탄핵 사유 부당"이라며 반박.
  헌법재판소 '2026헌나1', 접수 후 180일(2027.6.8)까지 결정해야 함(훈시 규정).
- 인혁당 재건위 사건: 1975.4.9 대법원 판결 18시간 만에 8명 사형 집행, 2007.1.23 재심 무죄 (서울중앙지법)
- 긴급조치 9호(1975.5.13): 헌법 비판 시 영장 없이 체포·구금, 2013.3.21 헌법재판소 전원일치 위헌
"""

from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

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
BLUE, RED = (36, 92, 210), (214, 48, 56)

# 장면 이름과 최소 길이(초). 내레이션을 넣으면 목소리 길이에 맞춰 늘어남
SCENES = [
    ("flash", 4.0), ("sides", 5.3), ("hook", 4.2),
    ("news", 2.6), ("chat", 3.0), ("arrest", 3.4), ("court", 3.4),
    ("turn", 2.0), ("h_court", 5.5), ("h_decree", 5.2),
    ("principle", 3.9), ("close", 4.2),
]


def _segs(durs):
    t, out = 0.0, []
    for name, d in durs:
        out.append((t, t + d, name))
        t += d
    return out


SEGS = _segs(SCENES)

# 내레이션 (숫자는 읽는 그대로 한글로 적어야 정확히 읽음)
NARRATION = {
    "flash": "속보. 헌정사상 처음, 대법원장 탄핵소추안이 국회를 통과했습니다.",
    "sides": "찬성 측은, 계엄 때 책무를 다하지 않았다. 반대 측은, 삼권분립에 대한 공격이다. 판단은 헌재로.",
    "hook": "양쪽 모두 외치는 삼권분립. 진짜 무너지면, 내 하루는 어떻게 될까요?",
    "news": "아침 일곱 시. 자는 동안 법이 바뀝니다.",
    "chat": "아홉 시 반. 단톡방 농담 한 줄이 증거가 됩니다.",
    "arrest": "저녁 여섯 시. 경찰이 옵니다. 영장이요? 필요 없답니다.",
    "court": "밤 아홉 시. 소송을 내도, 판사가 같은 편이면? 기각.",
    "turn": "과장 같죠? 실제로 있었던 일입니다.",
    "h_court": "천구백칠십오년, 대법원 판결 열여덟 시간 만에 여덟 명 사형. 삼십이 년 뒤, 전원 무죄.",
    "h_decree": "같은 해 긴급조치 구호. 헌법을 비판만 해도 영장 없이 체포. 훗날 헌재는 위헌 결정.",
    "principle": "그래서 권력을 세 갈래로 나눴습니다. 서로를 멈춰 세울 수 있도록.",
    "close": "누가 권력을 잡든, 이 기둥은 지켜야 합니다. 여러분 생각은? 댓글로.",
}
VOICE_SPEED = 1.28
SLOWER = {"sides": 1.15, "h_decree": 1.15}     # 핵심 단어가 뭉개지지 않게
VOICE_LEAD = 0.12      # 장면 시작 후 목소리가 들어가는 시점
VOICE_TAIL = 0.25      # 목소리가 끝난 뒤 다음 장면까지 여유
LOOP = 0.4

# 가상 시나리오 '내 자유' 게이지: (장면, 시작 값, 끝 값, 떨어지는 시점)
GAUGE = {"news": (100, 75, 1.0), "chat": (75, 45, 1.5), "arrest": (45, 20, 1.5), "court": (20, 0, 2.7)}
# 시계 넘어가기: 이전 시각 → 장면 시각 (분)
CLOCK = {"news": (360, 420), "chat": (420, 570), "arrest": (570, 1080), "court": (1080, 1260)}
# 화면 흔들림: (장면, 시점, 세기)
SHAKES = [("flash", 1.75, 20), ("sides", 2.3, 10), ("hook", 1.85, 16), ("court", 2.7, 24),
          ("h_court", 2.6, 10)]


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def mix(c1, c2, k):
    return tuple(int(a + (b - a) * k) for a, b in zip(c1, c2))


class Frame:
    """2배 해상도로 그리고 축소 (안티앨리어싱). 좌표는 1080x1920 기준."""

    def __init__(self, field):
        self.field = field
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

    def circle(self, x, y, r, fill):
        self.d.ellipse(((x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS), fill=fill)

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


def stamp(label, color, w=440, h=220, size=120):
    st = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    dd = ImageDraw.Draw(st)
    dd.rounded_rectangle((8 * SS, 8 * SS, (w - 8) * SS, (h - 8) * SS), 26 * SS, outline=color, width=14 * SS)
    dd.text((w / 2 * SS, h / 2 * SS + 4 * SS), label, font=F(size * SS), fill=color, anchor="mm")
    return st


def glow(color, r=300):
    im = Image.new("RGBA", (r * 2 * SS, r * 2 * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((r * SS * 0.4, r * SS * 0.4, r * SS * 1.6, r * SS * 1.6), fill=color + (150,))
    return im.filter(ImageFilter.GaussianBlur(r * SS * 0.25))


def typed(s: str, k: float) -> str:
    n = int(round(len(s) * clamp(k)))
    return s[:n]


class PowerSplit:
    name = "power_split"
    melody_ok = False
    raw = True
    max_sec = 90.0
    hashtags = ["#대법원장탄핵", "#삼권분립", "#시사", "#조희대"]
    hook = "대법원장 탄핵\n삼권분립이 무너지면?"
    caption = ("2026년 12월 10일, 헌정사상 처음으로 대법원장 탄핵소추안이 국회를 통과했습니다.\n"
               "찬성 측은 '계엄 당시 책무 방기' 등 6가지 사유를, 반대 측은 '삼권분립에 대한 공격'을 말합니다. "
               "조희대 대법원장은 '탄핵 사유 부당'이라고 반박했고, 판단은 헌법재판소에 넘어갔습니다.\n"
               "양쪽이 모두 외치는 삼권분립, 무너지면 내 하루는 어떻게 될까요? "
               "(중간 장면은 가상 시나리오이며 특정 정당·인물과 무관합니다. 역사 사례: 인혁당 재건위 사건 · 긴급조치 9호)\n"
               "여러분 생각은? 댓글로 👇")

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
        synth = synth or (lambda text, sp: tts.load(tts.synth(text, speed=sp), SR))
        durs = []
        for name, d in SCENES:
            clip = synth(NARRATION[name], SLOWER.get(name, VOICE_SPEED))
            self.voice[name] = clip
            durs.append((name, max(d, VOICE_LEAD + len(clip) / SR + VOICE_TAIL)))
        self.segs = _segs(durs)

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

        self.c_stamp = stamp("기 각", (215, 30, 40))
        self.c_pass = stamp("가 결", (235, 52, 60), w=420, h=200, size=110)
        self.c_red = glow((230, 30, 40))
        self.c_blue = glow((40, 90, 240))
        # 배경 입자 (위치 고정, 시간에 따라 흐름)
        rng = np.random.default_rng(11)
        self.parts = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(2, 6), rng.uniform(20, 70),
                       rng.uniform(0.15, 0.45), rng.uniform(0, 6.28)) for _ in range(46)]

    # ------------------------------------------------------------ drawing helpers
    def _bg(self, fr, pal, T, up=True):
        """천천히 떠오르는 먼지/불씨 입자: 화면이 비어 보이지 않게."""
        for x, y, r, v, a, ph in self.parts:
            yy = (y - v * T) % H if up else (y + v * 0.5 * T) % H
            xx = x + 18 * math.sin(T * 0.7 + ph)
            fr.circle(xx, yy, r, mix(pal["field"], pal["acc"], a * (0.6 + 0.4 * math.sin(T * 2 + ph))))

    def _chip(self, fr, name, t, pal):
        """시계: 이전 시각에서 빠르게 굴러가 장면 시각에 멈춤."""
        m0, m1 = CLOCK[name]
        m = m1 if t > 0.35 else m0 + (m1 - m0) * ease_out(clamp(t / 0.35))
        m = int(m) // 10 * 10 if t <= 0.35 else m1
        label = f"{m // 60:02d}:{m % 60:02d}"
        pop = 1 + 0.12 * math.exp(-max(0, t - 0.35) * 10) if t > 0.35 else 1
        w = 330 * pop
        fr.rrect(70, 200 - 50 * pop, 70 + w, 200 + 50 * pop, 50, fill=(40, 42, 52))
        fr.text(70 + w / 2, 200, label, int(56 * pop), pal["ink"])

    def _gauge(self, fr, name, t, pal):
        """'내 자유' 게이지: 장면마다 뚝 떨어짐 (깜빡이는 빨간 경고)."""
        v0, v1, td = GAUGE[name]
        k = ease_out(clamp((t - td) / 0.3))
        v = v0 + (v1 - v0) * k
        x0, x1, y = 450, 1010, 215
        fr.text(x0, 168, "내 자유", 34, pal["sub"], anchor="lm")
        hit = td <= t < td + 0.5
        col_num = RED if hit and int(t * 12) % 2 == 0 else pal["ink"]
        fr.text(x1, 168, f"{int(round(v))}%", 40, col_num, anchor="rm")
        fr.rrect(x0, y, x1, y + 34, 17, fill=(45, 47, 58))
        c = mix(RED, (90, 200, 120), clamp(v / 100))
        if v > 0.5:
            fr.rrect(x0 + 4, y + 4, x0 + 4 + (x1 - x0 - 8) * v / 100, y + 30, 13, fill=c)
        if hit:                                   # 떨어진 만큼 깨져 나가는 조각
            kk = (t - td) / 0.5
            for i in range(6):
                px = x0 + (x1 - x0) * (v1 + (v0 - v1) * (i + 0.5) / 6) / 100
                fr.rect(px - 7, y + 10 + kk * 160 * (1 + i % 3) - 7, px + 7, y + 10 + kk * 160 * (1 + i % 3) + 7,
                        mix(RED, pal["field"], kk))

    def _caption(self, fr, s, k, pal, y=1330, size=84, color=None):
        """큰 자막: 글자가 빠르게 타이핑되듯 나타남."""
        fr.text(W / 2, y, typed(s, k), size, color or pal["ink"])

    def _note(self, fr, s, pal, y=1620):
        fr.text(W / 2, y, s, 30, pal["sub"], bold=False)

    def _pillars(self, fr, t, mode, pal, rise=False):
        """mode: 'merge' 하나로 합쳐짐 / 'roles' 역할과 견제 화살표"""
        base_y, top_y = 1180, 640
        xs = [250, 540, 830]
        labels = ["입법", "행정", "사법"]
        roles = ["국회\n법을 만들고", "정부\n집행하고", "법원\n심판한다"]
        m = ease_out(clamp((t - 1.2) / 0.7)) if mode == "merge" else 0.0
        for i, x in enumerate(xs):
            g = ease_back(clamp((t - 0.12 * i) / 0.3)) if rise else 1.0
            if g <= 0.01:
                continue
            top = base_y - (base_y - top_y) * g
            xx = x + (540 - x) * m
            col = pal["ink"] if m < 0.95 else pal["acc"]
            if mode == "merge" and m >= 0.95 and i != 1:
                continue
            ww = 150 + (130 if (m >= 0.95 and i == 1) else 0)
            fr.rect(xx - ww / 2 - 22, top - 40, xx + ww / 2 + 22, top, col)
            fr.rect(xx - ww / 2, top, xx + ww / 2, base_y, col)
            for gq in range(1, 4):
                gx = xx - ww / 2 + ww * gq / 4
                if base_y - 20 > top + 20:
                    fr.rect(gx - 4, top + 20, gx + 4, base_y - 20, pal["field"])
            fr.rect(xx - ww / 2 - 30, base_y, xx + ww / 2 + 30, base_y + 40, col)
            if m < 0.5:
                lab = labels[i] if mode != "roles" else roles[i]
                fr.text(xx, base_y + 110 if mode != "roles" else base_y + 140, lab,
                        52 if mode != "roles" else 44, pal["ink"] if mode != "roles" else pal["acc"])
        if mode == "merge" and m >= 0.95:
            fr.text(540, base_y + 110, "한 편", 64, pal["acc"])
        if mode == "roles":
            k = ease_out(clamp((t - 0.6) / 0.5))
            for a, b in ((250, 540), (540, 830)):
                y = 900
                x0, x1 = a + 95, a + 95 + (b - a - 190) * k
                if k > 0.05:
                    fr.d.line((x0 * SS, y * SS, x1 * SS, y * SS), fill=pal["acc"], width=6 * SS)
                    for xe, sgn in ((x0, 1), (x1, -1)):
                        fr.d.polygon([(xe * SS, y * SS), ((xe + 22 * sgn) * SS, (y - 14) * SS),
                                      ((xe + 22 * sgn) * SS, (y + 14) * SS)], fill=pal["acc"])
            if k > 0.9:
                fr.text(395, 860, "견제", 34, pal["sub"], bold=False)
                fr.text(685, 860, "견제", 34, pal["sub"], bold=False)

    def _ticker(self, fr, T):
        msg = "속보  ·  대법원장 탄핵소추안 국회 통과  ·  헌정사상 처음  ·  헌법재판소 심판 시작  ·  "
        fr.rect(0, 1700, W, 1780, (150, 20, 28))
        fr.rect(0, 1700, 150, 1780, (255, 255, 255))
        fr.text(75, 1740, "LIVE", 40, (180, 20, 30))
        w = len(msg) * 38
        off = (T * 260) % w
        for k in range(3):
            fr.text(170 - off + k * w, 1740, msg, 40, (255, 255, 255), anchor="lm")
        fr.rect(0, 1700, 150, 1780, (255, 255, 255))
        fr.text(75, 1740, "LIVE", 40, (180, 20, 30))

    # ------------------------------------------------------------ scenes
    def _scene(self, name, t, dur, T):
        P1 = ACT1
        if name == "flash":
            fr = Frame(P1["field"])
            fr.paste(self.c_red, 540, 250, 1.6 + 0.15 * math.sin(T * 6))
            self._bg(fr, P1, T)
            fr.rrect(330, 120, 750, 210, 20, fill=RED)
            fr.text(540, 165, "속 보", 60, (255, 255, 255))
            fr.text(W / 2, 390, "대법원장 탄핵\n헌정사상 처음", 108, P1["ink"])
            # 표결판
            fr.rrect(90, 600, 990, 1180, 36, fill=(30, 32, 42))
            fr.text(W / 2, 670, "2026. 12. 10  국회 본회의", 40, P1["sub"])
            n = int(169 * ease_out(clamp((t - 0.25) / 1.1)))
            fr.text(W / 2, 800, "찬성", 48, P1["sub"])
            fr.text(W / 2, 910, f"{n}", 150, P1["ink"])
            fr.rrect(170, 1010, 910, 1040, 15, fill=(50, 52, 64))
            fr.rrect(170, 1010, 170 + 740 * n / 180, 1040, 15, fill=BLUE)
            if t > 1.35:
                fr.text(W / 2, 1110, "반대 4 · 기권 3 · 무효 4", 44, P1["sub"])
            if t > 1.6:
                k = clamp((t - 1.6) / 0.15)
                fr.paste(self.c_pass, 540, 1290, (2.2 - 1.2 * k) * 0.85, rot=-8)
            if t > 2.2:
                fr.text(W / 2, 1490, "다음 무대: 헌법재판소", 56, P1["acc"])
                fr.text(W / 2, 1570, "재판관 9명 중 6명 이상 찬성하면 파면", 38, P1["sub"], bold=False)
            self._ticker(fr, T)
            return fr, P1
        if name == "sides":
            fr = Frame(P1["field"])
            self._bg(fr, P1, T)
            fr.text(W / 2, 210, "같은 탄핵, 정반대 해석", 66, P1["ink"])
            kl = ease_out(clamp(t / 0.3))
            xl = -520 * (1 - kl)
            fr.rrect(40 + xl, 330, 530 + xl, 1080, 36, fill=(22, 44, 96))
            fr.rrect(40 + xl, 330, 530 + xl, 440, 36, fill=BLUE)
            fr.text(285 + xl, 385, "찬성 측", 54, (255, 255, 255))
            fr.text(285 + xl, 490, "민주당 등 범여권", 34, (190, 205, 240), bold=False)
            fr.text(285 + xl, 700, typed("계엄 때\n사법권 수호\n책무를\n다하지 않았다", (t - 0.3) / 1.2), 58, (255, 255, 255))
            if t > 1.4:
                fr.text(285 + xl, 980, "등 탄핵 사유 6가지", 32, (190, 205, 240), bold=False)
            if t > 2.25:
                kr = ease_out(clamp((t - 2.25) / 0.3))
                xr = 520 * (1 - kr)
                fr.rrect(550 + xr, 330, 1040 + xr, 1080, 36, fill=(96, 26, 32))
                fr.rrect(550 + xr, 330, 1040 + xr, 440, 36, fill=RED)
                fr.text(795 + xr, 385, "반대 측", 54, (255, 255, 255))
                fr.text(795 + xr, 490, "국민의힘", 34, (240, 195, 195), bold=False)
                fr.text(795 + xr, 700, typed("삼권분립에\n대한\n공격이다", (t - 2.5) / 0.9), 58, (255, 255, 255))
                if t > 3.3:
                    fr.text(795 + xr, 980, "표결 불참", 32, (240, 195, 195), bold=False)
                vs = ease_back(clamp((t - 2.3) / 0.3))
                fr.circle(540, 705, 70 * vs, (250, 250, 252))
                if vs > 0.3:
                    fr.text(540, 702, "VS", int(64 * vs), (20, 20, 28))
            if t > 3.5:
                k = ease_out(clamp((t - 3.5) / 0.3))
                fr.rrect(140, 1170 + 40 * (1 - k), 940, 1290 + 40 * (1 - k), 60, fill=P1["acc"])
                fr.text(W / 2, 1230 + 40 * (1 - k), "판단은 헌법재판소로", 54, (255, 255, 255))
                fr.text(W / 2, 1370, "조희대 대법원장: \"탄핵 사유 부당\"", 38, P1["sub"], bold=False)
                fr.text(W / 2, 1430, "180일 안에 결정 (2027. 6. 8까지)", 38, P1["sub"], bold=False)
            self._note(fr, "출처: 2026. 12. 10 국회 표결 및 언론 보도 종합", P1)
            return fr, P1
        if name == "hook":
            fr = Frame(P1["field"])
            self._bg(fr, P1, T)
            fr.text(W / 2, 300, "양쪽 모두 외치는\n삼권분립", 96, P1["ink"])
            self._pillars(fr, t, "merge", P1)
            if t > 2.0:
                k = ease_back(clamp((t - 2.0) / 0.3))
                fr.text(W / 2, 1450, "진짜 무너지면\n내 하루는?", int(88 * k) + 1, P1["acc"])
                fr.text(W / 2, 1640, "가상 시나리오로 가 봅니다", 36, P1["sub"], bold=False)
            return fr, P1
        if name in GAUGE:
            fr = Frame(P1["field"])
            self._bg(fr, P1, T)
            self._chip(fr, name, t, P1)
            self._gauge(fr, name, t, P1)
            self._note(fr, "※ 가상 시나리오 · 특정 정당·인물과 무관", P1)
        if name == "news":
            fr.paste(self.c_news, W / 2, 640, ease_back(clamp((t - 0.12) / 0.3)))
            self._caption(fr, "법은 자는 동안\n바뀝니다", (t - 0.45) / 0.45, P1)
            if t > 1.3:
                fr.text(W / 2, 1490, "반대할 국회가 없으니까", 46, P1["acc"])
            return fr, P1
        if name == "chat":
            fr.rrect(90, 330, 990, 1010, 36, fill=(178, 199, 218))
            fr.text(540, 380, "회사 동기방 (5)", 36, (40, 50, 60))
            if t > 0.12:
                fr.text(130, 470, "박대리", 30, (60, 70, 80), bold=False, anchor="lm")
                deleted = t > 1.9
                msg = "어젯밤 그 법 좀\n너무하지 않냐 ㅋㅋ" if not deleted else "삭제된 메시지입니다."
                h = 200 if not deleted else 110
                fr.rrect(130, 500, 730, 500 + h, 26, fill=(255, 255, 255))
                fr.text(160, 530, msg, 44, (25, 26, 32) if not deleted else (150, 150, 158), bold=not deleted,
                        anchor="la")
            if t > 0.55:
                fr.rrect(560, 760 - 40 * ease_out(clamp((t - 0.55) / 0.25)) + 40, 950, 850, 26, fill=(255, 233, 0))
                fr.text(755, 805, "ㅋㅋㅋ 인정", 44, (25, 26, 32))
            if 1.35 < t < 1.9:                        # 찰칵! 캡처
                fr.rrect(470, 470, 900, 560, 20, fill=RED)
                fr.text(685, 515, "찰칵! 캡처됨", 46, (255, 255, 255))
            if t > 2.3:
                fr.rrect(220, 900, 860, 970, 35, fill=(150, 170, 190))
                fr.text(540, 935, "박대리님이 나갔습니다.", 34, (250, 250, 252), bold=False)
            self._caption(fr, "농담 한 줄도\n증거가 됩니다", (t - 0.8) / 0.45, P1)
            return fr, P1
        if name == "arrest":
            on = int(T * 6) % 2
            fr.paste(self.c_red if on else self.c_blue, 120 if on else 960, 420, 1.3)
            lines = [(0.1, "left", "경찰입니다.\n잠깐 같이 가시죠."), (0.9, "right", "영장 있으세요?"),
                     (1.5, "left", "필요 없습니다.")]
            y = 380
            for t0, side, s in lines:
                if t < t0:
                    break
                k = ease_out(clamp((t - t0) / 0.2))
                nlines = s.count("\n") + 1
                h = 60 + 62 * nlines
                dx = (1 - k) * (-200 if side == "left" else 200)
                if side == "left":
                    fr.rrect(90 + dx, y, 760 + dx, y + h, 30, fill=(48, 50, 62))
                    fr.text(130 + dx, y + 30, s, 50, P1["ink"] if s != "필요 없습니다." else P1["acc"], anchor="la")
                else:
                    fr.rrect(400 + dx, y, 990 + dx, y + h, 30, fill=(70, 110, 220))
                    fr.text(440 + dx, y + 30, s, 50, (255, 255, 255), anchor="la")
                y += h + 40
            self._caption(fr, "영장은\n형식이 됩니다", (t - 1.9) / 0.4, P1)
            if t > 2.5:
                fr.text(W / 2, 1490, "막아 줄 법원이 없으니까", 46, P1["acc"])
            return fr, P1
        if name == "court":
            fr.paste(self.c_ruling, W / 2, 680, ease_back(clamp((t - 0.1) / 0.3)))
            self._caption(fr, "판사도 같은 편이면\n갈 곳이 없습니다", (t - 1.0) / 0.6, P1, size=72)
            if t > 2.7:
                k = clamp((t - 2.7) / 0.15)
                fr.paste(self.c_stamp, 760, 1035, (2.4 - 1.4 * k) * 0.75, rot=-12)
            return fr, P1
        if name == "turn":
            fr = Frame((0, 0, 0))
            if t < 0.85:
                fr.text(W / 2, 900, "과장 같죠?", 104, (235, 235, 240))
            else:
                k = ease_out(clamp((t - 0.85) / 0.25))
                fr.text(W / 2, 860, "실제로", int(80 + 40 * k), mix((0, 0, 0), (255, 255, 255), k))
                fr.text(W / 2, 1010, "있었던 일입니다", 96, mix((0, 0, 0), (240, 70, 78), k))
            return fr, P1
        if name == "h_court":
            p = ACT2
            fr = Frame(p["field"])
            self._bg(fr, p, T, up=False)
            fr.text(W / 2, 300, "1975. 4. 9", 120, p["ink"])
            fr.text(W / 2, 430, "인혁당 재건위 사건", 54, p["sub"])
            fr.rect(140, 500, 940, 504, p["sub"])
            fr.text(W / 2, 620, typed("대법원 판결 후", (t - 0.6) / 0.3), 64, p["ink"])
            if t > 0.9:
                hrs = int(18 * ease_out(clamp((t - 0.9) / 1.1)))
                fr.text(W / 2, 760, f"{hrs}시간 만에", 110, p["ink"])
            if t > 2.6:
                k = ease_back(clamp((t - 2.6) / 0.25))
                fr.text(W / 2, 940, "8명 사형 집행", int(110 * k) + 1, p["acc"])
            if t > 3.4:
                yr = 1975 + int(32 * ease_out(clamp((t - 3.4) / 0.8)))
                fr.rrect(140, 1130, 940, 1370, 24, fill=(255, 252, 245), outline=p["ink"], width=3)
                fr.text(W / 2, 1200, f"{yr}년 · 재심", 54, p["sub"])
                if t > 4.2:
                    fr.text(W / 2, 1295, "전원 무죄", 84, p["ink"])
            fr.text(W / 2, 1560, "출처: 서울중앙지법 재심 판결 (2007. 1. 23)", 30, p["sub"], bold=False)
            return fr, p
        if name == "h_decree":
            p = ACT2
            fr = Frame(p["field"])
            self._bg(fr, p, T, up=False)
            fr.text(W / 2, 300, "1975. 5. 13", 120, p["ink"])
            fr.text(W / 2, 430, "긴급조치 9호", 54, p["sub"])
            fr.rect(140, 500, 940, 504, p["sub"])
            self._caption(fr, "헌법을 비판만 해도", (t - 1.1) / 0.4, p, y=650, size=80)
            if t > 2.2:
                k = ease_back(clamp((t - 2.2) / 0.25))
                fr.text(W / 2, 800, "영장 없이", int(120 * k) + 1, p["acc"])
                fr.text(W / 2, 940, "체포 · 구금", int(100 * k) + 1, p["acc"])
            if t > 3.6:
                k = ease_out(clamp((t - 3.6) / 0.3))
                fr.rrect(140, 1150 + 60 * (1 - k), 940, 1350 + 60 * (1 - k), 24, fill=(255, 252, 245),
                         outline=p["ink"], width=3)
                fr.text(W / 2, 1210 + 60 * (1 - k), "2013 헌법재판소", 50, p["sub"])
                fr.text(W / 2, 1290 + 60 * (1 - k), "전원일치 위헌", 76, p["ink"])
            fr.text(W / 2, 1560, "출처: 헌법재판소 결정 (2013. 3. 21)", 30, p["sub"], bold=False)
            return fr, p
        if name == "principle":
            p = ACT3
            fr = Frame(p["field"])
            self._bg(fr, p, T)
            fr.text(W / 2, 330, "그래서 권력을\n세 갈래로", 96, p["ink"])
            self._pillars(fr, t, "roles", p, rise=True)
            self._caption(fr, "서로를 멈춰 세울 수 있도록", (t - 2.0) / 0.5, p, y=1500, size=58, color=p["acc"])
            return fr, p
        if name == "close":
            p = ACT3
            fr = Frame(p["field"])
            self._bg(fr, p, T)
            self._pillars(fr, 9, "roles", p)
            fr.text(W / 2, 330, "누가 권력을 잡든\n이 기둥은 지켜야 합니다", 80, p["ink"])
            if t > 2.3:
                k = ease_back(clamp((t - 2.3) / 0.3))
                fr.rrect(540 - 400 * k, 1440, 540 + 400 * k, 1560, 60, fill=p["acc"])
                if k > 0.6:
                    fr.text(W / 2, 1500, "여러분 생각은? 댓글로", 50, (20, 24, 40))
            return fr, p
        raise ValueError(name)

    def frames(self):
        first = None
        n_loop = int(LOOP * FPS)
        for f in range(self.n_frames):
            T = f / FPS
            for a, b, name in self.segs:
                if a <= T < b:
                    break
            t, dur = T - a, b - a
            fr, pal = self._scene(name, t, dur, T)
            img = fr.out()
            # 장면마다 '쿵' 하고 들어오는 줌 + 천천히 다가가는 카메라
            z = 1 + 0.07 * math.exp(-t * 14) + 0.035 * t / dur
            for sn, st, amp in SHAKES:
                if sn == name and st <= t < st + 0.35:
                    z += 0.02 * math.exp(-(t - st) * 10)
            cw, ch = W / z, H / z
            ox, oy = 0.0, 0.0
            for sn, st, amp in SHAKES:
                if sn == name and st <= t < st + 0.35:
                    e = amp * math.exp(-(t - st) * 12)
                    ox, oy = e * math.sin(T * 90), e * math.cos(T * 70)
            x0 = clamp((W - cw) / 2 + ox, 0, W - cw)
            y0 = clamp((H - ch) / 2 + oy, 0, H - ch)
            img = img.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))
            d = ImageDraw.Draw(img)
            # 진행 막대 (끝까지 보게)
            d.rectangle((0, 0, W, 8), fill=mix(pal["field"], pal["sub"], 0.35))
            d.rectangle((0, 0, int(W * T / self.t_end), 8), fill=pal["acc"])
            if self.narrate:                          # 라이선스 조건: AI 음성임을 밝힘
                d.text((W - 36, 64), "AI 음성", font=F(30, False), fill=mix(pal["field"], pal["sub"], 0.8),
                       anchor="rm")
            if f == 0:
                first = img
            if f >= self.n_frames - n_loop:          # 끝 → 첫 화면으로 녹아듦 (반복 재생)
                k = (f - (self.n_frames - n_loop)) / n_loop
                img = Image.blend(img, first, k)
            yield img


# ---------------------------------------------------------------- sound
class _Sound:
    """1막: 120BPM으로 몰아치는 킥·하이햇 → 2막: 타자기·단조 화음 → 3막: 따뜻한 장조 화음. 장면마다 효과음."""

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
            if 0 <= i < n:
                L[i:j] += snd[: j - i] * g

        def hit(size=1.0):
            tt = np.arange(int(1.4 * SR)) / SR
            boom = np.sin(2 * np.pi * (42 + 70 * np.exp(-tt * 12)) * tt) * np.exp(-tt * 3.2)
            nz = np.convolve(rng.normal(0, 1, len(tt)), np.ones(30) / 30, "same") * np.exp(-tt * 9)
            return ((boom + nz * 1.5) * 0.55 * size).astype(np.float32)

        def kick():
            tt = np.arange(int(0.3 * SR)) / SR
            return (np.sin(2 * np.pi * (48 + 110 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 9) * 0.55).astype(np.float32)

        def hat(g=0.06):
            tt = np.arange(int(0.05 * SR)) / SR
            nz = rng.normal(0, 1, len(tt))
            nz = nz - np.convolve(nz, np.ones(4) / 4, "same")
            return (nz * np.exp(-tt * 90) * g).astype(np.float32)

        def tick(f=2400, g=0.25):
            tt = np.arange(int(0.05 * SR)) / SR
            return (np.sin(2 * np.pi * f * tt) * np.exp(-tt * 120) * g).astype(np.float32)

        def click():
            tt = np.arange(int(0.03 * SR)) / SR
            return (rng.normal(0, 1, len(tt)) * np.exp(-tt * 260) * 0.12).astype(np.float32)

        def whoosh(d=0.35):
            m = int(d * SR)
            tt = np.arange(m) / SR
            nz = np.convolve(rng.normal(0, 1, m), np.ones(40) / 40, "same")
            env = np.sin(np.pi * tt / d) ** 2
            return (nz * env * 0.9).astype(np.float32)

        def chime():
            tt = np.arange(int(0.9 * SR)) / SR
            s = 0
            for k, f in enumerate((988, 1319)):
                tk = np.clip(tt - k * 0.14, 0, None)
                s = s + np.sin(2 * np.pi * f * tk) * np.exp(-tk * 5) * (tt >= k * 0.14)
            return (s * 0.22).astype(np.float32)

        def shutter():
            tt = np.arange(int(0.12 * SR)) / SR
            nz = rng.normal(0, 1, len(tt))
            return (nz * (np.exp(-tt * 80) + 0.6 * np.exp(-np.abs(tt - 0.06) * 120)) * 0.25).astype(np.float32)

        def crack():
            tt = np.arange(int(0.35 * SR)) / SR
            nz = rng.normal(0, 1, len(tt)) * np.exp(-tt * 25)
            low = np.sin(2 * np.pi * (180 * np.exp(-tt * 8) + 60) * tt) * np.exp(-tt * 12)
            return ((nz * 0.35 + low * 0.5) * 0.8).astype(np.float32)

        def chord(notes, d, g):
            tt = np.arange(int(d * SR)) / SR
            env = np.clip(tt / 0.6, 0, 1) * np.clip((d - tt) / 1.0, 0, 1)
            s = sum(np.sin(2 * np.pi * 440 * 2 ** ((m - 69) / 12) * tt)
                    + 0.3 * np.sin(2 * np.pi * 880 * 2 ** ((m - 69) / 12) * tt) for m in notes)
            return (s * env * g / len(notes)).astype(np.float32)

        seg = {name: (a, b) for a, b, name in SEGS}
        a1_end = seg["court"][1]
        # 0~1막: 낮은 드론 + 몰아치는 120BPM 비트 (속보부터 '기각'까지)
        dr = (np.sin(2 * np.pi * 55 * t) + 0.6 * np.sin(2 * np.pi * 82.4 * t + 0.4 * np.sin(2 * np.pi * 0.2 * t))
              + 0.3 * np.sin(2 * np.pi * 110 * t * 1.003))
        env1 = np.clip(t / 0.5, 0, 1) * np.clip((a1_end + 0.2 - t) / 0.4, 0, 1) * (0.6 + 0.4 * t / a1_end)
        L += (dr * env1 * 0.07).astype(np.float32)
        tb, beat = 0.0, 0
        while tb < a1_end - 0.1:
            if beat % 2 == 0 or tb > seg["news"][0]:
                put(tb, kick(), 0.8 if beat % 4 == 0 else 0.6)
            put(tb + 0.25, hat())
            if tb > seg["arrest"][0]:
                put(tb + 0.125, hat(0.04)); put(tb + 0.375, hat(0.04))
            tb += 0.5
            beat += 1
        # 장면 효과음: 모든 장면 시작에 휙 소리
        for a, b, nm in SEGS[1:]:
            put(a - 0.12, whoosh(0.3), 0.45)
        f0 = seg["flash"][0]
        put(f0, chime())
        for k in range(14):
            put(f0 + 0.25 + k * 0.08, tick(1800 + 60 * k, 0.12))
        put(f0 + 1.75, hit(1.3))
        put(seg["sides"][0] + 2.3, hit(0.9))
        put(seg["sides"][0] + 3.5, tick(1500, 0.2))
        put(seg["hook"][0] + 1.85, hit(1.2))
        for nm, (v0, v1, td) in GAUGE.items():
            a = seg[nm][0]
            for k in range(5):                         # 시계 넘어가는 소리
                put(a + k * 0.07, tick(2600, 0.12))
            put(a + 0.35, tick(2000, 0.25))
            put(a + td, crack(), 0.9)
        put(seg["news"][0] + 0.12, hit(0.5))
        put(seg["chat"][0] + 1.35, shutter())
        put(seg["chat"][0] + 2.3, hit(0.35))
        a = seg["arrest"][0]                            # 멀리서 사이렌
        ta = np.arange(int((seg["arrest"][1] - a) * SR)) / SR
        sir = np.sin(2 * np.pi * np.cumsum(np.where((ta * 3).astype(int) % 2 == 0, 960, 720)) / SR)
        put(a, (sir * 0.04 * np.clip(ta / 0.3, 0, 1) * np.clip((ta[-1] - ta) / 0.3, 0, 1)).astype(np.float32))
        put(a + 1.5, hit(0.7))
        put(seg["court"][0] + 2.7, hit(1.6))
        # 전환: 정적 → 한 방
        put(seg["turn"][0] + 0.85, hit(1.3))
        # 2막: 타자기 + 단조 화음, 숫자 굴러가는 틱
        for nm in ("h_court", "h_decree"):
            a, b = seg[nm]
            put(a, hit(0.7))
            for k in range(14):
                put(a + 0.05 + k * 0.035, click())
            put(a, chord([45, 52, 57, 60], b - a + 0.6, 0.12))
        a = seg["h_court"][0]
        for k in range(12):
            put(a + 0.9 + k * 0.09, tick(1200, 0.12))
        put(a + 2.6, hit(1.0))
        for k in range(10):
            put(a + 3.4 + k * 0.08, tick(1600, 0.1))
        put(a + 4.2, hit(0.6))
        put(seg["h_decree"][0] + 2.2, hit(0.9))
        put(seg["h_decree"][0] + 3.6, hit(0.5))
        # 3막: 기둥이 하나씩 '쿵' + 따뜻한 장조 화음으로 해소
        a3 = seg["principle"][0]
        for i in range(3):
            put(a3 + 0.12 * i + 0.2, hit(0.45))
        put(a3, chord([50, 57, 62, 66, 69], T_END - a3 + 0.5, 0.3))
        put(seg["close"][0], chord([55, 62, 67, 71, 74], seg["close"][1] - seg["close"][0] + 0.5, 0.22))
        put(seg["close"][0] + 2.3, hit(0.6))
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
            duck = 1 - 0.5 * np.clip(env / 0.05, 0, 1)
            out *= duck[:, None]
            vv = v + 0.1 * _reverb(v, 7)
            out += np.stack([vv, vv], 1) * 1.15
        out *= np.clip((duration - t) / 0.4, 0, 1)[:, None]
        out = np.tanh(out * 1.2) * 0.9
        return (out * 32767).astype(np.int16)
