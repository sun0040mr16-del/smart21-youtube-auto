# -*- coding: utf-8 -*-
"""
스마트21 유튜브 홍보영상 자동 제작기 v1
- episodes/*.json (영상 1편 = 파일 1개)을 읽어
  ① 모션그래픽 영상(1920x1080, 자막 포함, 배경음악)  ② 썸네일(1280x720)
  ③ 업로드 목록(upload_list_자동.csv, youtube_uploader 형식)을 만듭니다.
- 사진·외부 소재 없이 회사 문구와 그래픽만 사용 → 저작권 문제 없음
  (사진을 넣고 싶으면 장면에 "image": "assets/photos/파일.jpg" 지정)

실행:
  python make_video.py                    ← episodes 폴더 전체
  python make_video.py episodes/01_*.json ← 특정 편만
  python make_video.py --thumb-only       ← 썸네일만 다시

필요: Python 3.9+, pillow, numpy, ffmpeg(PATH에 있어야 함)
"""
import csv
import glob
import json
import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = os.path.dirname(os.path.abspath(__file__))

# ─────────────────────────────────────────────
# 설정  ← 여기를 바꾸면 됨
# ─────────────────────────────────────────────
W, H, FPS = 1920, 1080, 30
OUT_DIR = os.path.join(BASE, "output")                 # 영상·썸네일 저장 폴더
FONT_DIR = os.path.join(BASE, "assets", "fonts")       # Pretendard 서체 (OFL 라이선스)
UPLOAD_VIDEO_PREFIX = "videos/"                        # 업로드 목록에 적을 경로 앞부분 (PC: C:\SMART21\youtube_uploader\videos)
SOURCE_NOTE = "자료: smart21m.co.kr · smart21led.com"   # 화면 오른쪽 아래 출처 표시
MUSIC_VOLUME = 0.16                                    # 배경음악 크기 (0~1)
MAKE_SHORTS = True                                     # 쇼츠(세로 1080x1920)도 함께 만들기
SHORTS_TIME = "18:00"                                  # 쇼츠 공개 시각 (본편과 같은 날, 퇴근길 모바일 시청 시간)
MUSIC_STYLE = "bright"                                 # 로고송 연주곡: ballad(발라드) / gogo(고고) / bright(경쾌) / tech(추천: 테크) / pad(잔잔한 패드)

# 재생목록 ID  ← 여기를 바꾸면 됨 (유튜브 스튜디오 → 재생목록 주소의 list= 뒤 전체 값)
# 편마다 episodes/*.json 의 "playlist" 에 아래 이름을 적으면 업로드 목록에 ID가 들어감
PLAYLISTS = {
    "회사소개": "PLLyXsY-RJv68",     # 회사·제품 소개 (PLLyXsY-RJv68…)
    "LED전광판": "PLb7lhbEPLjt4",    # (PLb7lhbEPLjt4…)
    "DID": "PLSn5Ky_7gmh4",          # DID·디지털 사이니지 (PLSn5Ky_7gmh4…)
    "키오스크": "PLGNyB24SR-Ps",     # (PLGNyB24SR-Ps…)
    "ESL": "PLY7oKnyxOi2U",          # (PLY7oKnyxOi2U…)
    "시공사례": "PLOiZRjr2Z6Sc",     # 시공 사례 (PLOiZRjr2Z6Sc…)
}

# 엔딩 화면 연락처  ← 여기를 바꾸면 됨 (첫 줄은 크게 시안색)
CONTACT_LINES = [
    "TEL 1899-2021",
    "제품상담  est.smart21m.co.kr",
    "smart21m.co.kr  ·  led.smart21m.co.kr  ·  smart21led.com",
    "상담시간  평일 10:00 ~ 17:00",
]
THUMB_CONTACT = "TEL 1899-2021 · est.smart21m.co.kr"     # 썸네일 아래 문구

