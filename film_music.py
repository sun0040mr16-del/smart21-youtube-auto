# -*- coding: utf-8 -*-
"""
스마트21 실사 필름용 배경음악·효과음 생성기 (numpy만 사용, 저작권 걱정 없는 자체 작곡)

구성: 따뜻한 패드 + 피아노 아르페지오 + 저음 펄스 + 리버브
      장면 전환 위치에 '휙' 소리(whoosh), 마지막 로고에 낮은 울림(boom)

사용:  make_score("out.wav", total_sec, hits=[전환초, ...], logo_at=로고초)
"""
import wave
import numpy as np

SR = 44100
# 편마다 episodes json 의 "music" 값으로 분위기 선택   ← 여기를 바꾸면 분위기 변경
#   bpm = 빠르기, prog = 코드 진행(한 코드당 2마디)
STYLES = {
    "tech":   {"bpm": 88, "prog": [[45, 48, 52], [41, 45, 48], [43, 47, 50], [40, 43, 47]]},   # Am F G Em
    "bright": {"bpm": 96, "prog": [[50, 54, 57], [45, 49, 52], [47, 50, 54], [43, 47, 50]]},   # D A Bm G
    "ballad": {"bpm": 72, "prog": [[48, 52, 55], [43, 47, 50], [45, 48, 52], [41, 45, 48]]},   # C G Am F
    "gogo":   {"bpm": 104, "prog": [[43, 47, 50], [50, 54, 57], [40, 43, 47], [48, 52, 55]]},  # G D Em C
    "film":   {"bpm": 84, "prog": [[47, 50, 54], [43, 47, 50], [50, 54, 57], [45, 49, 52]]},   # Bm G D A
}


def midi_hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def fast_lp(x, cutoff):
    """FFT 기반 저역통과 (긴 신호용)"""
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    X *= 1 / np.sqrt(1 + (f / cutoff) ** 4)
    return np.fft.irfft(X, n)


def env(n, a, r):
    e = np.ones(n)
    na, nr = int(a * SR), int(r * SR)
    if na:
        e[:na] = np.linspace(0, 1, na)
    if nr:
        e[-nr:] *= np.linspace(1, 0, nr)
    return e


def pad_note(m, dur, rng):
    n = int(dur * SR)
    t = np.arange(n) / SR
    sig = np.zeros(n)
    for det in (-0.08, 0.0, 0.07):                     # 살짝 어긋난 3겹 → 넓고 따뜻한 소리
        f = midi_hz(m + det)
        ph = rng.uniform(0, 2 * np.pi)
        for k in range(1, 7):                          # 톱니파 근사
            sig += np.sin(2 * np.pi * f * k * t + ph * k) / k * 0.33
    return sig * env(n, 1.2, 1.4)


def piano_note(m, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = midi_hz(m)
    sig = (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t) * np.exp(-t * 3)
           + 0.12 * np.sin(6 * np.pi * f * t) * np.exp(-t * 5))
    e = np.exp(-t * 1.6) * np.minimum(1, t / 0.004)
    return sig * e


def kick(dur=0.5):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 42 + 60 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7)


def whoosh(dur, rng):
    n = int(dur * SR)
    t = np.linspace(0, 1, n)
    noise = rng.standard_normal(n)
    lo = fast_lp(noise, 2500)
    hi = lo - fast_lp(noise, 400)
    shape = np.sin(np.pi * t) ** 2 * (0.4 + 0.6 * t)
    return hi * shape


def boom(dur, rng):
    n = int(dur * SR)
    t = np.arange(n) / SR
    low = np.sin(2 * np.pi * np.cumsum(38 + 30 * np.exp(-t * 4)) / SR) * np.exp(-t * 1.5)
    shimmer = fast_lp(rng.standard_normal(n), 9000) - fast_lp(rng.standard_normal(n), 3000)
    return low + 0.08 * shimmer * np.exp(-t * 2.5)


