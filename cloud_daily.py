# -*- coding: utf-8 -*-
"""
스마트21 유튜브 — 클라우드 매일 자동 실행 (GitHub Actions 가 매일 18:30 한국시간에 실행)

하는 일
  1) episodes/*.json 중 '예약시간이 아직 안 지났고, 채널에 아직 없는' 영상만 고름
     (채널에 같은 제목 영상이 이미 있으면 건너뜀 → PC 와 동시에 돌아도 중복 업로드 없음)
  2) 고른 편만 영상·쇼츠·썸네일 제작 (make_video.py)
  3) 예약 공개로 업로드 (youtube_uploader.py) → upload_result.csv 에 기록

직접 실행(테스트):  python cloud_daily.py --dry-run   ← 업로드 없이 무엇을 올릴지만 표시
"""
import csv
import datetime as dt
import glob
import json
import os
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

import make_video as MV          # noqa: E402  영상 제작기
import youtube_uploader as UP    # noqa: E402  업로더

# ─────────────────────────────────────────────
# 설정  ← 여기를 바꾸면 됨
# ─────────────────────────────────────────────
MAX_UPLOADS_PER_RUN = 6      # 하루에 올릴 최대 건수 (유튜브 API 하루 한도 약 6건)
MIN_LEAD_HOURS = 2           # 예약시간이 지금부터 이 시간 이내면 올리지 않음 (너무 촉박)
KST = ZoneInfo("Asia/Seoul")


def clean_title(t):
    """업로더가 실제로 올리는 제목과 똑같이 정리 (< > 제거, 앞뒤 공백 제거)"""
    return str(t).replace("<", "").replace(">", "").strip()


def channel_titles(yt):
    """채널에 이미 올라간 영상 제목 전체 (비공개·예약 영상 포함)"""
    ch = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    titles, token = set(), None
    while True:
        r = yt.playlistItems().list(part="snippet", playlistId=uploads, maxResults=50, pageToken=token).execute()
        titles |= {clean_title(i["snippet"]["title"]) for i in r.get("items", [])}
        token = r.get("nextPageToken")
        if not token:
            return titles


def full_playlist_ids(yt):
    """채널 재생목록 전체 ID 목록 (make_video.py 에 앞부분만 적어도 찾아 쓰기 위함)"""
    ids, token = [], None
    while True:
        r = yt.playlists().list(part="id", mine=True, maxResults=50, pageToken=token).execute()
        ids += [i["id"] for i in r.get("items", [])]
        token = r.get("nextPageToken")
        if not token:
            return ids


def resolve_playlist(pid, full_ids):
    """'PLb7lhbEPLjt4' 처럼 앞부분만 있으면 그걸로 시작하는 실제 ID로 바꿈 (1개만 맞을 때)"""
    pid = (pid or "").strip()
    if not pid or pid in full_ids:
        return pid
    hit = [i for i in full_ids if i.startswith(pid)]
    if len(hit) == 1:
        return hit[0]
    print(f"[주의] 재생목록 ID '{pid}' 를 찾지 못함 → 재생목록 없이 업로드", flush=True)
    return ""


def load_episodes():
    eps = []
    for fp in sorted(glob.glob(str(BASE / "episodes" / "*.json"))):
        with open(fp, encoding="utf-8") as f:
            ep = json.load(f)
        ep["_json"] = fp
        eps.append(ep)
    return eps


def plan_rows(eps, existing, now):
    """올릴 줄(본편·쇼츠) 목록을 예약시간 순서로 만들어 돌려줌"""
    os.makedirs(MV.OUT_DIR, exist_ok=True)
    tmp = Path(MV.OUT_DIR) / "_all_rows.csv"
    MV.write_upload_csv(eps, str(tmp))           # 제작기와 똑같은 규칙으로 제목·설명·예약시간 생성
    with open(tmp, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    by_file = {}
    for ep in eps:
        by_file[MV.UPLOAD_VIDEO_PREFIX + ep["file"] + ".mp4"] = ep
        by_file[MV.UPLOAD_VIDEO_PREFIX + ep["file"] + "_쇼츠.mp4"] = ep

    todo, skipped_past = [], []
    for r in rows:
        when = dt.datetime.strptime(r["예약시간"].strip(), "%Y-%m-%d %H:%M").replace(tzinfo=KST)
        if clean_title(r["제목"]) in existing:
            continue                                   # 이미 채널에 있음
        if when <= now + dt.timedelta(hours=MIN_LEAD_HOURS):
            skipped_past.append(r)                     # 예약시간 지남 → 사람이 확인
            continue
        r["_when"] = when
        r["_ep"] = by_file[r["파일"]]
        todo.append(r)
    todo.sort(key=lambda r: r["_when"])
    return todo, skipped_past


def render(rows):
    """필요한 편만 제작 (본편이 필요하면 본편+썸네일, 쇼츠가 필요하면 쇼츠)"""
    out = Path(MV.OUT_DIR)
    for r in rows:
        ep, name = r["_ep"], Path(r["파일"]).name
        target = out / name
        if target.exists():
            continue
        if name.endswith("_쇼츠.mp4"):
            print(f"[제작] 쇼츠  {name}", flush=True)
            MV.render_video(ep, str(target), vertical=True)
        else:
            print(f"[제작] 본편  {name}", flush=True)
            MV.render_thumb(ep, str(out / (ep["file"] + ".jpg")))
            MV.render_video(ep, str(target))


def to_items(rows, full_ids=()):
    """업로더 형식으로 변환 (영상 파일 위치 = output 폴더)"""
    out = Path(MV.OUT_DIR)
    items = []
    for n, r in enumerate(rows, start=2):
        thumb = r["썸네일"].strip()
        items.append({
            "row": n,
            "file": out / Path(r["파일"]).name,
            "title": r["제목"], "description": r["설명"], "tags": r["태그"],
            "privacy": r["공개설정"], "publish_at": r["예약시간"],
            "thumbnail": str(out / Path(thumb).name) if thumb else "",
            "playlist_id": resolve_playlist(r["재생목록ID"], full_ids), "category_id": r["카테고리"],
        })
    return items


def summary(lines):
    """GitHub 실행 결과 화면에 요약 표시"""
    text = "\n".join(lines)
    print("\n" + text)
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(text + "\n")


def main():
    dry = "--dry-run" in sys.argv
    now = dt.datetime.now(KST)
    yt = UP.get_youtube()
    existing = channel_titles(yt)
    eps = load_episodes()
    todo, past = plan_rows(eps, existing, now)
    batch = todo[:MAX_UPLOADS_PER_RUN]

    lines = [f"## 스마트21 유튜브 자동 업로드 — {now:%Y-%m-%d %H:%M} (한국시간)",
             f"- 채널에 있는 영상: {len(existing)}개 / 남은 예약 대기: {len(todo)}건 / 오늘 처리: {len(batch)}건"]
    for r in batch:
        lines.append(f"  - {r['예약시간']}  {r['제목']}")
    if past:
        lines.append(f"- ⚠ 예약시간이 지났는데 채널에 없는 영상 {len(past)}건 (예약시간을 고쳐야 올라감):")
        lines += [f"  - {r['예약시간']}  {r['제목']}" for r in past]

    if dry or not batch:
        lines.append("- (가상 실행: 업로드하지 않음)" if dry else "- 오늘 올릴 영상 없음")
        summary(lines)
        return

    render(batch)
    UP.run(to_items(batch, full_playlist_ids(yt)))
    summary(lines)


if __name__ == "__main__":
    main()