# 색상 (네이비·골드·시안)
NAVY = (8, 20, 43)
NAVY2 = (14, 33, 66)
NAVY3 = (22, 48, 92)
GOLD = (214, 170, 82)
CYAN = (34, 211, 238)
WHITE = (245, 247, 250)
GRAY = (160, 176, 200)


def font(weight, size):
    """weight: Regular / Medium / SemiBold / Bold / ExtraBold / Black"""
    return ImageFont.truetype(os.path.join(FONT_DIR, f"Pretendard-{weight}.otf"), size)


# ─────────────────────────────────────────────
# 글자 → 이미지 레이어
# ─────────────────────────────────────────────
def wrap(text, fnt, max_w):
    """한글 줄바꿈: 단어 단위 우선, 너무 길면 글자 단위"""
    lines = []
    for para in str(text).split("\n"):
        cur = ""
        for word in para.split(" "):
            test = (cur + " " + word).strip()
            if fnt.getlength(test) <= max_w:
                cur = test
                continue
            if cur:
                lines.append(cur)
            cur = ""
            for ch in word:
                if fnt.getlength(cur + ch) > max_w and cur:
                    lines.append(cur)
                    cur = ch
                else:
                    cur += ch
        lines.append(cur)
    return lines


def text_layer(text, fnt, color, max_w=1600, spacing=1.25, align="left", hl=None):
    """여러 줄 글자 이미지. hl=[강조할 단어들] 은 골드로 표시"""
    lines = wrap(text, fnt, max_w)
    asc, desc = fnt.getmetrics()
    lh = int((asc + desc) * spacing)
    w = int(max(fnt.getlength(l) for l in lines)) + 8 if lines else 8
    img = Image.new("RGBA", (max(w, 8), lh * len(lines) + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, l in enumerate(lines):
        x = 0
        if align == "center":
            x = (w - fnt.getlength(l)) / 2
        _draw_hl(d, (x, i * lh), l, fnt, color, hl)
    return img


def _draw_hl(d, pos, line, fnt, color, hl):
    if not hl:
        d.text(pos, line, font=fnt, fill=color)
        return
    x, y = pos
    i = 0
    while i < len(line):
        hit = next((h for h in hl if line.startswith(h, i)), None)
        seg = hit if hit else line[i]
        d.text((x, y), seg, font=fnt, fill=GOLD if hit else color)
        x += fnt.getlength(seg)
        i += len(seg)


def rounded(size, radius, fill, outline=None, width=2):
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius, fill=fill, outline=outline, width=width)
    return img


# ─────────────────────────────────────────────
# 배경: 네이비 그라데이션 + LED 도트 + 흐르는 시안 빛
# ─────────────────────────────────────────────
def make_background():
    y = np.linspace(0, 1, H)[:, None]
    x = np.linspace(0, 1, W)[None, :]
    t = np.clip(0.55 * y + 0.45 * x, 0, 1)[..., None]
    base = (np.array(NAVY) * (1 - t) + np.array((5, 12, 28)) * t).astype(np.uint8)
    bg = Image.fromarray(np.repeat(base, 1, axis=0), "RGB").convert("RGBA")
    dots = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(dots)
    step = 24
    for yy in range(12, H, step):
        for xx in range(12, W, step):
            d.ellipse((xx - 2, yy - 2, xx + 2, yy + 2), fill=(60, 90, 140, 70))
    bg.alpha_composite(dots)
    # 흐르는 빛(시안) – 도트 모양으로 마스크
    glow = Image.new("L", (900, H), 0)
    gd = np.exp(-((np.linspace(-1, 1, 900)) ** 2) * 5)[None, :] * np.ones((H, 1))
    glow = Image.fromarray((gd * 120).astype(np.uint8), "L")
    dot_mask = Image.new("L", (W + 900, H), 0)
    dm = ImageDraw.Draw(dot_mask)
    for yy in range(12, H, step):
        for xx in range(12, W + 900, step):
            dm.ellipse((xx - 3, yy - 3, xx + 3, yy + 3), fill=255)
    return bg, glow, dot_mask


def background_frame(bgpack, t):
    bg, glow, dot_mask = bgpack
    frame = bg.copy()
    pos = int((t * 160) % (W + 900)) - 900
    band = Image.new("L", (W, H), 0)
    band.paste(glow, (pos, 0))
    band = Image.composite(band, Image.new("L", (W, H), 0), dot_mask.crop((0, 0, W, H)))
    layer = Image.new("RGBA", (W, H), CYAN + (0,))
    layer.putalpha(band)
    frame.alpha_composite(layer)
    return frame


# ─────────────────────────────────────────────
# 장면 레이아웃 → [(레이어, x, y, 등장시각)]
# ─────────────────────────────────────────────
LEFT = 150
TOP = 150


def kicker(text, y=TOP):
    return (text_layer(text, font("Bold", 30), CYAN), LEFT, y, 0.0)


def lay_title(s):
    els = []
    if s.get("kicker"):
        els.append(kicker(s["kicker"], 260))
    head = text_layer(s["head"], font("ExtraBold", 96), WHITE, 1600, 1.18, hl=s.get("hl"))
    els.append((head, LEFT, 320, 0.25))
    bar_y = 320 + head.height + 30
    els.append((rounded((160, 8), 4, GOLD), LEFT, bar_y, 0.5))
    if s.get("sub"):
        els.append((text_layer(s["sub"], font("Medium", 40), GRAY, 1500, 1.4), LEFT, bar_y + 50, 0.7))
    return els


def lay_feature(s):
    """한 가지를 크게 소개 (예: COB) — 왼쪽 큰 이름, 오른쪽 설명·특징"""
    els = []
    if s.get("kicker"):
        els.append(kicker(s["kicker"]))
    card = rounded((560, 560), 36, NAVY2 + (235,), outline=GOLD, width=3)
    d = ImageDraw.Draw(card)
    big = font("Black", 150 if len(s["name"]) <= 4 else 96)
    nw = big.getlength(s["name"])
    d.text(((560 - nw) / 2, 150), s["name"], font=big, fill=GOLD)
    if s.get("en"):
        f = font("SemiBold", 30)
        d.text(((560 - f.getlength(s["en"])) / 2, 350), s["en"], font=f, fill=CYAN)
    els.append((card, LEFT, 240, 0.1))
    x2 = LEFT + 640
    y = 250
    desc = text_layer(s.get("desc", ""), font("Bold", 50), WHITE, 980, 1.3, hl=s.get("hl"))
    els.append((desc, x2, y, 0.35))
    y += desc.height + 40
    for i, p in enumerate(s.get("points", [])):
        row = Image.new("RGBA", (1000, 70), (0, 0, 0, 0))
        rd = ImageDraw.Draw(row)
        rd.ellipse((0, 18, 22, 40), fill=CYAN)
        rd.text((44, 6), p, font=font("Medium", 40), fill=WHITE)
        els.append((row, x2, y, 0.7 + i * 0.45))
        y += 76
    if s.get("foot"):
        els.append((text_layer(s["foot"], font("SemiBold", 36), GOLD, 980), x2, y + 20, 0.9 + len(s.get("points", [])) * 0.45))
    return els


def lay_list(s):
    """제목 + 번호 목록 (항목: "제목|설명")"""
    els = []
    if s.get("kicker"):
        els.append(kicker(s["kicker"]))
    head = text_layer(s["head"], font("ExtraBold", 66), WHITE, 1620, hl=s.get("hl"))
    els.append((head, LEFT, TOP + 50, 0.1))
    items = s["items"]
    y = TOP + 70 + head.height + 40
    gap = 118 if len(items) <= 4 else 100 if len(items) == 5 else 86
    for i, it in enumerate(items):
        t, _, sub = it.partition("|")
        row = Image.new("RGBA", (1640, gap - 10), (0, 0, 0, 0))
        rd = ImageDraw.Draw(row)
        rd.rounded_rectangle((0, 8, 64, 72), 14, fill=GOLD)
        num = str(i + 1)
        nf = font("Black", 40)
        rd.text((32 - nf.getlength(num) / 2, 13), num, font=nf, fill=NAVY)
        tf = font("Bold", 46)
        rd.text((96, 10), t, font=tf, fill=WHITE)
        if sub:
            rd.text((96 + tf.getlength(t) + 30, 18), sub, font=font("Medium", 36), fill=GRAY)
        els.append((row, LEFT, y, 0.5 + i * 0.55))
        y += gap
    return els


def lay_cards(s):
    """2~4개 카드 나란히 (cards: [{name, lines[], foot}])"""
    els = []
    if s.get("kicker"):
        els.append(kicker(s["kicker"]))
    head = text_layer(s["head"], font("ExtraBold", 64), WHITE, 1620, hl=s.get("hl"))
    els.append((head, LEFT, TOP + 50, 0.1))
    cards = s["cards"]
    n = len(cards)
    gap = 36
    cw = int((W - 2 * LEFT - gap * (n - 1)) / n)
    y = TOP + 70 + head.height + 50
    lf = font("Medium", 38 if n <= 3 else 34)
    need = max(150 + sum(len(wrap(l, lf, cw - 90)) * 52 + 14 for l in c.get("lines", []))
               + (110 if c.get("foot") else 30) for c in cards)
    ch = min(860 - y, max(need, 380))
    for i, c in enumerate(cards):
        img = rounded((cw, ch), 28, NAVY2 + (235,), outline=NAVY3, width=2)
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, cw - 1, 12), 6, fill=CYAN if i % 2 == 0 else GOLD)
        nf = font("ExtraBold", 50 if n <= 3 else 42)
        d.text((40, 50), c["name"], font=nf, fill=GOLD if c.get("gold") else WHITE)
        yy = 140
        for ln in c.get("lines", []):
            for wl in wrap(ln, lf, cw - 90):
                d.text((40, yy), wl, font=lf, fill=WHITE)
                yy += 52
            yy += 14
        if c.get("foot"):
            ff = font("SemiBold", 30 if n <= 3 else 28)
            fl = wrap(c["foot"], ff, cw - 80)
            fy = ch - 40 - 40 * len(fl)
            d.line((40, fy - 20, cw - 40, fy - 20), fill=NAVY3, width=2)
            for k, l in enumerate(fl):
                d.text((40, fy + k * 40), l, font=ff, fill=CYAN)
        els.append((img, LEFT + i * (cw + gap), y, 0.45 + i * 0.5))
    return els


