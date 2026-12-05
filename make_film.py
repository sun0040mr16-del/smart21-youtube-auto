# -*- coding: utf-8 -*-
"""
스마트21 실사형 '브랜드 필름' 제작기  (2026-11-25 사장님 요청: "실사처럼, 사람이 만든 것처럼")

episodes/*.json 에 "film" 항목이 있는 편은 기존 슬라이드 대신 이 제작기로 만듭니다.
  - 실사 소재만 사용: assets/clips (회사 4K 홍보영상에서 글자 없는 장면만 잘라낸 클립)
                     assets/photos (홈페이지 제품 사진)
  - 사진은 카메라가 천천히 다가가는 움직임 + 미세한 손떨림
  - 영화 느낌 색보정(필름 톤 · 빛 번짐 · 가장자리 어둡게 · 필름 입자)
  - 하단 작은 자막(다큐 스타일) + 실제 SMART21 로고 엔딩
  - 음악: film_music.py 자체 작곡 (저작권 문제 없음)

"film" 형식 (episodes json 안)
  "film": {
    "shots": [
      {"clip": "esl_staff_shelf", "dur": 4.2, "in": "fade",           ← 영상 클립 (assets/clips/이름.mp4)
       "cap": {"kicker": "ESL", "text": "첫 줄\\n둘째 줄", "chips": ["작은 칩1", "칩2"]}},
      {"photo": "p_ecolor.webp", "dur": 3.6, "zoom": [1.0, 1.12],     ← 사진 (assets/photos)
       "from": [0.5, 0.5], "to": [0.45, 0.6], "cap": {...}}
    ],
    "end_sub": "엔딩 로고 아래 한 줄",  "end_note": "※ 일반 사양 …(선택)",  "end_extra": "esl.smart21m.co.kr(선택)",
    "thumb_photo": "p_ecolor.webp", "thumb_focus": [0.6, 0.6]
  }
  "in": "fade" = 앞 장면과 부드럽게 겹침, 생략 = 바로 전환(컷)
  영상 클립이 dur 보다 짧으면 자동으로 천천히(슬로모션) 재생

직접 실행(테스트):  python make_film.py episodes/07_outdoor_led.json        → output/ 에 본편·썸네일
                    python make_film.py episodes/07_outdoor_led.json --short → 쇼츠(세로)
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from film_music import make_score

HERE = os.path.dirname(os.path.abspath(__file__))
CLIP_DIR = os.path.join(HERE, "assets", "clips")
PHOTO_DIR = os.path.join(HERE, "assets", "photos")
FONT_DIR = os.path.join(HERE, "assets", "fonts")
FPS = 30
XF = 0.5                      # 장면 겹침(크로스페이드) 초
END_DUR = 5.5                 # 엔딩 길이(초)
GOLD = (212, 175, 106)
NAVY = (10, 22, 48)
# 엔딩 연락처 (홍보 표기 고정값)   ← 여기를 바꾸면 됨
CONTACT_BIG = "상담  1899-2021"
CONTACT_WEB = "est.smart21m.co.kr   ·   smart21m.co.kr"
CONTACT_TIME = "상담 평일 10:00 ~ 17:00"
# 제품 사진 보여주는 방식 (2026-11-27 사장님 요청: "제품이 너무 크게 나와 홍보 효과가 떨어짐")  ← 여기를 바꾸면 됨
#   True  : 사진 전체(제품 전체)가 화면 안에 들어오게 맞춤. 남는 좌우는 같은 사진을 흐리게 깔아 채움
#   False : 예전 방식 (화면 비율에 맞춰 위아래를 잘라내고 확대)
PHOTO_FIT = True
PHOTO_FIT_HEIGHT = 0.92       # 제품 사진이 화면 높이에서 차지하는 비율 (작게 하려면 0.85 등)
PHOTO_ZOOM_SCALE = 0.3        # json "zoom" 움직임을 이 비율로 줄임 (1.12 → 약 1.04, 0 이면 움직임 없음)

# ── 실사 모드 (2026-12-05 사장님 요청: "정말 실사처럼, AI가 만들지 않은 것처럼")  ← 여기를 바꾸면 됨
#   True  : 카메라로 찍은 영상 느낌 — 과한 색보정·빛 번짐 빼고 자연색, 매 프레임 다른 필름 입자,
#           렌즈 색번짐, 노출 미세 흔들림, 핸드헬드(손으로 든 카메라) 흔들림, 장식 없는 단순 자막,
#           '휙'·'쿵' 효과음 제거 + 공간 잡음, AI 티가 심한 장면(은하·추상 물결)은 다른 장면으로 교체
#   False : 11/25~12/04 방식 (광고 필름 느낌)
REAL_LOOK = True
REAL_SATURATION = 0.84        # 채도 (1=원본, 낮을수록 차분)
REAL_GRAIN = 3.2              # 필름 입자 세기
REAL_SHAKE_PX = 3.0           # 핸드헬드 흔들림 크기(1920 기준 px). 0 이면 삼각대 고정
REAL_ROOM_TONE = 0.012        # 공간 잡음 크기 (0 이면 없음)
# AI 생성 티가 강한 클립 → 대신 쓸 클립 (실제 촬영 소재가 생기면 assets/real/ 에 넣고 여기서 바꾸면 됨)
CLIP_SWAP = {
    "led_galaxy_concert": "led_auditorium",     # 은하 그림
    "led_lobby_wall": "factory_glove_module",   # 추상 금빛 물결
    "design_3d_cad": "factory_assembly",        # 홀로그램 CAD
}
REAL_DIR = os.path.join(HERE, "assets", "real")   # 회사가 직접 찍은 영상·사진 (있으면 "clip": "real/파일명" 으로 사용)


def font(weight, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, f"Pretendard-{weight}.otf"), size)


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


# ─────────────────────────── 색보정 (크기별로 미리 계산) ───────────────────────────
def _lut():
    x = np.arange(256) / 255.0
    s = x - 0.05 * np.sin(2 * np.pi * x)                     # 부드러운 S커브(대비)
    s = np.clip(0.035 + s * 0.95, 0, 1)                      # 블랙 살짝 띄움(필름 느낌)
    r = np.clip(s + 0.025 * x ** 1.5, 0, 1)                  # 하이라이트 따뜻하게
    g = np.clip(s + 0.004, 0, 1)
    b = np.clip(s + 0.035 * (1 - x) ** 2 - 0.012 * x, 0, 1)  # 그림자 청록
    return [(c * 255).astype(np.uint8) for c in (r, g, b)]


LUT = _lut()
_GRADE = {}


def _grade_pack(w, h):
    if (w, h) not in _GRADE:
        yy, xx = np.mgrid[0:h, 0:w]
        d = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
        vig = (1 - 0.28 * np.clip(d - 0.35, 0, 1) ** 1.6)[..., None].astype(np.float32)
        rng = np.random.default_rng(7)
        grain = [np.repeat(np.repeat((rng.standard_normal((h // 2, w // 2, 1)) * 4.0).astype(np.float32), 2, 0), 2, 1)
                 for _ in range(4)]
        _GRADE[(w, h)] = (vig, grain)
    return _GRADE[(w, h)]


def _shake(t, seed, amp):
    """사람 손으로 든 카메라처럼 불규칙한 흔들림 (x, y) — 주기가 서로 안 맞는 사인파 합"""
    r = seed * 1.7
    x = (0.55 * math.sin(t * 0.37 * 6.283 + r) + 0.3 * math.sin(t * 0.83 * 6.283 + r * 2.1)
         + 0.15 * math.sin(t * 2.3 * 6.283 + r * 0.7))
    y = (0.5 * math.sin(t * 0.29 * 6.283 + r * 1.3) + 0.32 * math.sin(t * 0.97 * 6.283 + r * 0.4)
         + 0.18 * math.sin(t * 1.9 * 6.283 + r * 2.9))
    return x * amp, y * amp


def _lut_real():
    x = np.arange(256) / 255.0
    s = x - 0.018 * np.sin(2 * np.pi * x)                    # 아주 약한 대비
    s = np.clip(0.02 + s * 0.965, 0, 1)                      # 블랙 살짝 띄움
    s = np.where(s > 0.82, 0.82 + (s - 0.82) * 0.8, s)       # 하이라이트 부드럽게 눌러줌(카메라 롤오프)
    r = np.clip(s + 0.008 * x, 0, 1)
    b = np.clip(s - 0.006 * x, 0, 1)
    return [(c * 255).astype(np.uint8) for c in (r, s, b)]


LUT_REAL = _lut_real()


def grade_real(img, fi):
    """실사 모드 색보정: 자연색 + 살짝 부드럽게 + 렌즈 색번짐 + 매 프레임 다른 입자 + 노출 미세 변화"""
    w, h = img.size
    vig, _ = _grade_pack(w, h)
    soft = img.filter(ImageFilter.GaussianBlur(0.8 * w / 1920))          # AI 그림 특유의 과한 선명함 줄이기
    a = np.asarray(Image.blend(img, soft, 0.45)).astype(np.float32)
    g = a @ np.array([0.299, 0.587, 0.114], np.float32)
    a = g[..., None] + (a - g[..., None]) * REAL_SATURATION
    a = np.clip(a, 0, 255).astype(np.uint8)
    a = np.stack([LUT_REAL[c][a[..., c]] for c in range(3)], -1).astype(np.float32)
    k = max(1, int(round(w / 1920)))
    a[..., 0] = np.roll(a[..., 0], k, 1)                                  # 렌즈 색번짐(빨강·파랑 1px 어긋남)
    a[..., 2] = np.roll(a[..., 2], -k, 1)
    a *= (1 - (1 - vig) * 0.6)
    a *= 1 + 0.006 * math.sin(fi * 0.71) + 0.004 * math.sin(fi * 2.3)    # 노출 미세 흔들림
    rng = np.random.default_rng(fi * 7919 + 3)
    gr = rng.standard_normal((h // 2, w // 2), dtype=np.float32) * REAL_GRAIN
    gr = np.repeat(np.repeat(gr, 2, 0), 2, 1)[:h, :w]
    lum = g[:h, :w] / 255.0
    a += (gr * (0.6 + 1.6 * lum * (1 - lum)))[..., None]                 # 중간 밝기에 입자 더
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def grade(img, fi):
    if REAL_LOOK:
        return grade_real(img, fi)
    w, h = img.size
    vig, grain = _grade_pack(w, h)
    a = np.asarray(img)
    a = np.stack([LUT[c][a[..., c]] for c in range(3)], -1)
    small = Image.fromarray(a).resize((w // 8, h // 8), Image.BILINEAR)
    sa = np.clip(np.asarray(small).astype(np.float32) - 170, 0, None) * 1.4
    glow = Image.fromarray(sa.astype(np.uint8)).filter(ImageFilter.GaussianBlur(6)).resize((w, h), Image.BILINEAR)
    f = a.astype(np.float32) + np.asarray(glow).astype(np.float32) * 0.35
    f *= vig
    f += grain[fi % len(grain)]
    return Image.fromarray(np.clip(f, 0, 255).astype(np.uint8))


# ─────────────────────────── 소재 ───────────────────────────
class ClipShot:
    """영상 클립 → (w,h) 프레임. 클립이 짧으면 천천히 재생, 아주 느린 디지털 줌"""

    def __init__(self, shot, w, h):
        self.w, self.h = w, h
        name = shot["clip"]
        if REAL_LOOK:
            name = CLIP_SWAP.get(name, name)
        if name.startswith("real/"):
            src = os.path.join(REAL_DIR, name[5:])
            src = src if os.path.splitext(src)[1] else src + ".mp4"
        else:
            src = os.path.join(CLIP_DIR, name + ".mp4")
        sw, sh = 1920, 1080
        try:                                     # 휴대폰 영상 등 크기가 다른 소재도 사용 가능
            out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                  "stream=width,height", "-of", "csv=p=0", src], stdout=subprocess.PIPE, text=True).stdout
            sw, sh = [int(v) for v in out.strip().split(",")[:2]]
        except (ValueError, OSError):
            pass
        self.seed = sum(map(ord, name)) % 97
        # 출력 비율에 맞게 가운데(또는 vx 위치)를 잘라냄
        if w / h < sw / sh:
            cw = int(sh * w / h)
            cx = int(min(max(shot.get("vx", 0.5) * sw - cw / 2, 0), sw - cw))
            vf = f"crop={cw}:{sh}:{cx}:0,scale={w}:{h}:flags=lanczos"
        elif abs(w / h - sw / sh) > 0.01:        # 세로 영상 등 → 가운데를 화면 비율로 잘라냄
            ch = int(sw * h / w)
            vf = f"crop={sw}:{ch}:0:{max(0, (sh - ch) // 2)},scale={w}:{h}:flags=lanczos"
        else:
            vf = f"scale={w}:{h}:flags=lanczos"
        cmd = ["ffmpeg", "-v", "error", "-ss", str(shot.get("ss", 0)), "-t", str(shot["dur"] + 0.3), "-i", src, "-vf", vf + f",fps={FPS}",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        raw = subprocess.run(cmd, stdout=subprocess.PIPE, check=True).stdout
        n = len(raw) // (w * h * 3)
        self.frames = [Image.frombytes("RGB", (w, h), raw[i * w * h * 3:(i + 1) * w * h * 3]) for i in range(n)]
        self.need = int(round(shot["dur"] * FPS))

    def frame(self, i):
        k = len(self.frames)
        j = int(i * min(1.0, (k - 1) / max(1, self.need - 1)))
        im = self.frames[min(j, k - 1)]
        if REAL_LOOK:                            # 일정한 디지털 줌 대신 손으로 든 카메라 흔들림
            sx, sy = _shake(i / FPS, self.seed, REAL_SHAKE_PX * self.w / 1920)
            z = 1.025
        else:
            sx = sy = 0
            z = 1 + 0.03 * i / max(1, self.need)
        cw, ch = self.w / z, self.h / z
        x0, y0 = (self.w - cw) / 2 + sx, (self.h - ch) / 2 + sy
        return im.transform((self.w, self.h), Image.EXTENT, (x0, y0, x0 + cw, y0 + ch), Image.BICUBIC)


class PhotoShot:
    """사진 1장을 카메라로 찍은 것처럼: 천천히 다가가기/흐르기 + 미세 손떨림"""

    def __init__(self, shot, w, h):
        self.w, self.h = w, h
        ph = shot["photo"]
        im = Image.open(os.path.join(REAL_DIR, ph[5:]) if ph.startswith("real/") else os.path.join(PHOTO_DIR, ph))
        try:                                     # 휴대폰 사진 회전 정보 반영
            from PIL import ImageOps
            im = ImageOps.exif_transpose(im)
        except Exception:
            pass
        im = im.convert("RGB")
        fx, fy = shot.get("focus", [0.5, 0.5])
        iw, ih = im.size
        fit = shot.get("fit", PHOTO_FIT)    # 썸네일은 "fit": False (제목 글자 자리 때문에 예전 방식)
        if fit:
            im = self._fit(im, int(w * 1.25), int(h * 1.25))
        elif iw / ih > w / h:
            nw = int(ih * w / h)
            x0 = int(min(max(fx * iw - nw / 2, 0), iw - nw))
            im = im.crop((x0, 0, x0 + nw, ih))
        else:
            nh = int(iw * h / w)
            y0 = int(min(max(fy * ih - nh / 2, 0), ih - nh))
            im = im.crop((0, y0, iw, y0 + nh))
        self.im = im.resize((int(w * 1.25), int(h * 1.25)), Image.LANCZOS)
        self.sw, self.sh = self.im.size
        self.z0, self.z1 = shot.get("zoom", [1.0, 1.10])
        self.p0 = shot.get("from", [0.5, 0.5])
        self.p1 = shot.get("to", [0.5, 0.5])
        if fit:                             # 제품 전체가 보이도록 확대·이동을 아주 작게
            self.z0 = 1 + (self.z0 - 1) * PHOTO_ZOOM_SCALE
            self.z1 = 1 + (self.z1 - 1) * PHOTO_ZOOM_SCALE
            self.p0 = self.p1 = [0.5, 0.5]
        self.n = int(round(shot["dur"] * FPS))
        self.seed = sum(map(ord, shot["photo"])) % 100

    @staticmethod
    def _fit(im, cw, ch):
        """사진 전체를 (cw,ch) 캔버스 가운데에 맞춰 넣고, 빈 곳은 같은 사진을 흐리고 어둡게 깔아 채움"""
        iw, ih = im.size
        sc = max(cw / iw, ch / ih)
        bg = im.resize((max(1, int(iw * sc / 12)), max(1, int(ih * sc / 12))), Image.BILINEAR)
        bg = bg.filter(ImageFilter.GaussianBlur(3)).resize((int(iw * sc) + 2, int(ih * sc) + 2), Image.BILINEAR)
        bx, by = (bg.size[0] - cw) // 2, (bg.size[1] - ch) // 2
        bg = bg.crop((bx, by, bx + cw, by + ch))
        bg = Image.blend(bg, Image.new("RGB", (cw, ch), NAVY), 0.55)
        fs = min(cw / 1.25 * 0.98 / iw, ch / 1.25 * PHOTO_FIT_HEIGHT / ih)   # 화면에 실제 보이는 영역 = 캔버스의 1/1.25
        fg = im.resize((int(iw * fs), int(ih * fs)), Image.LANCZOS)
        # 사진 테두리 아래 은은한 그림자
        sh = Image.new("L", (cw, ch), 0)
        x0, y0 = (cw - fg.size[0]) // 2, (ch - fg.size[1]) // 2
        ImageDraw.Draw(sh).rectangle([x0 + 6, y0 + 14, x0 + fg.size[0] + 6, y0 + fg.size[1] + 14], fill=150)
        sh = sh.filter(ImageFilter.GaussianBlur(22))
        bg = Image.composite(Image.new("RGB", (cw, ch), (0, 0, 0)), bg, sh)
        bg.paste(fg, (x0, y0))
        return bg

    def frame(self, i):
        w, h = self.w, self.h
        t = i / max(1, self.n - 1)
        e = t * 0.65 + ease(t) * 0.35
        z = self.z0 + (self.z1 - self.z0) * e
        cx = self.p0[0] + (self.p1[0] - self.p0[0]) * e
        cy = self.p0[1] + (self.p1[1] - self.p0[1]) * e
        tt = i / FPS + self.seed
        k = w / 1920
        if REAL_LOOK:
            jx, jy = _shake(tt, self.seed, REAL_SHAKE_PX * 0.7 * k)
            rot = 0.0
        else:
            jx = (2.2 * math.sin(tt * 1.3) + 1.1 * math.sin(tt * 3.1 + 1)) * k      # 손떨림(px)
            jy = (1.8 * math.sin(tt * 1.7 + 2) + 0.9 * math.sin(tt * 2.6)) * k
            rot = math.radians(0.06 * math.sin(tt * 0.9))
        vw, vh = self.sw / 1.25 / z, self.sh / 1.25 / z
        cxp = min(max(cx * self.sw, vw / 2 + 4), self.sw - vw / 2 - 4) + jx
        cyp = min(max(cy * self.sh, vh / 2 + 4), self.sh - vh / 2 - 4) + jy
        s = vw / w
        ca, sa = math.cos(rot) * s, math.sin(rot) * s
        c = cxp - ca * w / 2 + sa * h / 2
        f = cyp - sa * w / 2 - ca * h / 2
        return self.im.transform((w, h), Image.AFFINE, (ca, -sa, c, sa, ca, f), resample=Image.BICUBIC)


def make_shot(shot, w, h):
    return ClipShot(shot, w, h) if "clip" in shot else PhotoShot(shot, w, h)


# ─────────────────────────── 자막 ───────────────────────────
def _chips(d, x, y, chips, fnt, center_w=None):
    """작은 반투명 칩(사양 · 키워드) 한 줄"""
    pad, gap = 18, 12
    ws = [d.textlength(c, font=fnt) + pad * 2 for c in chips]
    if center_w:
        x = (center_w - (sum(ws) + gap * (len(ws) - 1))) / 2
    for c, cw in zip(chips, ws):
        d.rounded_rectangle([x, y, x + cw, y + 50], radius=25, fill=(255, 255, 255, 38), outline=(255, 255, 255, 90), width=2)
        d.text((x + pad, y + 9), c, font=fnt, fill=(240, 244, 250, 255))
        x += cw + gap


def caption_layer(cap, w, h, vertical=False):
    kick = cap.get("kicker", "")
    lines = cap["text"].split("\n")
    chips = cap.get("chips", [])
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if vertical:
        fk, ft, fc = font("SemiBold", 32), font("Bold", 58), font("Medium", 28)
        lh = 80
        # 세로 화면에서 너무 긴 줄은 ' · ' 또는 띄어쓰기에서 둘로 나눔
        tmp = ImageDraw.Draw(layer)
        wrapped = []
        for ln in lines:
            if tmp.textlength(ln, font=ft) <= w - 120:
                wrapped.append(ln)
                continue
            seps = [i for i in range(len(ln)) if ln[i] == " "]
            mid = min(seps, key=lambda i: abs(i - len(ln) / 2)) if seps else len(ln) // 2
            a, b = ln[:mid].rstrip(" ·"), ln[mid:].lstrip(" ·")
            wrapped += [a, b]
        lines = wrapped
        y = 1540
        d = ImageDraw.Draw(layer)
        if kick:
            tw = d.textlength(kick, font=fk)
            d.text(((w - tw) / 2, y - 62), kick, font=fk, fill=GOLD + (255,))
        for k, ln in enumerate(lines):
            tw = d.textlength(ln, font=ft)
            d.text(((w - tw) / 2, y + k * lh), ln, font=ft, fill=(255, 255, 255, 255))
        if chips and REAL_LOOK:                 # 실사 모드: 둥근 칩 대신 작은 글씨 한 줄
            sub = "  ·  ".join(chips)
            tw = d.textlength(sub, font=fc)
            d.text(((w - tw) / 2, y + len(lines) * lh + 20), sub, font=fc, fill=(225, 230, 236, 255),
                   stroke_width=2, stroke_fill=(0, 0, 0, 160))
        elif chips:
            _chips(d, 0, y + len(lines) * lh + 16, chips, fc, center_w=w)
        return layer
    if REAL_LOOK:
        return caption_real(kick, lines, chips, w, h)
    # 가로: 왼쪽 아래 다큐 자막 + 뒤쪽 은은한 어둠
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    v = np.clip((yy - h * 0.5) / (h * 0.5), 0, 1) ** 1.3 * np.clip(1.25 - xx / (w * 0.75), 0, 1)
    sh = np.zeros((h, w, 4), np.uint8)
    sh[..., 0:3] = (4, 10, 24)
    sh[..., 3] = (v * 180).astype(np.uint8)
    layer = Image.fromarray(sh)
    fk, ft, fc = font("SemiBold", 26), font("SemiBold", 54), font("Medium", 26)
    x, lh = 132, 74
    bottom = h - 132 - (66 if chips else 0)
    y = bottom - lh * len(lines)
    blur = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bd = ImageDraw.Draw(blur)
    for k, ln in enumerate(lines):
        bd.text((x, y + k * lh), ln, font=ft, fill=(0, 0, 0, 210))
    blur = blur.filter(ImageFilter.GaussianBlur(9))
    layer.alpha_composite(blur)
    d = ImageDraw.Draw(layer)
    if kick:
        d.line([(x, y - 34), (x + 34, y - 34)], fill=GOLD + (255,), width=3)
        d.text((x + 48, y - 50), kick, font=fk, fill=GOLD + (255,))
    for k, ln in enumerate(lines):
        d.text((x, y + k * lh), ln, font=ft, fill=(255, 255, 255, 255))
    if chips:
        _chips(d, x, y + len(lines) * lh + 14, chips, fc)
    return layer


def caption_real(kick, lines, chips, w, h):
    """실사 모드 가로 자막: 방송 다큐처럼 흰 글씨 + 얇은 그림자만. 칩(둥근 상자)·금색 선 없음"""
    # 아래쪽만 아주 옅게 어둡게 (밝은 화면에서도 글씨가 읽히도록)
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    v = np.clip((yy - 0.62) / 0.38, 0, 1) ** 1.4 * np.ones((1, w), np.float32)
    arr = np.zeros((h, w, 4), np.uint8)
    arr[..., 3] = (v * 130).astype(np.uint8)
    layer = Image.fromarray(arr)
    ft, fs = font("Medium", 48), font("Regular", 30)
    x, lh = 120, 66
    sub = "  ·  ".join(chips)
    bottom = h - 110 - (48 if sub else 0)
    y = bottom - lh * len(lines)
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    items = []
    if kick:
        items.append((x, y - 44, kick, fs, (225, 215, 190, 255)))
    items += [(x, y + k * lh, ln, ft, (255, 255, 255, 255)) for k, ln in enumerate(lines)]
    if sub:
        items.append((x, y + len(lines) * lh + 10, sub, fs, (225, 230, 236, 255)))
    for (tx, ty, t, f, _c) in items:
        sd.text((tx + 2, ty + 2), t, font=f, fill=(0, 0, 0, 200))
    layer.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3)))
    d = ImageDraw.Draw(layer)
    for (tx, ty, t, f, c) in items:
        d.text((tx, ty), t, font=f, fill=c)
    return layer


def fade_layer(layer, a, dy=0):
    if dy:
        moved = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        moved.paste(layer, (0, dy))
        layer = moved
    if a < 1:
        arr = np.asarray(layer).copy()
        arr[..., 3] = (arr[..., 3] * a).astype(np.uint8)
        layer = Image.fromarray(arr)
    return layer


def put_caption(img, layer, lt, dur):
    """lt: 자막 시작 후 경과 초. 0.5초 페이드인(살짝 위로), 0.4초 페이드아웃"""
    if lt < 0 or lt > dur:
        return img
    a = ease(min(1, lt / 0.5, (dur - lt) / 0.4))
    dy = 0 if REAL_LOOK else int((1 - ease(min(1, lt / 0.7))) * 14)
    base = img.convert("RGBA")
    base.alpha_composite(fade_layer(layer, a, dy))
    return base.convert("RGB")


# ─────────────────────────── 엔딩 · 쇼츠 틀 ───────────────────────────
def wordmark(width):
    wm = Image.open(os.path.join(HERE, "assets", "smart21_wordmark.png")).convert("RGBA")
    return wm.resize((width, int(wm.size[1] * width / wm.size[0])), Image.LANCZOS)


def end_frames(film, dur, last, w, h):
    n = int(round(dur * FPS))
    ww = 720 if w >= 1080 else int(w * 0.7)
    wm0 = wordmark(ww)
    lines = [("sub", film.get("end_sub", "LED전광판 · DID · 키오스크 · ESL")), ("big", CONTACT_BIG), ("small", CONTACT_WEB)]
    if film.get("end_extra"):
        lines.append(("small", film["end_extra"]))
    lines.append(("small", CONTACT_TIME))
    if film.get("end_note"):
        lines.append(("note", film["end_note"]))
    fonts = {"sub": font("Medium", 34), "big": font("Bold", 58), "small": font("Regular", 28), "note": font("Regular", 22)}
    cols = {"sub": (210, 220, 235), "big": (255, 255, 255), "small": (170, 185, 210), "note": (130, 145, 170)}
    steps = {"sub": 70, "big": 92, "small": 48, "note": 44}
    bg = last.filter(ImageFilter.GaussianBlur(28))
    bg = Image.blend(bg, Image.new("RGB", (w, h), NAVY), 0.78)
    top = int(h * 0.31) if h > w else 330
    frames = []
    for i in range(n):
        t = i / FPS
        im = bg.copy().convert("RGBA")
        if REAL_LOOK:
            sweep = None
        else:
            sweep = Image.new("RGBA", (w // 4, h // 4), (0, 0, 0, 0))
        if sweep is not None:                    # 빛 지나가는 효과 (실사 모드에선 없음)
            sd = ImageDraw.Draw(sweep)
            sx = (-600 + (t / dur) * (w + 1200)) / 4
            sd.polygon([(sx, 0), (sx + 55, 0), (sx - 50, h / 4), (sx - 105, h / 4)], fill=(120, 170, 255, 22))
            im.alpha_composite(sweep.filter(ImageFilter.GaussianBlur(10)).resize((w, h), Image.BILINEAR))
        a1 = ease((t - 0.3) / 0.9)
        sc = 1.04 - 0.04 * ease((t - 0.3) / 1.6)
        wm = wm0.resize((int(wm0.size[0] * sc), int(wm0.size[1] * sc)), Image.LANCZOS)
        im.alpha_composite(fade_layer(wm, a1), ((w - wm.size[0]) // 2, top - (wm.size[1] - wm0.size[1]) // 2))
        d = ImageDraw.Draw(im)
        y = top + wm0.size[1] + 70
        for k, (style, txt) in enumerate(lines):
            a = ease((t - 1.1 - k * 0.2) / 0.6)
            if a > 0:
                tw = d.textlength(txt, font=fonts[style])
                d.text(((w - tw) / 2, y), txt, font=fonts[style], fill=cols[style] + (int(255 * a),))
                if style == "sub":
                    d.line([((w - 60) / 2, y - 26), ((w + 60) / 2, y - 26)], fill=GOLD + (int(255 * a),), width=2)
            y += steps[style]
        frames.append(im.convert("RGB"))
    return frames


class ShortFrame:
    """쇼츠(1080x1920) 틀: 위 제목 · 가운데 정사각 실사 · 아래 자막, 배경은 같은 장면을 흐리게"""
    W, H, S, TOP = 1080, 1920, 1080, 400

    def __init__(self, ep):
        th = ep.get("thumb", {})
        self.lines = th.get("lines", [ep["title"].split("|")[0].strip()])
        self.badge = th.get("badge", "")
        head = Image.new("RGBA", (self.W, self.TOP), (0, 0, 0, 0))
        d = ImageDraw.Draw(head)
        fb, fk = font("Black", 82), font("Bold", 34)
        if self.badge:
            bw = d.textlength(self.badge, font=fk) + 40
            d.rounded_rectangle([(self.W - bw) / 2, 70, (self.W + bw) / 2, 124], radius=27, fill=GOLD)
            d.text(((self.W - bw) / 2 + 20, 75), self.badge, font=fk, fill=NAVY)
        for k, ln in enumerate(self.lines[:2]):
            tw = d.textlength(ln, font=fb)
            d.text(((self.W - tw) / 2, 150 + k * 104), ln, font=fb, fill=GOLD if k == 1 else (255, 255, 255))
        self.head = head

    def compose(self, sq, t):
        bg = sq.resize((self.H // 10, self.H // 10), Image.BILINEAR).filter(ImageFilter.GaussianBlur(4))
        bg = bg.resize((self.H, self.H), Image.BILINEAR).crop(((self.H - self.W) // 2, 0, (self.H + self.W) // 2, self.H))
        bg = Image.blend(bg, Image.new("RGB", (self.W, self.H), NAVY), 0.62).convert("RGBA")
        bg.paste(sq, (0, self.TOP))
        bg.alpha_composite(fade_layer(self.head, ease(t / 0.6)))
        return bg.convert("RGB")


# ─────────────────────────── 조립 ───────────────────────────
def render_episode(ep, out_mp4, vertical=False):
    film = ep["film"]
    shots = film["shots"]
    if vertical:
        sf = ShortFrame(ep)
        w = h = sf.S
    else:
        w, h = 1920, 1080
    plan, t = [], 0.0
    for s in shots:
        start = t - (XF if (s.get("in") == "fade" and plan) else 0)
        plan.append((start, s))
        t = start + s["dur"]
    end_start = t - XF
    total = end_start + END_DUR
    hits = sorted(st for st, s in plan[1:])
    wav = out_mp4[:-4] + "_music.wav"
    make_score(wav, total, hits=hits, logo_at=end_start, pulse_from=plan[min(2, len(plan) - 1)][0],
               style=ep.get("music", "film"), seed=sum(map(ord, ep["file"])) % 997,
               whooshes=not REAL_LOOK, logo_boom=not REAL_LOOK, room_tone=REAL_ROOM_TONE if REAL_LOOK else 0.0)
    ow, oh = (ShortFrame.W, ShortFrame.H) if vertical else (w, h)
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{ow}x{oh}", "-r", str(FPS),
         "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out_mp4],
        stdin=subprocess.PIPE)
    cache = {}

    def get(idx):
        if idx not in cache:
            for k in [k for k in cache if k < idx - 1]:
                del cache[k]
            s = plan[idx][1]
            cap = caption_layer(s["cap"], ow if vertical else w, oh if vertical else h, vertical) if s.get("cap") else None
            cache[idx] = (make_shot(s, w, h), cap)
        return cache[idx]

    nframes = int(round(total * FPS))
    endf, last = None, None
    for fi in range(nframes):
        tt = fi / FPS
        if tt >= end_start:
            if endf is None:
                endf = end_frames(film, total - end_start + 0.1, last, ow, oh)
            k = fi - int(round(end_start * FPS))
            frame = endf[min(k, len(endf) - 1)]
            if k < XF * FPS:
                frame = Image.blend(last, frame, ease(k / (XF * FPS)))
        else:
            layers = []
            for i in [i for i, (st, s) in enumerate(plan) if st <= tt < st + s["dur"]][-2:]:
                st, s = plan[i]
                src, cap = get(i)
                im = grade(src.frame(int(round((tt - st) * FPS))), fi)
                if vertical:
                    im = sf.compose(im, tt)
                if cap is not None:
                    c = s["cap"]
                    at = c.get("at", 0.4)
                    im = put_caption(im, cap, tt - st - at, c.get("dur", s["dur"] - at - 0.35))
                layers.append((st, im))
            frame = layers[-1][1]
            if len(layers) == 2:
                frame = Image.blend(layers[0][1], layers[1][1], ease((tt - layers[1][0]) / XF))
            if tt < 0.8:
                frame = Image.blend(Image.new("RGB", frame.size), frame, ease(tt / 0.8))
            last = frame
        enc.stdin.write(frame.tobytes())
    enc.stdin.close()
    enc.wait()
    os.remove(wav)
    if enc.returncode != 0:
        raise RuntimeError("ffmpeg 인코딩 실패: " + out_mp4)
    return out_mp4


def render_thumb(ep, out_jpg):
    """유튜브 썸네일 1280x720: 실사 사진 + 큰 제목(왼쪽) + 로고"""
    film, th = ep["film"], ep["thumb"]
    w, h = 1920, 1080
    f = film.get("thumb_focus", [0.5, 0.5])
    ps = PhotoShot({"photo": film["thumb_photo"], "dur": 1, "zoom": [film.get("thumb_zoom", 1.08)] * 2,
                    "from": f, "to": f, "focus": f, "fit": False}, w, h)
    im = grade(ps.frame(0), 0).convert("RGBA")
    xx = np.mgrid[0:h, 0:w][1].astype(np.float32)
    v = np.clip(1.35 - xx / (w * 0.62), 0, 1) ** 0.9
    sh = np.zeros((h, w, 4), np.uint8)
    sh[..., 0:3] = (6, 14, 34)
    sh[..., 3] = (v * 235).astype(np.uint8)
    im.alpha_composite(Image.fromarray(sh))
    d = ImageDraw.Draw(im)
    fk, fb = font("Bold", 46), font("Black", 128)
    x, y = 110, 290
    d.rectangle([x, y - 92, x + d.textlength(th["badge"], font=fk) + 44, y - 26], fill=GOLD)
    d.text((x + 22, y - 88), th["badge"], font=fk, fill=NAVY)
    for k, ln in enumerate(th["lines"][:2]):
        d.text((x, y + k * 150), ln, font=fb, fill=GOLD if k == 1 else (255, 255, 255), stroke_width=3, stroke_fill=(0, 0, 0))
    if th.get("sub"):
        d.text((x, y + 320), th["sub"], font=font("SemiBold", 44), fill=(215, 225, 240))
    im.alpha_composite(wordmark(300), (x, h - 140))
    im.convert("RGB").resize((1280, 720), Image.LANCZOS).save(out_jpg, quality=92)
    return out_jpg


if __name__ == "__main__":
    epf = sys.argv[1]
    ep = json.load(open(epf, encoding="utf-8"))
    os.makedirs(os.path.join(HERE, "output"), exist_ok=True)
    base = os.path.join(HERE, "output", ep["file"])
    if "--short" in sys.argv:
        print(render_episode(ep, base + "_쇼츠.mp4", vertical=True))
    else:
        print(render_thumb(ep, base + ".jpg"))
        print(render_episode(ep, base + ".mp4"))
