# -*- coding: utf-8 -*-
"""
스마트21 로고송 연주곡(배경음악) 생성기 v2 — 코드로 직접 작곡·합성 (외부 음원·샘플 없음 → 저작권 문제 없음)

모든 버전에 같은 주제 선율(모티프) = 가사 "스-마-트 이-십-일" 6음
  장조: 스(솔) 마(라) 트(도) / 이(미) 십(레) 일(도)
  단조(고고): 스(미) 마(파) 트(라) / 이(도) 십(시) 일(라)

스타일 4가지  ← make_video.py 의 MUSIC_STYLE 에 이름을 적으면 됨
  ballad  : 발라드풍 (72BPM, 피아노 아르페지오 + 패드)
  gogo    : 고고송   (132BPM, 단조, 쿵짝 리듬 + 오르간)
  bright  : 경쾌한 곡 (116BPM, 벨 + 박수 리듬)
  tech    : 추천곡 '테크 코퍼레이트' (120BPM, 신스 아르페지오, 기술 기업 소개 영상에 많이 쓰는 분위기)

단독 실행:  python smart21_music.py bright 40   ← 40초 bright 버전 wav 생성
            python smart21_music.py all 32      ← 4가지 모두
"""
import sys
import wave

import numpy as np

SR = 44100

STYLES = {
    "ballad": dict(bpm=72, chords=[["C3", "E4", "G4", "C5"], ["G2", "D4", "G4", "B4"], ["A2", "E4", "A4", "C5"], ["F2", "F4", "A4", "C5"]],
                   minor=False, lead="piano", arp="piano8", drums="none", bass="long", label="발라드풍"),
    "gogo": dict(bpm=132, chords=[["A2", "E4", "A4", "C5"], ["D3", "F4", "A4", "D5"], ["E2", "E4", "G#4", "B4"], ["A2", "E4", "A4", "C5"]],
                 minor=True, lead="organ", arp="none", drums="gogo", bass="rootfifth", label="고고송"),
    "bright": dict(bpm=116, chords=[["C3", "E4", "G4", "C5"], ["A2", "E4", "A4", "C5"], ["F2", "F4", "A4", "C5"], ["G2", "D4", "G4", "B4"]],
                   minor=False, lead="pluck", arp="none", drums="bright", bass="quarter", label="경쾌한 곡"),
    "tech": dict(bpm=120, chords=[["A2", "E4", "A4", "C5"], ["F2", "F4", "A4", "C5"], ["C3", "E4", "G4", "C5"], ["G2", "D4", "G4", "B4"]],
                 minor=False, lead="saw", arp="synth16", drums="four", bass="eighth", label="테크 코퍼레이트(추천)"),
}

MOTIF_MAJOR = [("G4", 0, 0.5), ("A4", 0.5, 0.5), ("C5", 1, 1), ("E5", 2, 0.5), ("D5", 2.5, 0.5), ("C5", 3, 1.5)]
ANSWER_MAJOR = [("E5", 0, 0.5), ("D5", 0.5, 0.5), ("C5", 1, 0.5), ("A4", 1.5, 0.5), ("G4", 2, 1.5)]
MOTIF_MINOR = [("E4", 0, 0.5), ("F4", 0.5, 0.5), ("A4", 1, 1), ("C5", 2, 0.5), ("B4", 2.5, 0.5), ("A4", 3, 1.5)]
ANSWER_MINOR = [("C5", 0, 0.5), ("B4", 0.5, 0.5), ("A4", 1, 0.5), ("G#4", 1.5, 0.5), ("A4", 2, 1.5)]


def hz(note):
    names = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}
    n, o = note[:-1], int(note[-1])
    return 440.0 * 2 ** ((names[n] + (o + 1) * 12 - 69) / 12)