def lay_steps(s):
    """단계 흐름 (steps: ["이름|설명", ...])"""
    els = []
    if s.get("kicker"):
        els.append(kicker(s["kicker"]))
    head = text_layer(s["head"], font("ExtraBold", 64), WHITE, 1620, hl=s.get("hl"))
    els.append((head, LEFT, TOP + 50, 0.1))
    steps = s["steps"]
    n = len(steps)
    gap = 24
    cw = int((W - 2 * LEFT - gap * (n - 1)) / n)
    y = 520
    for i, st in enumerate(steps):
        name, _, sub = st.partition("|")
        img = rounded((cw, 330), 24, NAVY2 + (235,), outline=GOLD if i == n - 1 else NAVY3, width=2)
        d = ImageDraw.Draw(img)
        d.text((30, 30), f"STEP {i + 1:02d}", font=font("Bold", 26), fill=CYAN)
        yy = 90
        for l in wrap(name, font("ExtraBold", 42), cw - 50):
            d.text((30, yy), l, font=font("ExtraBold", 42), fill=WHITE)
            yy += 54
        yy += 10
        for l in wrap(sub, font("Medium", 28), cw - 50):
            d.text((30, yy), l, font=font("Medium", 28), fill=GRAY)
            yy += 40
        els.append((img, LEFT + i * (cw + gap), y, 0.4 + i * 0.45))
    return els