def reverb(x, sec=2.6, mix=0.32, rng=None):
    rng = rng or np.random.default_rng(3)
    n = int(sec * SR)
    t = np.arange(n) / SR
    ir = rng.standard_normal(n) * np.exp(-t * 3.2 / sec * 2)
    ir = fast_lp(ir, 5000)
    ir /= np.sqrt((ir ** 2).sum())
    L = len(x) + n
    nfft = 1 << (L - 1).bit_length()
    wet = np.fft.irfft(np.fft.rfft(x, nfft) * np.fft.rfft(ir, nfft), nfft)[:len(x)]
    return x * (1 - mix) + wet * mix * 3


def place(buf, sig, at, gain):
    i = int(at * SR)
    if i >= len(buf):
        return
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i] * gain


def make_score(path, total, hits=(), logo_at=None, pulse_from=8.0, pulse_to=None, seed=21, style="film",
               whooshes=True, logo_boom=True, room_tone=0.0):
    """whooshes/logo_boom: 장면 전환 '휙'·로고 '쿵' 효과음 (광고 템플릿 느낌이 나서 실사 모드에선 끔)
    room_tone: 실제 촬영 영상처럼 아주 작은 공간 잡음(0이면 없음, 0.01 정도 권장)"""
    st = STYLES.get(style, STYLES["film"])
    BPM, PROG = st["bpm"], st["prog"]
    rng = np.random.default_rng(seed)
    n = int((total + 0.5) * SR)
    music = np.zeros(n)
    beat = 60 / BPM
    bar = beat * 4
    pulse_to = pulse_to if pulse_to is not None else (logo_at or total) - 0.3

    # 1) 패드 + 피아노 아르페지오
    t = 0.0
    ci = 0
    while t < total:
        chord = PROG[ci % len(PROG)]
        dur = bar * 2
        for m in chord:
            place(music, pad_note(m, dur + 1.2, rng), t, 0.050)
        place(music, pad_note(chord[0] - 12, dur + 1.2, rng), t, 0.040)
        if t >= bar * 1:                                       # 첫 마디 이후 피아노 시작
            arp = [chord[0] + 12, chord[1] + 12, chord[2] + 12, chord[1] + 24,
                   chord[2] + 12, chord[1] + 12, chord[0] + 24, chord[2] + 12]
            for b in range(16):                                # 8분음표 × 2마디
                tt = t + b * beat / 2
                if tt < total - 1.5:
                    vel = 0.10 if b % 4 == 0 else 0.06
                    place(music, piano_note(arp[b % 8], 2.0), tt + rng.uniform(0, 0.012), vel)
        t += dur
        ci += 1

    # 2) 저음 펄스 (본론 구간에만)
    k = kick()
    tt = pulse_from
    while tt < pulse_to:
        place(music, k, tt, 0.30)
        tt += beat * 2
    music = reverb(music)

    # 3) 효과음
    sfx = np.zeros(n)
    for h in (hits if whooshes else ()):
        w = whoosh(0.9, rng)
        place(sfx, w, max(0, h - 0.55), 0.10)
    if logo_at is not None and logo_boom:
        place(sfx, boom(4.0, rng), logo_at, 0.5)
    mix = music + reverb(sfx, 1.8, 0.25)

    # 페이드 인/아웃 + 정규화
    mix *= env(n, 0.8, 2.5)
    mix /= np.max(np.abs(mix)) + 1e-9
    mix *= 0.85
    if room_tone:
        # 공간 잡음: 저역 위주 잡음 + 아주 느린 크기 변화 (실제 현장 마이크 느낌)
        rn = fast_lp(rng.standard_normal(n), 900)
        rn /= np.max(np.abs(rn)) + 1e-9
        sway = 1 + 0.3 * np.sin(np.arange(n) / SR * 2 * np.pi * 0.11)
        mix = mix * 0.82 + rn * sway * room_tone * env(n, 0.3, 1.5)
    st = np.stack([mix, mix], 1)
    # 살짝 스테레오감: 오른쪽 12ms 지연된 잔향 섞기
    d = int(0.012 * SR)
    st[d:, 1] = mix[d:] * 0.85 + mix[:-d] * 0.15
    pcm = (np.clip(st, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes(pcm.tobytes())
    return path


if __name__ == "__main__":
    make_score("test_score.wav", 30, hits=[5, 10], logo_at=24)
    print("ok")
