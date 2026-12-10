# -*- coding: utf-8 -*-
"""
스마트21 유튜브 자동 업로드 프로그램
- YouTube Data API v3 + OAuth(구글 계정 로그인 승인) 방식
- 설정값은 config.py, 업로드 목록은 upload_list.csv(또는 .xlsx) 에서 읽음
- 이 파일은 고치지 않아도 됩니다.

사용법 (명령 프롬프트에서)
  python youtube_uploader.py login                         # 최초 1회 로그인 + 채널 확인
  python youtube_uploader.py list upload_list.csv          # 목록 파일대로 업로드
  python youtube_uploader.py list upload_list.xlsx         # 엑셀 목록도 가능
  python youtube_uploader.py folder                        # config.py 의 VIDEO_FOLDER 안 영상 전부 업로드
  python youtube_uploader.py folder "D:\\영상\\11월"        # 다른 폴더 지정
  (뒤에 --dry-run 을 붙이면 실제 업로드 없이 검사만 함)
"""

import argparse
import csv
import datetime as dt
import os
import random
import shutil
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

# 프로그램 폴더 기준으로 동작 (어디서 실행해도 같은 config.py 사용)
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
import config as C  # noqa: E402

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",     # 영상 업로드
    "https://www.googleapis.com/auth/youtube",            # 썸네일·재생목록·채널 확인
]

# 목록 파일 칸 이름 (한글/영문 모두 인식)
COLUMN_ALIASES = {
    "file": ["file", "파일", "파일경로", "영상파일"],
    "title": ["title", "제목"],
    "description": ["description", "설명"],
    "tags": ["tags", "태그"],
    "privacy": ["privacy", "공개설정", "공개"],
    "publish_at": ["publish_at", "예약시간", "예약공개"],
    "thumbnail": ["thumbnail", "썸네일"],
    "playlist_id": ["playlist_id", "재생목록id", "재생목록"],
    "category_id": ["category_id", "카테고리"],
}
PRIVACY_WORDS = {
    "공개": "public", "public": "public",
    "일부공개": "unlisted", "일부 공개": "unlisted", "unlisted": "unlisted",
    "비공개": "private", "private": "private",
}
RETRY_STATUS = {500, 502, 503, 504}


