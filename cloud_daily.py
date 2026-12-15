# -*- coding: utf-8 -*-
"""
스마트21 유튜브 — 클라우드 매일 자동 실행 (GitHub Actions 가 매일 18:30 한국시간에 실행)

하는 일
  1) episodes/*.json 중 '예약시간이 아직 안 지났고, 채널에 아직 없는' 영상만 고름
     (채널에 같은 제목 영상이 이미 있으면 건너뜀 → PC 와 동시에 돌아도 중복 업로드 없음)
  2) 고른 편만 영상·쇼츠·썸네일 제작 (json 에 "film" 이 있으면 실사형 make_film.py, 없으면 make_video.py)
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

import make_video as MV          # noqa: E402  영상 제작기(기본형: 슬라이드)
import make_film as MF           # noqa: E402  영상 제작기(실사형: 2026-11-25~)
import youtube_uploader as UP    # noqa: E402  업로더
import seo as SEO                # noqa: E402  설명 링크·태그·해시태그 (2026-12-05~)
import config as C               # noqa: E402

# ─────────────────────────────────────────────
# 설정  ← 여기를 바꾸면 됨
# ─────────────────────────────────────────────
MAX_UPLOADS_PER_RUN = 5      # 하루에 올릴 최대 건수 (유튜브 API 하루 한도 약 6건, 1건분은 설명·태그 갱신에 사용)
SEO_ON = True                # 설명 링크·검색 태그 강화 (seo.py). False 면 예전 그대로
MIN_LEAD_HOURS = 0.5         # 예약시간이 지금부터 이 시간 이내면 예약 대신 바로 공개
# 하루 1편 공개 모드 (2026-11-25 사장님 요청: "당분간 1일 1건")  ← 여기를 바꾸면 됨
#   True  : 모든 영상(본편·쇼츠)을 원래 순서대로 하루 1편씩, 아래 시작일부터 매일 PUBLISH_TIME 에 공개
#   False : episodes json 에 적힌 원래 예약시간(월·수·금) 그대로 공개
DAILY_MODE = True
DAILY_START = "2026-11-25"   # 하루 1편 공개 시작일
DAILY_TIME = "08:00"         # 매일 공개 시각 (한국시간, 2026-11-28 사장님 요청으로 19:00 → 08:00)
DAILY_PER_DAY = 1            # 하루 공개 편수
KST = ZoneInfo("Asia/Seoul")
WARN_DAYS_LEFT = 14          # 남은 공개 영상이 이 일수 미만이면 실행 요약에 경고  ← 여기를 바꾸면 됨
# 실사형 교체 (2026-11-26 사장님 요청: 이미 올라간 슬라이드 영상도 실사형으로)  ← 여기를 바꾸면 됨
#   json 에 "film" 이 있는 편인데 채널에 있는 영상이 옛 슬라이드형(아래 표시 태그 없음)이면
#   실사형으로 새로 올리고, 업로드가 성공하면 옛 영상은 '비공개'로 돌림 (삭제하지 않음 → 언제든 되돌릴 수 있음)
REPLACE_OLD_STYLE = True
FILM_TAG = "스마트21실사3"     # 실사형 영상 표시 태그. 값을 바꾸면 기존 실사형도 다시 만들어 교체됨 (11/28: 제품 전체 보이게 수정본으로 교체 → 2, 12/05: 실사 모드 → 3)
# 교체 범위 (2026-12-05~)  ← 여기를 바꾸면 됨
#   "scheduled" : 아직 공개 전인 예약 영상만 새 방식으로 교체 (이미 공개된 영상은 조회수·댓글 유지)
#   "all"       : 이미 공개된 영상까지 모두 교체 (옛 영상은 비공개)
#   "none"      : 교체 안 함 (앞으로 새로 만드는 영상만 새 방식)
REPLACE_SCOPE = "scheduled"
# 내용 개정 교체 (2026-12-15~, 사장님 요청 "전문가 수준으로")  ← 여기를 바꾸면 됨
#   episodes json 에 "rev": 2 처럼 개정 번호를 적으면, 채널 영상에 같은 개정 표시 태그(스마트21개정2)가 없을 때
#   새로 만들어 올리고 옛 영상은 비공개로 돌림 (REPLACE_SCOPE 범위 안에서만 → 기본은 공개 전 예약 영상만)
#   제목을 바꾼 편은 json "old_titles": ["예전 본편 제목", "예전 쇼츠 제목"] 을 적으면 옛 영상을 찾아 교체
REV_TAG_PREFIX = "스마트21개정"


def clean_title(t):
    """업로더가 실제로 올리는 제목과 똑같이 정리 (< > 제거, 앞뒤 공백 제거)"""
    return str(t).replace("<", "").replace(">", "").strip()


def channel_titles(yt):
    """채널에 이미 올라간 영상 {제목: [영상ID, ...]} 최신순 (비공개·예약 영상 포함)"""
    ch = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    titles, token = {}, None
    while True:
        r = yt.playlistItems().list(part="snippet", playlistId=uploads, maxResults=50, pageToken=token).execute()
        for i in r.get("items", []):
            titles.setdefault(clean_title(i["snippet"]["title"]), []).append(i["snippet"]["resourceId"]["videoId"])
        token = r.get("nextPageToken")
        if not token:
            return titles


def video_info(yt, ids):
    """{영상ID: (태그 목록, status)}"""
    info = {}
    ids = list(ids)
    for n in range(0, len(ids), 50):
        res = yt.videos().list(part="snippet,status", id=",".join(ids[n:n + 50])).execute()
        for v in res.get("items", []):
            info[v["id"]] = (v["snippet"].get("tags", []), v["status"])
    return info


def ep_titles(ep):
    """편 하나의 (본편 제목, 쇼츠 제목) — make_video.write_upload_csv 와 같은 규칙"""
    short = (ep["thumb"]["lines"][0] + " " + ep["thumb"]["lines"][1] + " #Shorts")[:100]
    return clean_title(ep["title"]), clean_title(short)


def rev_tag(ep):
    return f"{REV_TAG_PREFIX}{ep['rev']}" if ep.get("rev") else ""


def required_marks(eps):
    """{제목: [채널 영상에 꼭 있어야 하는 표시 태그]} — 실사형 표시(FILM_TAG) · 개정 표시(스마트21개정N)"""
    need = {}
    film = film_titles(eps)
    for ep in eps:
        for t in ep_titles(ep):
            tags = []
            if t in film:
                tags.append(FILM_TAG)
            if rev_tag(ep):
                tags.append(rev_tag(ep))
            if tags:
                need[t] = tags
    return need


def merge_old_titles(titles, eps):
    """제목을 바꾼 편: 채널의 옛 제목 영상을 새 제목 아래로 모음 → 교체 대상으로 처리"""
    for ep in eps:
        new_main, new_short = ep_titles(ep)
        for old in ep.get("old_titles", []):
            old = clean_title(old)
            new = new_short if old.endswith("#Shorts") else new_main
            if old != new and old in titles:
                titles.setdefault(new, []).extend(titles.pop(old))
    return titles


def film_titles(eps):
    """실사형("film")으로 만드는 편의 제목들 (본편·쇼츠)"""
    os.makedirs(MV.OUT_DIR, exist_ok=True)
    tmp = Path(MV.OUT_DIR) / "_film_rows.csv"
    MV.write_upload_csv(eps, str(tmp))
    by_file = {}
    for ep in eps:
        by_file[MV.UPLOAD_VIDEO_PREFIX + ep["file"] + ".mp4"] = ep
        by_file[MV.UPLOAD_VIDEO_PREFIX + ep["file"] + "_쇼츠.mp4"] = ep
    with open(tmp, encoding="utf-8-sig", newline="") as f:
        return {clean_title(r["제목"]) for r in csv.DictReader(f) if by_file.get(r["파일"], {}).get("film")}


def split_existing(yt, titles, need):
    """채널 영상 정리 → (현재 영상 {제목: ID}, 교체할 옛 영상 {제목: [ID]})
    need = {제목: [필요한 표시 태그]}. 실사형·개정 편인데 표시 태그가 모두 달린 영상이 없으면 '교체 대상'으로 보고 새로 올림"""
    current, replace = {}, {}
    check = {t: ids for t, ids in titles.items() if t in need}
    info = video_info(yt, [i for ids in check.values() for i in ids]) if (REPLACE_OLD_STYLE and check) else {}
    for t, ids in titles.items():
        if t not in check or not REPLACE_OLD_STYLE:
            current[t] = ids[0]
            continue
        marked = [i for i in ids if all(m in info.get(i, ([], {}))[0] for m in need[t])]
        live = [i for i in ids if info.get(i, ([], {}))[1].get("privacyStatus") == "public"]
        if not marked and (REPLACE_SCOPE == "none" or (REPLACE_SCOPE == "scheduled" and live)):
            current[t] = live[0] if live else ids[0]       # 범위 밖 → 그대로 둠
            continue
        if marked:
            current[t] = marked[0]
            # 표시 태그 없는 옛 영상이 아직 공개·예약 상태면 숨김 대상으로 남김
            left = [i for i in ids if i not in marked and (info.get(i, ([], {}))[1].get("privacyStatus") != "private"
                                                         or info.get(i, ([], {}))[1].get("publishAt"))]
            if left:
                replace[t] = left
        else:
            replace[t] = ids
    return current, replace


def hide_old(yt, uploaded, replace, dry):
    """새 실사형 영상이 올라간 제목의 옛 영상을 비공개로 (삭제 안 함)"""
    done = []
    for t in uploaded:
        for vid in replace.get(t, []):
            if not dry:
                yt.videos().update(part="status", body={"id": vid, "status": {
                    "privacyStatus": "private", "selfDeclaredMadeForKids": False}}).execute()
            done.append(f"  - 옛 영상 비공개 전환  {t}  (https://youtu.be/{vid})")
    return done


def daily_slots(rows):
    """하루 1편 모드: 원래 예약 순서대로 줄을 세워 DAILY_START 부터 하루 DAILY_PER_DAY 편씩 공개시각 배정"""
    start = dt.datetime.strptime(DAILY_START + " " + DAILY_TIME, "%Y-%m-%d %H:%M")
    order = sorted(range(len(rows)), key=lambda i: (rows[i]["예약시간"].strip(), i))
    for k, i in enumerate(order):
        rows[i]["예약시간"] = (start + dt.timedelta(days=k // DAILY_PER_DAY)).strftime("%Y-%m-%d %H:%M")


STATUS_COUNT = {}


def reschedule(yt, rows, existing, now, dry):
    """이미 올라간 예약(비공개) 영상의 공개시각을 새 일정으로 바꿈. 시각이 지났으면 바로 공개"""
    want = {}
    for r in rows:
        vid = existing.get(clean_title(r["제목"]))
        if vid:
            want[vid] = (r["예약시간"], r["제목"])
    done = []
    ids = list(want)
    for n in range(0, len(ids), 50):
        res = yt.videos().list(part="status", id=",".join(ids[n:n + 50])).execute()
        for v in res.get("items", []):
            st = v["status"]
            STATUS_COUNT[st.get("privacyStatus")] = STATUS_COUNT.get(st.get("privacyStatus"), 0) + 1
            if st.get("privacyStatus") != "private" or not st.get("publishAt"):
                continue                        # 이미 공개됐거나, 일부러 비공개로 둔 영상은 건드리지 않음
            local, title = want[v["id"]]
            when = dt.datetime.strptime(local, "%Y-%m-%d %H:%M").replace(tzinfo=KST)
            new = {"privacyStatus": "private", "selfDeclaredMadeForKids": st.get("selfDeclaredMadeForKids", False)}
            if when <= now + dt.timedelta(minutes=20):
                new["privacyStatus"] = "public"
                label = "바로 공개"
            else:
                new["publishAt"] = when.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
                if st["publishAt"].startswith(new["publishAt"][:16]):
                    continue                    # 이미 새 일정과 같음
                label = f"공개시각 → {local}"
            if not dry:
                yt.videos().update(part="status", body={"id": v["id"], "status": new}).execute()
            done.append(f"  - {label}  {title}")
    return done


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


def plan_rows(eps, existing, now, playlist_ids=None):
    """올릴 줄(본편·쇼츠) 목록을 예약시간 순서로 만들어 돌려줌"""
    os.makedirs(MV.OUT_DIR, exist_ok=True)
    tmp = Path(MV.OUT_DIR) / "_all_rows.csv"
    MV.write_upload_csv(eps, str(tmp))           # 제작기와 똑같은 규칙으로 제목·설명·예약시간 생성
    with open(tmp, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if DAILY_MODE:
        daily_slots(rows)
    by_file = {}
    for ep in eps:
        by_file[MV.UPLOAD_VIDEO_PREFIX + ep["file"] + ".mp4"] = ep
        by_file[MV.UPLOAD_VIDEO_PREFIX + ep["file"] + "_쇼츠.mp4"] = ep
    if SEO_ON:
        SEO.enrich_rows(rows, lambda r: by_file[r["파일"]], existing, playlist_ids or {})
    for r in rows:
        if by_file[r["파일"]].get("film") and FILM_TAG not in r["태그"].split(","):
            r["태그"] = FILM_TAG + "," + r["태그"]
        rt = rev_tag(by_file[r["파일"]])
        if rt and rt not in r["태그"].split(","):
            r["태그"] = rt + "," + r["태그"]

    todo, skipped_past = [], []
    for r in rows:
        when = dt.datetime.strptime(r["예약시간"].strip(), "%Y-%m-%d %H:%M").replace(tzinfo=KST)
        if clean_title(r["제목"]) in existing:
            continue                                   # 이미 채널에 있음
        if when <= now + dt.timedelta(hours=MIN_LEAD_HOURS):
            if not DAILY_MODE:
                skipped_past.append(r)                 # 예약시간 지남 → 사람이 확인
                continue
            r["예약시간"], r["공개설정"] = "", "공개"   # 하루 1편 모드: 공개 차례가 지났으면 바로 공개로 올림
        r["_when"] = when
        r["_ep"] = by_file[r["파일"]]
        todo.append(r)
    todo.sort(key=lambda r: r["_when"])
    return todo, skipped_past, rows


def render(rows):
    """필요한 편만 제작 (본편이 필요하면 본편+썸네일, 쇼츠가 필요하면 쇼츠)"""
    out = Path(MV.OUT_DIR)
    for r in rows:
        ep, name = r["_ep"], Path(r["파일"]).name
        target = out / name
        if target.exists():
            continue
        film = bool(ep.get("film"))                    # "film" 이 있으면 실사형 제작기(make_film.py)
        kind = "실사형" if film else "기본형"
        if name.endswith("_쇼츠.mp4"):
            print(f"[제작] 쇼츠({kind})  {name}", flush=True)
            if film:
                MF.render_episode(ep, str(target), vertical=True)
            else:
                MV.render_video(ep, str(target), vertical=True)
        else:
            print(f"[제작] 본편({kind})  {name}", flush=True)
            if film:
                MF.render_thumb(ep, str(out / (ep["file"] + ".jpg")))
                MF.render_episode(ep, str(target))
            else:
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


def safe_sync(yt, rows, existing, dry):
    """기존 영상 설명·태그 갱신 — 실패해도 업로드 작업 전체는 멈추지 않게"""
    try:
        return SEO.sync_metadata(yt, rows, existing, C.DESCRIPTION_FOOTER, C.COMMON_TAGS, dry=dry,
                                 header=getattr(C, "DESCRIPTION_HEADER", ""))
    except Exception as e:  # noqa: BLE001
        return [f"  - (설명·태그 갱신 건너뜀: {str(e)[:100]})"]


def safe_header(yt, dry):
    """채널 모든 영상 설명 맨 위에 홈페이지 링크 2줄 (없는 영상만) — 실패해도 전체 작업은 계속"""
    try:
        out = SEO.ensure_header_all(yt, getattr(C, "DESCRIPTION_HEADER", ""), dry=dry)
    except Exception as e:  # noqa: BLE001
        out = [f"  - (건너뜀: {str(e)[:100]})"]
    if out:
        out.insert(0, f"- 설명 맨 위 홈페이지 링크 {'추가 예정' if dry else '추가'}:")
    return out


def summary(lines):
    """GitHub 실행 결과 화면에 요약 표시"""
    text = "\n".join(lines)
    print("\n" + text)
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(text + "\n")


def recent_success(hours=20):
    """upload_result.csv 에 최근 N시간 안의 '성공' 기록이 있는지 (클라우드 기록 시각 = UTC)"""
    p = BASE / "upload_result.csv"
    if not p.exists():
        return False
    limit = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=hours)
    with open(p, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            try:
                t = dt.datetime.strptime(r["일시"].strip(), "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc)
            except (KeyError, ValueError):
                continue
            if r.get("결과") == "성공" and t >= limit:
                return True
    return False


def main():
    dry = "--dry-run" in sys.argv
    now = dt.datetime.now(KST)
    # 예비 실행(낮 11:30): 저녁 실행이 정상으로 올렸으면 건너뜀 (하루 업로드 한도 아끼기)
    if os.environ.get("BACKUP_RUN") == "true" and recent_success():
        summary([f"## 스마트21 유튜브 예비 실행 — {now:%Y-%m-%d %H:%M} (한국시간)",
                 "- 최근 20시간 안에 정상 업로드 기록이 있어 건너뜀"])
        return
    yt = UP.get_youtube()
    eps = load_episodes()
    existing, replace = split_existing(yt, merge_old_titles(channel_titles(yt), eps), required_marks(eps))
    pl_full = full_playlist_ids(yt)
    pl_ids = {name: resolve_playlist(pid, pl_full) for name, pid in MV.PLAYLISTS.items()}
    todo, past, rows = plan_rows(eps, existing, now, pl_ids)
    batch = todo[:MAX_UPLOADS_PER_RUN]
    moved = reschedule(yt, rows, existing, now, dry) if DAILY_MODE else []

    lines = [f"## 스마트21 유튜브 자동 업로드 — {now:%Y-%m-%d %H:%M} (한국시간)",
             f"- 채널에 있는 영상: {len(existing)}개 / 남은 예약 대기: {len(todo)}건 / 오늘 처리: {len(batch)}건"]
    if DAILY_MODE:
        lines.insert(1, f"- 하루 {DAILY_PER_DAY}편 공개 모드: {DAILY_START}부터 매일 {DAILY_TIME}")
    for r in batch:
        lines.append(f"  - {r['예약시간'] or '바로 공개'}  {r['제목']}")
    if STATUS_COUNT:
        lines.append(f"- 올라간 영상 상태: 공개 {STATUS_COUNT.get('public', 0)} / 예약·비공개 {STATUS_COUNT.get('private', 0)}")
    if moved:
        lines.append(f"- 이미 올린 예약 영상 일정 조정 {len(moved)}건:")
        lines += moved
    if replace:
        lines.append(f"- 새 버전(실사형·내용 개정)으로 교체할 옛 영상: {len(replace)}편 (새 영상이 올라가면 옛 영상은 비공개)")
    if past:
        lines.append(f"- ⚠ 예약시간이 지났는데 채널에 없는 영상 {len(past)}건 (예약시간을 고쳐야 올라감):")
        lines += [f"  - {r['예약시간']}  {r['제목']}" for r in past]

    if DAILY_MODE and rows:
        last = max(r["예약시간"] for r in rows if r["예약시간"].strip()) if any(r["예약시간"].strip() for r in rows) else ""
        lines.insert(2, f"- 준비된 영상으로 공개 가능한 마지막 날: {last[:10]}")
        if last and dt.datetime.strptime(last[:10], "%Y-%m-%d").date() - now.date() < dt.timedelta(days=WARN_DAYS_LEFT):
            lines.insert(3, f"- ⚠ 남은 영상이 {WARN_DAYS_LEFT}일치 미만입니다. episodes/ 에 새 편을 추가해야 매일 공개가 끊기지 않습니다.")
            print(f"::warning::남은 공개 영상이 {WARN_DAYS_LEFT}일치 미만 (마지막 {last[:10]})", flush=True)

    # 새 버전은 이미 올라갔는데 옛 영상이 아직 예약 상태로 남은 경우(지난 실행에서 숨기기 실패 등) → 지금 비공개로
    stale = hide_old(yt, [t for t in replace if t in existing], replace, dry)
    if stale:
        lines.append(f"- 남아 있던 옛 버전 예약 영상 비공개 {len(stale)}건:")
        lines += stale

    if dry or not batch:
        lines.append("- (가상 실행: 업로드하지 않음)" if dry else "- 오늘 올릴 영상 없음")
        if SEO_ON:
            meta = safe_sync(yt, rows, existing, dry)
            if meta:
                lines.append(f"- 이미 올라간 영상 설명·태그 {'갱신 예정' if dry else '갱신'} {len(meta)}건:")
                lines += meta
        lines += safe_header(yt, dry)
        summary(lines)
        return

    render(batch)
    # 제작(실사형 6편 ≈ 30분+) 동안 처음 연결이 끊어질 수 있음 → 제작 후 유튜브에 새로 연결
    #   (2026-11-27: 이 문제로 11/27 새벽 실행이 BrokenPipe 로 멈춤 → 수정)
    yt = UP.get_youtube()
    ok_titles = UP.run(to_items(batch, full_playlist_ids(yt))) or []
    hidden = hide_old(yt, [clean_title(t) for t in ok_titles], replace, dry)
    if hidden:
        lines.append(f"- 실사형 교체 완료 {len(hidden)}건:")
        lines += hidden
    if SEO_ON:                       # 업로드가 끝난 뒤 남는 한도로 기존 영상 설명·태그 정리 (하루 최대 20건)
        meta = safe_sync(yt, rows, existing, dry)
        if meta:
            lines.append(f"- 이미 올라간 영상 설명·태그 갱신 {len(meta)}건:")
            lines += meta
    lines += safe_header(yt, dry)
    summary(lines)


if __name__ == "__main__":
    main()
