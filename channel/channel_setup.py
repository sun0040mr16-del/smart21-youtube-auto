# -*- coding: utf-8 -*-
"""스마트21 유튜브 채널 메인 화면(홈) 꾸미기 — GitHub Actions 에서 실행

  python channel/channel_setup.py check   → 현재 상태만 출력 (변경 없음, 한도 거의 안 씀)
  python channel/channel_setup.py apply   → 아래 설정을 채널에 반영

반영 항목: 채널 소개·키워드·국가, 배너, 예고편 영상 업로드+지정, 재생목록 설명, 홈 탭 섹션
(프로필 사진·링크는 유튜브 API로 바꿀 수 없음 → 유튜브 스튜디오에서 처리)
문구는 channel_text.py 에서 바꾸면 됨.
"""
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import youtube_uploader as UP          # noqa: E402  (로그인 재사용)
import channel_text as T               # noqa: E402
from googleapiclient.http import MediaFileUpload   # noqa: E402
from googleapiclient.errors import HttpError       # noqa: E402

BANNER = HERE / "banner.jpg"
TRAILER_THUMB = HERE / "trailer_thumb.jpg"
TRAILER_FILE = HERE / "trailer.mp4"    # 저장소에 없으면 업로드 건너뜀


def log(*a):
    print(*a, flush=True)


def safe(name, fn):
    """한 항목이 실패해도 나머지는 계속"""
    try:
        r = fn()
        log(f"[완료] {name}")
        return r
    except HttpError as e:
        log(f"[실패] {name}: {e.status_code} {e.reason}")
    except Exception as e:  # noqa: BLE001
        log(f"[실패] {name}: {e}")


def get_state(yt):
    ch = yt.channels().list(part="id,snippet,brandingSettings,contentDetails", mine=True).execute()["items"][0]
    pls, tok = [], None
    while True:
        r = yt.playlists().list(part="snippet,contentDetails", mine=True, maxResults=50, pageToken=tok).execute()
        pls += r.get("items", [])
        tok = r.get("nextPageToken")
        if not tok:
            break
    vids, tok = [], None
    up = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    while True:
        r = yt.playlistItems().list(part="snippet,status", playlistId=up, maxResults=50, pageToken=tok).execute()
        vids += r.get("items", [])
        tok = r.get("nextPageToken")
        if not tok:
            break
    secs = yt.channelSections().list(part="snippet,contentDetails", mine=True).execute().get("items", [])
    return ch, pls, vids, secs


def show(ch, pls, vids, secs):
    b = ch.get("brandingSettings", {})
    log("■ 채널:", ch["snippet"]["title"], ch["id"], ch["snippet"].get("customUrl", ""))
    log("  소개 앞부분:", (b.get("channel", {}).get("description") or "")[:80].replace("\n", " / "))
    log("  키워드:", b.get("channel", {}).get("keywords", ""))
    log("  예고편:", b.get("channel", {}).get("unsubscribedTrailer", "(없음)"))
    log("  배너:", "있음" if b.get("image", {}).get("bannerExternalUrl") else "(없음/확인불가)")
    log(f"■ 재생목록 {len(pls)}개")
    for p in pls:
        log(f"  - {p['snippet']['title']} | {p['id']} | 영상 {p['contentDetails']['itemCount']}")
    log(f"■ 업로드 영상 {len(vids)}개 (최근 5개)")
    for v in vids[:5]:
        log(f"  - {v['snippet']['title']} | {v['snippet']['resourceId']['videoId']} | {v.get('status', {}).get('privacyStatus')}")
    log(f"■ 홈 탭 섹션 {len(secs)}개")
    for s in secs:
        log(f"  - {s['snippet'].get('type')} | {s['snippet'].get('title', '')} | {s.get('contentDetails', {})}")


def find_playlist(pls, name):
    for p in pls:
        if p["snippet"]["title"].replace(" ", "") == name.replace(" ", ""):
            return p
    for p in pls:
        if name.replace(" ", "") in p["snippet"]["title"].replace(" ", ""):
            return p
    return None