# ═════════════════════════════════════════════
# 1. 로그인 (OAuth)
# ═════════════════════════════════════════════
def get_youtube():
    """구글 로그인 후 YouTube API 객체를 돌려줌. 두 번째부터는 token.json 으로 자동 로그인."""
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
    except ImportError:
        sys.exit("[오류] 필요한 프로그램이 없습니다. 먼저 실행하세요:  pip install -r requirements.txt")

    secret = BASE_DIR / C.CLIENT_SECRET_FILE
    token = BASE_DIR / C.TOKEN_FILE
    creds = None

    if token.exists():
        creds = Credentials.from_authorized_user_file(str(token), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception:
                print("[안내] 로그인 정보가 만료되어 다시 로그인합니다.")
                creds = None
        if not creds or not creds.valid:
            if os.environ.get("CI"):   # 클라우드(GitHub Actions)에는 브라우저가 없으므로 여기서 멈춤
                sys.exit("[오류] 유튜브 로그인 정보(YT_TOKEN)가 만료됐거나 잘못됐습니다. "
                         "PC에서 다시 로그인한 뒤 새 token.json 내용을 GitHub Secrets의 YT_TOKEN 에 넣어 주세요.")
            if not secret.exists():
                sys.exit(f"[오류] {secret.name} 파일이 없습니다. 안내서 2단계를 따라 내려받아 이 폴더에 넣어 주세요.")
            flow = InstalledAppFlow.from_client_secrets_file(str(secret), SCOPES)
            print("[안내] 브라우저가 열리면 유튜브 채널을 관리하는 구글 계정으로 로그인 → '허용'을 누르세요.")
            creds = flow.run_local_server(port=0, prompt="consent")
        token.write_text(creds.to_json(), encoding="utf-8")

    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def cmd_login():
    yt = get_youtube()
    res = yt.channels().list(part="snippet,statistics", mine=True).execute()
    items = res.get("items", [])
    if not items:
        print("[주의] 로그인은 됐지만 이 계정에 유튜브 채널이 없습니다. 채널을 관리하는 계정으로 다시 로그인하세요.")
        print(f"       ({C.TOKEN_FILE} 파일을 지우고 login 을 다시 실행)")
        return
    ch = items[0]
    print("[완료] 로그인 성공")
    print(f"  채널명 : {ch['snippet']['title']}")
    print(f"  채널ID : {ch['id']}")
    print(f"  구독자 : {ch['statistics'].get('subscriberCount', '비공개')}")


# ═════════════════════════════════════════════
# 2. 업로드 목록 만들기
# ═════════════════════════════════════════════
def _norm_header(h):
    h = (h or "").strip().lower().replace(" ", "")
    for key, names in COLUMN_ALIASES.items():
        if h in [n.replace(" ", "") for n in names]:
            return key
    return None


def read_list_file(path: Path):
    """CSV(엑셀에서 'CSV UTF-8'로 저장) 또는 XLSX 를 읽어 [{file, title, ...}] 로 돌려줌"""
    rows = []
    if path.suffix.lower() in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        ws = load_workbook(path, data_only=True).active
        data = list(ws.iter_rows(values_only=True))
        header = [_norm_header(str(h) if h is not None else "") for h in data[0]]
        for r in data[1:]:
            rows.append({header[i]: ("" if v is None else v) for i, v in enumerate(r) if i < len(header) and header[i]})
    else:
        for enc in ("utf-8-sig", "cp949"):        # 엑셀 기본 저장(cp949)도 읽히게
            try:
                with open(path, encoding=enc, newline="") as f:
                    reader = csv.reader(f)
                    data = list(reader)
                break
            except UnicodeDecodeError:
                continue
        header = [_norm_header(h) for h in data[0]]
        for r in data[1:]:
            rows.append({header[i]: v for i, v in enumerate(r) if i < len(header) and header[i]})

    items = []
    for n, r in enumerate(rows, start=2):        # 엑셀 행 번호 기준 (1행=제목줄)
        f = str(r.get("file", "")).strip()
        if not f or f.startswith("#"):           # 빈 줄·주석 줄 건너뜀
            continue
        fp = Path(f)
        if not fp.is_absolute():
            fp = (path.parent / fp).resolve()
        thumb = str(r.get("thumbnail", "")).strip()
        if thumb and not Path(thumb).is_absolute():
            thumb = str((path.parent / thumb).resolve())
        items.append({
            "row": n,
            "file": fp,
            "title": str(r.get("title", "")).strip(),
            "description": str(r.get("description", "")).strip(),
            "tags": str(r.get("tags", "")).strip(),
            "privacy": str(r.get("privacy", "")).strip(),
            "publish_at": r.get("publish_at", ""),
            "thumbnail": thumb,
            "playlist_id": str(r.get("playlist_id", "")).strip(),
            "category_id": str(r.get("category_id", "")).strip(),
        })
    return items


def scan_folder(folder: Path):
    """폴더 안 영상 목록 생성.
    - 제목: 파일명 (같은 이름의 .txt 가 있으면 1줄=제목, 2줄부터=설명)
    - 썸네일: 같은 이름의 .jpg/.jpeg/.png 가 있으면 자동 사용
    """
    exts = [e.lower() for e in C.VIDEO_EXTENSIONS]
    items = []
    for fp in sorted(folder.iterdir()):
        if not fp.is_file() or fp.suffix.lower() not in exts:
            continue
        title, desc = fp.stem.replace("_", " "), ""
        txt = fp.with_suffix(".txt")
        if txt.exists():
            lines = txt.read_text(encoding="utf-8-sig", errors="ignore").splitlines()
            if lines:
                title = lines[0].strip() or title
                desc = "\n".join(lines[1:]).strip()
        thumb = ""
        for ext in (".jpg", ".jpeg", ".png"):
            if fp.with_suffix(ext).exists():
                thumb = str(fp.with_suffix(ext))
                break
        items.append({"row": "-", "file": fp, "title": title, "description": desc, "tags": "",
                      "privacy": "", "publish_at": "", "thumbnail": thumb, "playlist_id": "", "category_id": ""})
    return items


# ═════════════════════════════════════════════
# 3. 검사 (유튜브 규칙에 맞는지)
# ═════════════════════════════════════════════
def parse_publish_at(v):
    """'2026-12-01 09:00' (한국시간) → UTC ISO 문자열. 비어 있으면 None"""
    if v in ("", None):
        return None
    if isinstance(v, dt.datetime):
        t = v
    else:
        s = str(v).strip().replace("/", "-").replace(".", "-")
        t = None
        for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                t = dt.datetime.strptime(s, fmt)
                break
            except ValueError:
                pass
        if t is None:
            raise ValueError(f"예약시간 형식 오류: '{v}' (예: 2026-12-01 09:00)")
    if t.tzinfo is None:
        t = t.replace(tzinfo=ZoneInfo(C.TIMEZONE))
    if t <= dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=15):
        raise ValueError(f"예약시간이 지금보다 최소 15분 뒤여야 합니다: {v}")
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def with_header(desc, header):
    """설명 맨 위에 header 줄들을 넣음. 이미 어디 있든 먼저 지워서 두 번 들어가지 않게"""
    h = [l.strip() for l in str(header).strip().split("\n") if l.strip()]
    if not h:
        return desc
    body = [l for l in desc.split("\n") if l.strip() not in h]
    while body and not body[0].strip():
        body.pop(0)
    return "\n".join(h) + ("\n\n" + "\n".join(body) if body else "")


