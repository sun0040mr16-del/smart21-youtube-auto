# -*- coding: utf-8 -*-
"""
스마트21 유튜브 검색 노출·홍보 강화 (2026-12-05 사장님 요청: "링크·태그·검색 다양하게, 홍보가 되게")

하는 일 (cloud_daily.py 가 업로드 전에 자동 적용)
  1) 태그(검색어): 편마다 적은 태그 + 제품군별 검색어 + 공통 검색어를 합쳐 유튜브 한도(500자) 안에서 최대한 채움
  2) 설명란 링크:
       - 함께 보면 좋은 영상(같은 제품군, 이미 공개된 영상) 최대 3개
       - 제품군 재생목록 전체 보기, 채널 구독 링크
       - 쇼츠 → 본편 영상 바로가기
       - 회사 연락처·홈페이지·제품상담·A/S (config.py DESCRIPTION_FOOTER, 업로더가 맨 아래에 붙임)
  3) 해시태그: 설명 맨 끝 4~5개 (#스마트21 + 제품군 + 편 주제). 앞 3개는 영상 제목 위에 표시됨
  4) 이미 올라간 영상도 하루 최대 META_UPDATES_PER_RUN 건씩 새 설명·태그로 고침 (영상·조회수는 그대로)
  5) 설명 맨 위 홈페이지 링크 2줄(config.py DESCRIPTION_HEADER) — 채널의 모든 영상(직접 올린 영상 포함)에
     없으면 하루 최대 HEADER_UPDATES_PER_RUN 건씩 넣음 (2026-12-10 사장님 요청)

※ 설명란에 검색어를 나열하는 것은 유튜브 스팸 정책(키워드 나열) 위반이라 넣지 않음 → 검색어는 '태그'에만.
※ 근거 없는 수식어(최저가·1위·우수조달 등)는 넣지 않음.
"""

# ─────────────────────────────────────────────
# 설정  ← 여기를 바꾸면 됨
# ─────────────────────────────────────────────
CHANNEL_ID = "UCKN7v4nSXj8iM4M7YE1Pp4g"
SUBSCRIBE_URL = f"https://www.youtube.com/channel/{CHANNEL_ID}?sub_confirmation=1"
META_UPDATES_PER_RUN = 20       # 이미 올라간 영상 설명·태그 고치기 하루 최대 건수 (1건 = API 50점)
HEADER_UPDATES_PER_RUN = 40     # 맨 위 홈페이지 링크 넣기 하루 최대 건수 (1건 = API 50점)
RELATED_MAX = 3                 # '함께 보면 좋은 영상' 최대 개수

# 제품군(재생목록 이름)별 검색어 태그  ← 여기에 검색어를 더 넣으면 됨
CATEGORY_TAGS = {
    "LED전광판": ["LED전광판", "LED전광판제작", "LED전광판설치", "LED전광판가격", "LED전광판견적", "전광판",
                 "전광판업체", "LED디스플레이", "LED사이니지", "실내LED전광판", "옥외LED전광판", "LED비디오월",
                 "LED스크린", "LED전광판업체"],
    "DID": ["DID", "디지털사이니지", "디지털사이니지가격", "스탠드DID", "벽걸이DID", "광고용모니터", "멀티비전",
            "비디오월", "안내모니터", "메뉴보드", "CMS"],
    "ESL": ["ESL", "전자가격표시기", "전자가격표", "전자라벨", "전자가격표시기가격", "스마트가격표",
            "디지털가격표", "전자명패", "무인매장"],
    "키오스크": ["키오스크", "무인키오스크", "주문키오스크", "키오스크가격", "키오스크제작", "터치키오스크",
              "셀프주문", "무인주문기"],
    "회사소개": ["LED전광판업체", "디지털사이니지업체", "디스플레이전문기업", "나라장터", "학교장터", "공공조달",
             "LED전광판제작", "전광판시공"],
    "": ["생활꿀팁", "생활정보", "전자제품관리"],
}
# 모든 제품 영상 공통 검색어 (생활 팁 편 제외)
COMMON_SEO_TAGS = ["스마트21", "SMART21", "스마트21 LED", "광주LED전광판", "LED전광판 전국시공", "키오스크", "DID",
                   "전자가격표시기", "비디오월", "디지털사이니지"]
# 제품군별 대표 해시태그 (설명 맨 끝)
CATEGORY_HASHTAG = {"LED전광판": "LED전광판", "DID": "디지털사이니지", "ESL": "전자가격표시기",
                    "키오스크": "키오스크", "회사소개": "LED전광판", "": "생활꿀팁"}
FILM_MARK_PREFIX = "스마트21실사"   # cloud_daily.FILM_TAG 앞부분 (실사형 버전 표시 태그)
REV_MARK_PREFIX = "스마트21개정"    # cloud_daily.REV_TAG_PREFIX (내용 개정 표시 태그)
MARK_PREFIXES = (FILM_MARK_PREFIX, REV_MARK_PREFIX)
TAG_LIMIT = 480                 # 유튜브 태그 전체 500자 제한 (여유 20자)