def upload_trailer(yt, vids, pls):
    # 같은 제목이 이미 있으면 그 영상 사용 (중복 업로드 방지)
    for v in vids:
        if v["snippet"]["title"].strip() == T.TRAILER_TITLE:
            vid = v["snippet"]["resourceId"]["videoId"]
            log(f"  이미 올라간 예고편 사용: {vid}")
            return vid
    if not TRAILER_FILE.exists():
        log("  예고편 파일 없음 → 기존 영상 사용:", T.TRAILER_FALLBACK_ID)
        return T.TRAILER_FALLBACK_ID
    body = {
        "snippet": {"title": T.TRAILER_TITLE, "description": T.TRAILER_DESC,
                    "tags": T.TRAILER_TAGS, "categoryId": "28", "defaultLanguage": "ko",
                    "defaultAudioLanguage": "ko"},
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
    }
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(TRAILER_FILE), chunksize=8 * 1024 * 1024, resumable=True))
    resp = None
    while resp is None:
        st, resp = req.next_chunk()
        if st:
            log(f"  업로드 {int(st.progress() * 100)}%")
    vid = resp["id"]
    log(f"  예고편 업로드 완료: https://youtu.be/{vid}")
    if TRAILER_THUMB.exists():
        safe("예고편 썸네일", lambda: yt.thumbnails().set(videoId=vid, media_body=str(TRAILER_THUMB)).execute())
    p = find_playlist(pls, "회사·제품 소개")
    if p:
        safe("예고편 → 회사소개 재생목록", lambda: yt.playlistItems().insert(part="snippet", body={"snippet": {
            "playlistId": p["id"], "position": 0, "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute())
    return vid


def apply(yt):
    ch, pls, vids, secs = get_state(yt)
    show(ch, pls, vids, secs)
    cid = ch["id"]

    # 1) 예고편 영상
    trailer = safe("예고편 영상 준비", lambda: upload_trailer(yt, vids, pls)) or T.TRAILER_FALLBACK_ID

    # 2) 배너 업로드 → 주소 받기
    banner_url = None
    if BANNER.exists():
        r = safe("배너 이미지 업로드", lambda: yt.channelBanners().insert(
            media_body=MediaFileUpload(str(BANNER), mimetype="image/jpeg")).execute())
        banner_url = (r or {}).get("url")

    # 3) 채널 소개·키워드·예고편·배너 한 번에
    bs = ch.get("brandingSettings", {})
    chan = dict(bs.get("channel", {}))
    chan.update({"description": T.CHANNEL_DESC, "keywords": T.CHANNEL_KEYWORDS,
                 "country": "KR", "defaultLanguage": "ko", "unsubscribedTrailer": trailer})
    body = {"id": cid, "brandingSettings": {"channel": chan}}
    if banner_url:
        body["brandingSettings"]["image"] = {"bannerExternalUrl": banner_url}
    safe("채널 소개·키워드·예고편·배너 반영", lambda: yt.channels().update(part="brandingSettings", body=body).execute())

    # 4) 재생목록 설명
    for name, desc in T.PLAYLIST_DESC.items():
        p = find_playlist(pls, name)
        if not p:
            log(f"[건너뜀] 재생목록 '{name}' 없음")
            continue
        sn = {"title": p["snippet"]["title"], "description": desc, "defaultLanguage": "ko"}
        safe(f"재생목록 설명: {p['snippet']['title']}", lambda sn=sn, p=p: yt.playlists().update(
            part="snippet", body={"id": p["id"], "snippet": sn}).execute())

    # 5) 홈 탭 섹션: 기존 것 지우고 순서대로 다시 만들기
    for s in secs:
        safe(f"기존 섹션 삭제 {s['snippet'].get('type')}", lambda s=s: yt.channelSections().delete(id=s["id"]).execute())
    pos = 0
    for sec in T.SECTIONS:
        if sec["type"] == "singlePlaylist":
            p = find_playlist(pls, sec["playlist"])
            if not p:
                log(f"[건너뜀] 섹션 재생목록 '{sec['playlist']}' 없음")
                continue
            body = {"snippet": {"type": "singlePlaylist", "position": pos},
                    "contentDetails": {"playlists": [p["id"]]}}
        else:
            body = {"snippet": {"type": sec["type"], "position": pos}}
        ok = safe(f"섹션 {pos + 1}: {sec.get('playlist', sec['type'])}",
                  lambda body=body: yt.channelSections().insert(part="snippet,contentDetails", body=body).execute())
        if ok:
            pos += 1
        time.sleep(1)

    log("\n===== 반영 후 상태 =====")
    show(*get_state(yt))


if __name__ == "__main__":
    mode = (sys.argv[1] if len(sys.argv) > 1 else "check").strip()
    yt = UP.get_youtube()
    if mode == "apply":
        apply(yt)
    else:
        show(*get_state(yt))