def build_request(it):
    """목록 1줄 → 유튜브 API 요청 내용. 문제가 있으면 ValueError"""
    errs = []
    if not it["file"].exists():
        errs.append(f"영상 파일 없음: {it['file']}")
    title = it["title"] or it["file"].stem
    title = title.replace("<", "").replace(">", "")          # 유튜브는 < > 금지
    if len(title) > 100:
        errs.append(f"제목이 100자를 넘음({len(title)}자)")

    desc = it["description"].replace("\\n", "\n")            # 엑셀에서 \n 으로 줄바꿈 표시 가능
    if C.DESCRIPTION_FOOTER.strip():
        desc = (desc + "\n" + C.DESCRIPTION_FOOTER).strip()
    desc = with_header(desc, getattr(C, "DESCRIPTION_HEADER", ""))   # 맨 위 홈페이지 링크 2줄
    desc = desc.replace("<", "").replace(">", "")
    if len(desc.encode("utf-8")) > 5000:
        errs.append("설명이 5000바이트(한글 약 1,600자)를 넘음")

    raw = it["tags"].replace("#", ",").replace("|", ",")
    tags = [t.strip() for t in raw.split(",") if t.strip()]
    for t in C.COMMON_TAGS:
        if t not in tags:
            tags.append(t)
    while tags and sum(len(t) + 2 for t in tags) > 500:     # 태그 전체 500자 제한 → 뒤에서부터 잘라냄
        tags.pop()

    privacy = PRIVACY_WORDS.get(str(it["privacy"]).strip().lower(), None) if it["privacy"] else C.DEFAULT_PRIVACY
    if privacy is None:
        errs.append(f"공개설정 값 오류: '{it['privacy']}' (공개/일부공개/비공개)")

    publish_at = None
    try:
        publish_at = parse_publish_at(it["publish_at"])
    except ValueError as e:
        errs.append(str(e))
    if publish_at:
        privacy = "private"                                   # 예약 공개는 반드시 비공개로 올린 뒤 시간이 되면 공개됨

    thumb = it["thumbnail"]
    if thumb:
        tp = Path(thumb)
        if not tp.exists():
            errs.append(f"썸네일 파일 없음: {thumb}")
        elif tp.stat().st_size > 2 * 1024 * 1024:
            errs.append("썸네일이 2MB를 넘음")

    if errs:
        raise ValueError(" / ".join(errs))

    status = {"privacyStatus": privacy, "selfDeclaredMadeForKids": bool(C.MADE_FOR_KIDS)}
    if publish_at:
        status["publishAt"] = publish_at
    body = {
        "snippet": {
            "title": title,
            "description": desc,
            "tags": tags,
            "categoryId": it["category_id"] or C.DEFAULT_CATEGORY_ID,
            "defaultLanguage": C.DEFAULT_LANGUAGE,
            "defaultAudioLanguage": C.DEFAULT_LANGUAGE,
        },
        "status": status,
    }
    return body, thumb, (it["playlist_id"] or C.DEFAULT_PLAYLIST_ID)