def lay_stats(s):
    """큰 숫자 (stats: ["값|설명", ...])"""
    els = []
    if s.get("kicker"):
        els.append(kicker(s["kicker"]))
    head = text_layer(s["head"], font("ExtraBold", 64), WHITE, 1620, hl=s.get("hl"))
    els.append((head, LEFT, TOP + 50, 0.1))
    stats = s["stats"]
    n = len(stats)
    gap = 36
    cw = int((W - 2 * LEFT - gap * (n - 1)) / n)
    for i, st in enumerate(stats):
        v, _, lab = st.partition("|")
        img = rounded((cw, 330), 28, NAVY2 + (235,), outline=NAVY3, width=2)
        d = ImageDraw.Draw(img)
        vf = font("Black", 84 if len(v) <= 7 else 64)
        while vf.getlength(v) > cw - 60 and vf.size > 40:
            vf = font("Black", vf.size - 4)
        d.text(((cw - vf.getlength(v)) / 2, 70), v, font=vf, fill=GOLD)
        ly = 200
        for l in wrap(lab, font("Medium", 32), cw - 60):
            lf = font("Medium", 32)
            d.text(((cw - lf.getlength(l)) / 2, ly), l, font=lf, fill=WHITE)
            ly += 44
        els.append((img, LEFT + i * (cw + gap), 500, 0.4 + i * 0.4))
    return els