def tone(f, dur, kind):
    t = np.arange(int(max(dur, 0.02) * SR)) / SR
    att = np.clip(t / 0.005, 0, 1)
    if kind == "pluck":
        env = np.exp(-t * 3.2) * att
        s = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t) * np.exp(-t * 6) + 0.12 * np.sin(6 * np.pi * f * t) * np.exp(-t * 9)
    elif kind == "piano":
        env = np.exp(-t * 1.6) * att
        s = sum(a * np.sin(2 * np.pi * f * h * t) * np.exp(-t * h * 0.8) for h, a in [(1, 1), (2, 0.45), (3, 0.2), (4, 0.1)])
    elif kind == "organ":
        env = np.clip(np.minimum(t / 0.01, (dur - t) / 0.05), 0, 1)
        vib = 1 + 0.004 * np.sin(2 * np.pi * 5.5 * t)
        s = sum(a * np.sin(2 * np.pi * f * h * vib * t) for h, a in [(1, 1), (2, 0.5), (3, 0.3), (4, 0.15)])
    elif kind == "saw":
        env = np.clip(np.minimum(t / 0.01, (dur - t) / 0.08), 0, 1) * (0.7 + 0.3 * np.exp(-t * 3))
        s = sum(np.sin(2 * np.pi * f * h * t) / h for h in range(1, 9)) * 0.6
        s += 0.4 * sum(np.sin(2 * np.pi * f * 1.006 * h * t) / h for h in range(1, 6))
    elif kind == "synth":
        env = np.exp(-t * 9) * att
        s = np.sign(np.sin(2 * np.pi * f * t)) * 0.4 + np.sin(2 * np.pi * f * t) * 0.6
    elif kind == "pad":
        env = np.clip(np.minimum(t / 0.3, (dur - t) / 0.4), 0, 1)
        s = sum(np.sin(2 * np.pi * f * d * t) for d in (1.0, 1.004, 0.996)) / 3
    else:  # bass
        env = np.clip(np.minimum(t / 0.01, (dur - t) / 0.06), 0, 1) * (0.6 + 0.4 * np.exp(-t * 4))
        s = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(4 * np.pi * f * t)
    return s * env


def kick():
    t = np.arange(int(0.25 * SR)) / SR
    f = 110 * np.exp(-t * 18) + 45
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 14)


def snare(rng):
    t = np.arange(int(0.18 * SR)) / SR
    return (rng.standard_normal(len(t)) * 0.6 * np.exp(-t * 22) + np.sin(2 * np.pi * 190 * t) * np.exp(-t * 30)) * 0.8


def clap(rng):
    t = np.arange(int(0.15 * SR)) / SR
    n = rng.standard_normal(len(t))
    env = np.exp(-t * 25) * (1 + 0.6 * (np.sin(2 * np.pi * 90 * t) > 0))
    return n * env * 0.5


def hat(rng):
    t = np.arange(int(0.05 * SR)) / SR
    n = rng.standard_normal(len(t))
    n = n - np.concatenate([[0], n[:-1]])
    return n * np.exp(-t * 80) * 0.25


def add(buf, sig, start_sec, gain):
    i = int(start_sec * SR)
    if i >= len(buf) or i < 0:
        return
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i] * gain