def _tag_len(t):
    return len(t) + (2 if " " in t else 0) + 1      # 띄어쓰기 있는 태그는 따옴표 2자 + 구분 쉼표


def build_tags(ep, extra_first=()):
    """편 태그 + 제품군 검색어 + 공통 검색어 → 중복 없이 500자 안으로"""
    cat = ep.get("playlist", "")
    pool = list(extra_first) + list(ep.get("tags", [])) + CATEGORY_TAGS.get(cat, [])
    if cat:
        pool += COMMON_SEO_TAGS
    out, seen, total = [], set(), 0
    for t in pool:
        t = t.strip()
        k = t.replace(" ", "").lower()
        if not t or k in seen:
            continue
        if total + _tag_len(t) > TAG_LIMIT:
            continue
        seen.add(k)
        out.append(t)
        total += _tag_len(t)
    return out


def _strip_hashtags(desc):
    """편 설명 맨 끝의 해시태그 줄을 떼어냄 (새로 정리해서 붙이기 위해)"""
    lines = desc.rstrip().split("\n")
    old = []
    while lines and lines[-1].strip().startswith("#"):
        old = lines.pop().split() + old
    return "\n".join(lines).rstrip(), [h.lstrip("#") for h in old if h.startswith("#")]


def _hashtags(ep, old, short=False):
    cat = ep.get("playlist", "")
    tags = (["Shorts"] if short else []) + ["스마트21", CATEGORY_HASHTAG.get(cat, "")] + old + list(ep.get("tags", []))[:3]
    out, seen = [], set()
    for t in tags:
        t = t.replace(" ", "").replace("#", "")
        if t and t.lower() not in seen:
            seen.add(t.lower())
            out.append("#" + t)
    return " ".join(out[:5])          # 해시태그는 15개 넘으면 전부 무시됨 → 5개만


def _related(row, rows, ep_of, existing, n=RELATED_MAX):
    """같은 제품군 본편 중 이 영상보다 먼저 공개되는(=이미 볼 수 있는) 영상, 최근 것부터"""
    me = ep_of(row)
    my_slot = row["예약시간"].strip() or "9999"
    cands = []
    for r in rows:
        if r is row or r["파일"].endswith("_쇼츠.mp4"):
            continue
        vid = existing.get(_ct(r["제목"]))
        slot = r["예약시간"].strip()
        if not vid or not slot or slot >= my_slot:
            continue
        same = ep_of(r).get("playlist", "") == me.get("playlist", "")
        if me.get("playlist", "") and not ep_of(r).get("playlist", ""):
            continue                     # 제품 영상에는 생활 팁 영상을 붙이지 않음
        cands.append((same, slot, r["제목"], vid))
    cands.sort(key=lambda c: (c[0], c[1]), reverse=True)
    return [(t, v) for _s, _sl, t, v in cands[:n]]


def _ct(t):
    return str(t).replace("<", "").replace(">", "").strip()


def enrich_rows(rows, ep_of, existing, playlist_ids):
    """rows(업로드 목록 줄)의 '설명'·'태그'를 홍보용으로 다시 만듦
    ep_of(row) → 그 줄의 episode, existing = {채널 제목: 영상ID}, playlist_ids = {재생목록 이름: 전체 ID}"""
    mains = {r["파일"][:-4]: r for r in rows if not r["파일"].endswith("_쇼츠.mp4")}
    for r in rows:
        ep = ep_of(r)
        if r.get("_seo_done"):
            continue
        short = r["파일"].endswith("_쇼츠.mp4")
        cat = ep.get("playlist", "")
        body, old = _strip_hashtags(ep["description"])
        parts = []
        if short:
            parts.append(body.split("\n\n")[0])
            main = mains.get(r["파일"][:-len("_쇼츠.mp4")])
            vid = existing.get(_ct(main["제목"])) if main else None
            if vid:
                parts.append(f"▶ 전체 영상 보기: https://youtu.be/{vid}")
            else:
                parts.append("▶ 전체 영상은 채널에서 확인하세요.")
        else:
            parts.append(body)
            rel = _related(r, rows, ep_of, existing)
            if rel:
                parts.append("▶ 함께 보면 좋은 영상\n" + "\n".join(f"· {t.split('|')[0].strip()}  https://youtu.be/{v}"
                                                            for t, v in rel))
        links = []
        pid = playlist_ids.get(cat, "")
        if pid:
            links.append(f"▶ {cat} 영상 모아보기: https://www.youtube.com/playlist?list={pid}")
        links.append(f"▶ 채널 구독하기: {SUBSCRIBE_URL}")
        parts.append("\n".join(links))
        parts.append(_hashtags(ep, old, short))
        r["설명"] = "\n\n".join(parts)
        extra = [t.strip() for t in r["태그"].split(",") if t.strip() and t.strip() not in ep.get("tags", [])]
        r["태그"] = ",".join(build_tags(ep, extra_first=extra))
        r["_seo_done"] = True
    return rows