def lay_cta(s):
    els = []
    els.append((text_layer("SMART21", font("Black", 120), GOLD), LEFT, 170, 0.0))
    els.append((text_layer(s.get("head", "설치 공간과 원하는 크기만 알려주세요"), font("ExtraBold", 68), WHITE, 1620), LEFT, 340, 0.3))
    lines = s.get("lines") or CONTACT_LINES
    y = 480
    for i, l in enumerate(lines):
        f = font("Bold", 56) if i == 0 else font("Medium", 44)
        els.append((text_layer(l, f, CYAN if i == 0 else WHITE, 1620), LEFT, y, 0.7 + i * 0.3))
        y += 90 if i == 0 else 70
    return els


LAYOUTS = {"title": lay_title, "feature": lay_feature, "list": lay_list, "cards": lay_cards,
           "steps": lay_steps, "stats": lay_stats, "cta": lay_cta}


# ─────────────────────────────────────────────
# 공통 화면 요소 (로고·출처·자막·진행바)
# ─────────────────────────────────────────────
def chrome_layer(ep):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((LEFT, 60), "SMART21", font=font("Black", 34), fill=GOLD)
    d.text((LEFT + 170, 66), ep.get("series", "LED · DID · KIOSK · ESL"), font=font("Medium", 26), fill=GRAY)
    f = font("Regular", 22)
    d.text((W - 60 - f.getlength(SOURCE_NOTE), H - 44), SOURCE_NOTE, font=f, fill=(120, 136, 165))
    return img


def caption_layer(text):
    if not text:
        return None
    f = font("SemiBold", 40)
    lines = wrap(text, f, 1500)[:2]
    lh = 56
    bw = int(max(f.getlength(l) for l in lines)) + 80
    bh = lh * len(lines) + 34
    img = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, bw - 1, bh - 1), 16, fill=(4, 10, 24, 215))
    for i, l in enumerate(lines):
        d.text(((bw - f.getlength(l)) / 2, 16 + i * lh), l, font=f, fill=WHITE)
    return img, (W - bw) // 2, H - 80 - bh


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def with_alpha(img, a, cache, key):
    q = round(a * 12) / 12
    k = (key, q)
    if k not in cache:
        if q >= 1:
            cache[k] = img
        else:
            im = img.copy()
            al = im.getchannel("A").point(lambda v: int(v * q))
            im.putalpha(al)
            cache[k] = im
    return cache[k]