# ═════════════════════════════════════════════
# 4. 업로드 (이어올리기 + 자동 재시도)
# ═════════════════════════════════════════════
def resumable_upload(request, label):
    from googleapiclient.errors import HttpError
    response, retry = None, 0
    while response is None:
        try:
            status, response = request.next_chunk()
            if status:
                print(f"\r  업로드 중... {int(status.progress() * 100):3d}%", end="", flush=True)
        except HttpError as e:
            if e.resp.status in RETRY_STATUS:
                err = f"서버 오류 {e.resp.status}"
            else:
                raise
        except (OSError, ConnectionError, TimeoutError) as e:
            err = f"네트워크 오류 {e}"
        else:
            continue
        retry += 1
        if retry > C.MAX_RETRIES:
            raise RuntimeError(f"재시도 {C.MAX_RETRIES}회 실패: {err}")
        wait = min(2 ** retry, 64) + random.random()
        print(f"\n  [재시도 {retry}/{C.MAX_RETRIES}] {err} → {wait:.0f}초 후 이어서 올립니다")
        time.sleep(wait)
    print("\r  업로드 중... 100%")
    return response


def upload_one(yt, body, file, thumb, playlist_id):
    from googleapiclient.http import MediaFileUpload
    media = MediaFileUpload(str(file), chunksize=C.CHUNK_SIZE_MB * 1024 * 1024, resumable=True)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media, notifySubscribers=True)
    res = resumable_upload(req, file.name)
    vid = res["id"]
    notes = []
    if thumb:
        try:
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(thumb)).execute()
            notes.append("썸네일 적용")
        except Exception as e:  # 채널 전화번호 인증이 안 되어 있으면 썸네일만 실패
            notes.append(f"썸네일 실패({_short(e)})")
    if playlist_id:
        try:
            yt.playlistItems().insert(part="snippet", body={"snippet": {
                "playlistId": playlist_id, "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()
            notes.append("재생목록 추가")
        except Exception as e:
            notes.append(f"재생목록 실패({_short(e)})")
    return vid, notes


def _rowlabel(it):
    return f"[{it['row']}행] " if it["row"] != "-" else ""


def _short(e):
    s = str(e)
    return s[:120] + ("…" if len(s) > 120 else "")


# ═════════════════════════════════════════════
# 5. 결과 기록 (중복 업로드 방지)
# ═════════════════════════════════════════════
LOG_FIELDS = ["일시", "파일", "크기", "제목", "공개설정", "예약공개(UTC)", "결과", "영상ID", "링크", "비고"]


def load_done():
    p = BASE_DIR / C.RESULT_LOG_FILE
    done = set()
    if p.exists():
        with open(p, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if r.get("결과") == "성공":
                    done.add((r["파일"], r["크기"]))
    return done


def write_log(row):
    p = BASE_DIR / C.RESULT_LOG_FILE
    new = not p.exists()
    with open(p, "a", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)


# ═════════════════════════════════════════════
# 6. 실행
# ═════════════════════════════════════════════
def run(items, dry_run=False, move_done=False, force=False):
    if not items:
        print("[안내] 올릴 영상이 없습니다.")
        return
    done = load_done()
    plan = []
    print(f"\n■ 검사: 총 {len(items)}건")
    for it in items:
        key = (str(it["file"]), str(it["file"].stat().st_size) if it["file"].exists() else "")
        try:
            body, thumb, pl = build_request(it)
        except ValueError as e:
            print(f"  ✗ {_rowlabel(it)}{it['file'].name} → {e}")
            continue
        if key in done and not force:
            print(f"  - {_rowlabel(it)}{it['file'].name} → 이미 올린 영상이라 건너뜀 (다시 올리려면 --force)")
            continue
        s = body["status"]
        when = f", 예약 {it['publish_at']}" if s.get("publishAt") else ""
        print(f"  ✓ {_rowlabel(it)}{it['file'].name} → '{body['snippet']['title']}' ({s['privacyStatus']}{when})")
        plan.append((it, body, thumb, pl, key))

    if dry_run:
        print(f"\n[가상 실행] 업로드 가능 {len(plan)}건. 실제 업로드는 --dry-run 을 빼고 실행하세요.")
        return
    if not plan:
        return

    yt = get_youtube()
    ok = fail = 0
    ok_titles = []                       # 성공한 영상 제목 (클라우드 실사형 교체용)
    for i, (it, body, thumb, pl, key) in enumerate(plan, start=1):
        print(f"\n[{i}/{len(plan)}] {it['file'].name}")
        row = {"일시": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "파일": key[0], "크기": key[1],
               "제목": body["snippet"]["title"], "공개설정": body["status"]["privacyStatus"],
               "예약공개(UTC)": body["status"].get("publishAt", "")}
        try:
            vid, notes = upload_one(yt, body, it["file"], thumb, pl)
            row.update({"결과": "성공", "영상ID": vid, "링크": f"https://youtu.be/{vid}", "비고": ", ".join(notes)})
            print(f"  완료 → https://youtu.be/{vid}  {' / '.join(notes)}")
            ok += 1
            ok_titles.append(body["snippet"]["title"])
            if move_done and C.DONE_FOLDER_NAME:
                dest = it["file"].parent / C.DONE_FOLDER_NAME
                dest.mkdir(exist_ok=True)
                for f in [it["file"], it["file"].with_suffix(".txt")] + ([Path(thumb)] if thumb else []):
                    if f.exists():
                        shutil.move(str(f), str(dest / f.name))
        except Exception as e:
            msg = _short(e)
            if "quotaExceeded" in str(e) or "uploadLimitExceeded" in str(e):
                msg = "오늘 업로드 한도 초과 → 내일(한국시간 오후 4~5시 이후 초기화) 다시 실행하세요"
            row.update({"결과": "실패", "영상ID": "", "링크": "", "비고": msg})
            print(f"  실패 → {msg}")
            fail += 1
            write_log(row)
            if "한도 초과" in msg:
                break
            continue
        write_log(row)
    print(f"\n■ 끝: 성공 {ok}건 / 실패 {fail}건  (기록: {C.RESULT_LOG_FILE})")
    return ok_titles


def main():
    ap = argparse.ArgumentParser(description="스마트21 유튜브 자동 업로드")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("login", help="최초 로그인 및 채널 확인")
    p1 = sub.add_parser("list", help="목록 파일(CSV/XLSX)대로 업로드")
    p1.add_argument("listfile")
    p2 = sub.add_parser("folder", help="폴더 안 영상 전부 업로드")
    p2.add_argument("path", nargs="?", default=C.VIDEO_FOLDER)
    for p in (p1, p2):
        p.add_argument("--dry-run", action="store_true", help="업로드 없이 검사만")
        p.add_argument("--force", action="store_true", help="이미 올린 영상도 다시 업로드")
    a = ap.parse_args()

    if a.cmd == "login":
        cmd_login()
    elif a.cmd == "list":
        lf = Path(a.listfile)
        if not lf.is_absolute():
            lf = (Path.cwd() / lf) if (Path.cwd() / lf).exists() else (BASE_DIR / lf)
        if not lf.exists():
            sys.exit(f"[오류] 목록 파일이 없습니다: {lf}")
        run(read_list_file(lf), a.dry_run, force=a.force)
    elif a.cmd == "folder":
        folder = Path(a.path)
        if not folder.is_dir():
            sys.exit(f"[오류] 폴더가 없습니다: {folder}  (config.py 의 VIDEO_FOLDER 를 확인)")
        run(scan_folder(folder), a.dry_run, move_done=True, force=a.force)


if __name__ == "__main__":
    main()