def full_description(desc, footer, header=""):
    """업로더(youtube_uploader.build_request)와 같은 방식으로 최종 설명 만들기"""
    from youtube_uploader import with_header
    desc = desc.replace("\\n", "\n")
    if footer.strip():
        desc = (desc + "\n" + footer).strip()
    return with_header(desc, header)[:4900]


def sync_metadata(yt, rows, existing, footer, common_tags, limit=META_UPDATES_PER_RUN, dry=False, header=""):
    """이미 올라간 영상의 설명·태그를 새 내용으로 (다를 때만, 하루 limit 건)
    제목·공개 상태·영상은 건드리지 않음"""
    want = {}
    for r in rows:
        vid = existing.get(_ct(r["제목"]))
        if vid:
            tags = [t.strip() for t in r["태그"].split(",") if t.strip()]
            for t in common_tags:
                if t not in tags:
                    tags.append(t)
            while tags and sum(len(t) + 2 for t in tags) > 500:
                tags.pop()
            want[vid] = (full_description(r["설명"], footer, header), tags, r["제목"])
    done, ids = [], list(want)
    for n in range(0, len(ids), 50):
        if len(done) >= limit:
            break
        res = yt.videos().list(part="snippet", id=",".join(ids[n:n + 50])).execute()
        for v in res.get("items", []):
            if len(done) >= limit:
                break
            sn = v["snippet"]
            desc, tags, title = want[v["id"]]
            # 실사형 표시 태그(스마트21실사…)는 지금 영상에 붙은 그대로 유지 (교체 판단이 바뀌지 않게)
            mark = [t for t in sn.get("tags", []) if t.startswith(MARK_PREFIXES)]
            tags = mark + [t for t in tags if not t.startswith(MARK_PREFIXES)]
            while tags and sum(len(t) + 2 for t in tags) > 500:
                tags.pop()
            if sn.get("description", "").strip() == desc.strip() and sn.get("tags", []) == tags:
                continue
            body = {"id": v["id"], "snippet": {"title": sn["title"], "categoryId": sn.get("categoryId", "28"),
                                               "description": desc, "tags": tags}}
            for k in ("defaultLanguage", "defaultAudioLanguage"):
                if sn.get(k):
                    body["snippet"][k] = sn[k]
            if not dry:
                try:
                    yt.videos().update(part="snippet", body=body).execute()
                except Exception as e:          # 한도 초과 등 → 내일 이어서
                    done.append(f"  - (중단: {str(e)[:80]}) 남은 영상은 다음 실행에서 이어서")
                    return done
            done.append(f"  - 설명·태그 갱신  {title}")
    return done


def ensure_header_all(yt, header, limit=HEADER_UPDATES_PER_RUN, dry=False):
    """채널의 모든 영상 설명 맨 위에 header(홈페이지 링크) 넣기 — 이미 맨 위에 있으면 건너뜀
    제목·태그·카테고리·공개 상태는 그대로. 한도 초과 등으로 멈추면 다음 실행에서 이어서"""
    from youtube_uploader import with_header
    if not str(header).strip():
        return []
    ch = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, token = [], None
    while True:
        r = yt.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=50, pageToken=token).execute()
        ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]
        token = r.get("nextPageToken")
        if not token:
            break
    done, left = [], 0
    for n in range(0, len(ids), 50):
        res = yt.videos().list(part="snippet", id=",".join(ids[n:n + 50])).execute()
        for v in res.get("items", []):
            sn = v["snippet"]
            old = sn.get("description", "")
            new = with_header(old, header)
            if new.strip() == old.strip():
                continue
            if len(new.encode("utf-8")) > 5000:
                done.append(f"  - (건너뜀: 설명이 5000바이트 초과) {sn['title']}")
                continue
            if len(done) >= limit:
                left += 1
                continue
            body = {"id": v["id"], "snippet": {"title": sn["title"], "categoryId": sn.get("categoryId", "28"),
                                               "description": new}}
            for k in ("tags", "defaultLanguage", "defaultAudioLanguage"):
                if sn.get(k):
                    body["snippet"][k] = sn[k]
            if not dry:
                try:
                    yt.videos().update(part="snippet", body=body).execute()
                except Exception as e:          # 한도 초과 등 → 다음 실행에서 이어서
                    done.append(f"  - (중단: {str(e)[:80]}) 남은 영상은 다음 실행에서 이어서")
                    return done
            done.append(f"  - 홈페이지 링크 추가  {sn['title']}")
    if left:
        done.append(f"  - 남은 {left}건은 다음 실행에서 이어서")
    return done