# ─────────────────────────────────────────────
# 배경음악: 직접 합성한 잔잔한 패드 (저작권 없음)
# ─────────────────────────────────────────────
def make_music(path, dur, sr=44100):
    t = np.arange(int(dur * sr)) / sr
    chords = [[220.0, 277.18, 329.63, 440.0], [196.0, 246.94, 293.66, 392.0],
              [174.61, 220.0, 261.63, 349.23], [196.0, 246.94, 293.66, 392.0]]  # A-G-F-G
    seg = 4.0
    out = np.zeros_like(t)
    for i, start in enumerate(np.arange(0, dur, seg)):
        c = chords[i % len(chords)]
        m = (t >= start - 0.6) & (t < start + seg + 0.6)
        tt = t[m] - start
        env = np.clip(np.minimum((tt + 0.6) / 1.2, (seg + 0.6 - tt) / 1.2), 0, 1)
        sig = sum(np.sin(2 * np.pi * f * t[m]) * (0.5 if j == 0 else 0.3) + 0.12 * np.sin(2 * np.pi * f * 2.003 * t[m])
                  for j, f in enumerate(c))
        out[m] += sig * env
    # 가벼운 리듬(펄스)
    pulse = (np.sin(2 * np.pi * 2.0 * t) > 0.95).astype(float)
    pulse = np.convolve(pulse, np.exp(-np.linspace(0, 8, 2000)), mode="same")
    out += 0.15 * pulse * np.sin(2 * np.pi * 880 * t)
    fade = np.clip(np.minimum(t / 1.5, (dur - t) / 2.0), 0, 1)
    out = out / (np.max(np.abs(out)) + 1e-9) * MUSIC_VOLUME * fade
    pcm = (np.stack([out, out], axis=1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


# ─────────────────────────────────────────────
# 영상 렌더링
# ─────────────────────────────────────────────
def short_base(ep):
    """쇼츠(세로) 고정 배경: 위 제목, 아래 연락처"""
    VW, VH = 1080, 1920
    bg = make_background()[0].resize((3413, 1920)).crop((1166, 0, 1166 + VW, VH))
    d = ImageDraw.Draw(bg)
    d.text((70, 120), "SMART21", font=font("Black", 56), fill=GOLD)
    y = 230
    for i, line in enumerate(ep["thumb"]["lines"]):
        f = font("Black", 92 if len(line) <= 10 else 76)
        _draw_hl(d, (70, y), line, f, WHITE, ep["thumb"].get("hl"))
        y += int(f.size * 1.25)
    d.rectangle((0, 560 - 4, VW, 560), fill=CYAN)
    d.rectangle((0, 560 + 608, VW, 560 + 608 + 4), fill=CYAN)
    d.text((70, 1660), "TEL 1899-2021", font=font("ExtraBold", 64), fill=CYAN)
    d.text((70, 1750), "제품상담 est.smart21m.co.kr", font=font("SemiBold", 44), fill=WHITE)
    return bg


def short_caption(text):
    if not text:
        return None
    f = font("Bold", 54)
    lines = wrap(text, f, 940)[:3]
    img = Image.new("RGBA", (1080, 80 * len(lines) + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, l in enumerate(lines):
        d.text(((1080 - f.getlength(l)) / 2, i * 80), l, font=f, fill=WHITE)
    return img


def render_video(ep, out_mp4, vertical=False):
    """vertical=True 이면 쇼츠용 1080x1920 (본편 화면을 가운데에 넣고 위 제목·아래 자막)"""
    scenes = ep["scenes"]
    total = sum(s.get("dur", 6) for s in scenes)
    bgpack = make_background()
    chrome = chrome_layer(ep)
    wav = out_mp4[:-4] + "_music.wav"
    style = ep.get("music", MUSIC_STYLE)               # 편마다 "music": "ballad" 처럼 따로 지정 가능
    if style != "pad":
        from smart21_music import make_logo_music
        make_logo_music(wav, total, MUSIC_VOLUME + 0.04, style)
    else:
        make_music(wav, total)
    OW, OH = (1080, 1920) if vertical else (W, H)
    vbase = short_base(ep) if vertical else None
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}",
           "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out_mp4]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t_global = 0.0
    for si, s in enumerate(scenes):
        dur = s.get("dur", 6)
        els = LAYOUTS[s["type"]](s)
        if s.get("image"):  # 선택: 실제 사진 넣기 (오른쪽)
            ph = Image.open(os.path.join(BASE, s["image"])).convert("RGBA")
            ph.thumbnail((760, 560))
            els.append((ph, W - LEFT - ph.width, 260, 0.3))
        cap = caption_layer(s.get("cap", "")) if not vertical else None
        vcap = short_caption(s.get("cap", "")) if vertical else None
        cache = {}
        nframes = int(round(dur * FPS))
        for fi in range(nframes):
            t = fi / FPS
            frame = background_frame(bgpack, t_global + t)
            out_a = ease((dur - t) / 0.35) if si < len(scenes) - 1 else ease((dur - t) / 0.8)
            for k, (img, x, y, t0) in enumerate(els):
                a = ease((t - t0) / 0.45) * out_a
                if a <= 0.01:
                    continue
                dy = int((1 - ease((t - t0) / 0.45)) * 36)
                frame.alpha_composite(with_alpha(img, a, cache, k), (int(x), int(y + dy)))
            frame.alpha_composite(chrome)
            if cap:
                a = ease((t - 0.2) / 0.3) * out_a
                if a > 0.01:
                    frame.alpha_composite(with_alpha(cap[0], a, cache, "cap"), (cap[1], cap[2]))
            prog = (t_global + t) / total
            if vertical:
                vf = vbase.copy()
                vf.alpha_composite(frame.resize((1080, 608), Image.BILINEAR), (0, 560))
                if vcap:
                    a = ease((t - 0.2) / 0.3) * out_a
                    if a > 0.01:
                        vf.alpha_composite(with_alpha(vcap, a, cache, "vcap"), (0, 1250))
                frame = vf
            # 진행바
            d = ImageDraw.Draw(frame)
            d.rectangle((0, OH - 8, int(OW * prog), OH), fill=GOLD)
            proc.stdin.write(frame.convert("RGB").tobytes())
        t_global += dur
    proc.stdin.close()
    proc.wait()
    os.remove(wav)
    return total


# ─────────────────────────────────────────────
# 썸네일 (1280x720)
# ─────────────────────────────────────────────
def render_thumb(ep, out_jpg):
    th = ep["thumb"]
    tw, thh = 1280, 720
    bg = make_background()[0].resize((tw, thh))
    img = bg.copy()
    d = ImageDraw.Draw(img)
    # 오른쪽 장식: LED 픽셀 블록
    for r in range(9):
        for c in range(9):
            v = (math.sin(r * 0.7 + c * 0.5) + 1) / 2
            col = tuple(int(NAVY3[k] * (1 - v) + CYAN[k] * v) for k in range(3))
            x0, y0 = 900 + c * 36, 150 + r * 36
            d.rounded_rectangle((x0, y0, x0 + 30, y0 + 30), 6, fill=col + (int(110 + 120 * v),))
    shade = Image.new("RGBA", (tw, thh), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for x in range(tw):
        a = int(max(0, 230 - x * 0.22))
        sd.line((x, 0, x, thh), fill=NAVY + (a,))
    img.alpha_composite(shade)
    d = ImageDraw.Draw(img)
    # 배지
    bf = font("ExtraBold", 34)
    bw = bf.getlength(th["badge"]) + 44
    d.rounded_rectangle((60, 60, 60 + bw, 116), 12, fill=GOLD)
    d.text((82, 66), th["badge"], font=bf, fill=NAVY)
    # 큰 글자 2~3줄
    y = 170
    for i, line in enumerate(th["lines"]):
        size = 108 if len(line) <= 9 else 88 if len(line) <= 12 else 72
        f = font("Black", size)
        col = CYAN if i == th.get("cyan_line", -1) else WHITE
        # 테두리(가독성)
        for dx, dy in [(-3, 0), (3, 0), (0, -3), (0, 3), (3, 3)]:
            d.text((60 + dx, y + dy), line, font=f, fill=(3, 8, 20))
        _draw_hl(d, (60, y), line, f, col, th.get("hl"))
        y += int(size * 1.22)
    if th.get("sub"):
        d.text((64, y + 14), th["sub"], font=font("Bold", 38), fill=GRAY)
    d.text((60, thh - 80), "SMART21", font=font("Black", 44), fill=GOLD)
    d.text((290, thh - 70), THUMB_CONTACT, font=font("SemiBold", 30), fill=WHITE)
    d.rectangle((0, thh - 10, tw, thh), fill=CYAN)
    img.convert("RGB").save(out_jpg, quality=90)


# ─────────────────────────────────────────────
# 업로드 목록 (youtube_uploader 형식)
# ─────────────────────────────────────────────
def write_upload_csv(eps, path):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["파일", "제목", "설명", "태그", "공개설정", "예약시간", "썸네일", "재생목록ID", "카테고리"])
        for ep in eps:
            name = ep["file"]
            w.writerow([UPLOAD_VIDEO_PREFIX + name + ".mp4", ep["title"], ep["description"], ",".join(ep["tags"]),
                        "비공개", ep["publish_at"], UPLOAD_VIDEO_PREFIX + name + ".jpg",
                        PLAYLISTS.get(ep.get("playlist", ""), ep.get("playlist", "")), "28"])
            if MAKE_SHORTS:  # 쇼츠: 같은 날 SHORTS_TIME 에 공개, 제목에 #Shorts
                short_title = (ep["thumb"]["lines"][0] + " " + ep["thumb"]["lines"][1] + " #Shorts")[:100]
                short_desc = ep["description"].split("\n\n")[0] + "\n\n전체 영상은 채널에서 확인하세요.\n\n#Shorts #스마트21"
                w.writerow([UPLOAD_VIDEO_PREFIX + name + "_쇼츠.mp4", short_title, short_desc, ",".join(ep["tags"][:6]),
                            "비공개", ep["publish_at"][:10] + " " + SHORTS_TIME, "",
                            PLAYLISTS.get(ep.get("playlist", ""), ""), "28"])


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    thumb_only = "--thumb-only" in sys.argv
    files = args or sorted(glob.glob(os.path.join(BASE, "episodes", "*.json")))
    os.makedirs(OUT_DIR, exist_ok=True)
    eps = []
    for fp in files:
        with open(fp, encoding="utf-8") as f:
            ep = json.load(f)
        eps.append(ep)
        mp4 = os.path.join(OUT_DIR, ep["file"] + ".mp4")
        jpg = os.path.join(OUT_DIR, ep["file"] + ".jpg")
        render_thumb(ep, jpg)
        if not thumb_only:
            sec = render_video(ep, mp4)
            print(f"완료: {ep['file']}  ({sec:.0f}초)  예약 {ep['publish_at']}")
            if MAKE_SHORTS:
                render_video(ep, os.path.join(OUT_DIR, ep["file"] + "_쇼츠.mp4"), vertical=True)
                print(f"  쇼츠: {ep['file']}_쇼츠.mp4")
        else:
            print(f"썸네일: {jpg}")
    write_upload_csv(eps, os.path.join(OUT_DIR, "upload_list_자동.csv"))
    print("업로드 목록:", os.path.join(OUT_DIR, "upload_list_자동.csv"))


if __name__ == "__main__":
    main()