def make_logo_music(path, dur, volume=0.18, style="bright"):
    st = STYLES[style]
    beat = 60.0 / st["bpm"]
    bar = 4 * beat
    rng = np.random.default_rng(21)
    n = int((dur + 3) * SR)
    lead, pad, bass, drum, arp = (np.zeros(n) for _ in range(5))
    motif, answer = (MOTIF_MINOR, ANSWER_MINOR) if st["minor"] else (MOTIF_MAJOR, ANSWER_MAJOR)
    nbars = int(np.ceil(dur / bar)) + 1
    end_bar = max(2, int(dur // bar) - 1)
    for b in range(nbars):
        t0 = b * bar
        ch = CH = st["chords"][b % 4]
        if b > end_bar:
            break
        # 화음
        if st["lead"] != "organ":
            for note in ch[1:]:
                add(pad, tone(hz(note), bar + 0.3, "pad"), t0, 0.2)
        else:  # 고고: 오르간 '짝' (뒷박 화음)
            for q in range(8):
                if q % 2 == 1:
                    for note in ch[1:]:
                        add(pad, tone(hz(note), beat * 0.35, "organ"), t0 + q * beat / 2, 0.12)
        # 아르페지오
        if st["arp"] == "piano8":
            seq = [ch[0], ch[1], ch[2], ch[3], ch[2], ch[1], ch[2], ch[3]]
            for e, note in enumerate(seq):
                f = hz(note) * (2 if e == 0 else 1)
                add(arp, tone(f, beat * 1.5, "piano"), t0 + e * beat / 2, 0.22)
        elif st["arp"] == "synth16":
            seq = [ch[1], ch[2], ch[3], ch[2]] * 4
            for e, note in enumerate(seq):
                add(arp, tone(hz(note) * 2, beat / 4, "synth"), t0 + e * beat / 4, 0.12 if b >= 1 else 0.06)
        # 베이스
        root = hz(ch[0])
        if st["bass"] == "long":
            add(bass, tone(root, bar, "bass"), t0, 0.5)
        elif st["bass"] == "rootfifth":
            for q in range(4):
                add(bass, tone(root * (1.5 if q % 2 else 1), beat * 0.8, "bass"), t0 + q * beat, 0.6)
        elif st["bass"] == "eighth":
            for e in range(8):
                add(bass, tone(root, beat * 0.45, "bass"), t0 + e * beat / 2, 0.5)
        else:
            for q in range(4):
                add(bass, tone(root, beat * 0.9, "bass"), t0 + q * beat, 0.55)
        # 리듬 (인트로·엔딩 마디는 비움)
        if 1 <= b < end_bar:
            d = st["drums"]
            if d == "gogo":
                for q in range(4):
                    add(drum, kick(), t0 + q * beat, 0.75)
                for q in (1, 3):
                    add(drum, snare(rng), t0 + q * beat, 0.5)
                for e in range(8):
                    if e % 2:
                        add(drum, hat(rng), t0 + e * beat / 2, 0.8)
            elif d == "bright":
                for q in (0, 2):
                    add(drum, kick(), t0 + q * beat, 0.7)
                for q in (1, 3):
                    add(drum, clap(rng), t0 + q * beat, 0.35)
                for e in range(8):
                    add(drum, hat(rng), t0 + e * beat / 2, 0.6 if e % 2 else 0.35)
            elif d == "four":
                for q in range(4):
                    add(drum, kick(), t0 + q * beat, 0.8)
                for q in (1, 3):
                    add(drum, clap(rng), t0 + q * beat, 0.3)
                for e in range(16):
                    add(drum, hat(rng), t0 + e * beat / 4, 0.45 if e % 2 else 0.2)
        # 선율: 처음 · 8마디마다 · 엔딩
        phrase = motif if (b == 0 or b == end_bar or b % 8 == 4) else answer if b % 8 == 6 else None
        if phrase:
            for note, s0, ln in phrase:
                add(lead, tone(hz(note), ln * beat + (1.2 if st["lead"] == "piano" else 0.5), st["lead"]), t0 + s0 * beat, 0.45)
                if st["lead"] == "pluck":
                    add(lead, tone(hz(note) * 2, ln * beat + 0.4, "pluck"), t0 + s0 * beat + 0.003, 0.08)
    # 마지막 화음
    last = st["chords"][0]
    for note in last:
        add(pad, tone(hz(note), 3.0, "pad"), (end_bar + 1) * bar, 0.25)
    if st["lead"] == "piano":
        for note in last:
            add(arp, tone(hz(note), 3.0, "piano"), (end_bar + 1) * bar, 0.2)
    # 테크: 킥에 맞춰 패드가 숨쉬는 효과
    if st["drums"] == "four":
        t = np.arange(n) / SR
        pump = 1 - 0.55 * np.exp(-((t % beat) * 12))
        pad *= pump
        arp *= 0.6 + 0.4 * pump
    mix = lead + pad + arp + 0.8 * bass + drum
    dl = int(beat * 0.75 * SR)
    mix[dl:] += lead[:-dl] * 0.22  # 딜레이(잔향)
    mix = mix[: int(dur * SR)]
    t = np.arange(len(mix)) / SR
    fade = np.clip(np.minimum(t / 0.3, (dur - t) / 1.5), 0, 1)
    mix = np.tanh(mix / (np.max(np.abs(mix)) + 1e-9) * 1.2) * volume * fade
    pcm = (np.stack([mix, mix], axis=1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    style = sys.argv[1] if len(sys.argv) > 1 else "bright"
    sec = float(sys.argv[2]) if len(sys.argv) > 2 else 30
    for s in (STYLES if style == "all" else [style]):
        make_logo_music(f"smart21_logo_{s}.wav", sec, 0.5, s)
        print("생성:", f"smart21_logo_{s}.wav", STYLES[s]["label"], sec, "초")
