# 스마트21 유튜브 자동 제작·업로드 (클라우드)

PC가 꺼져 있어도 GitHub 서버가 **매일 18:30(한국시간)** 에 아래를 자동으로 합니다.

1. `episodes/*.json` 중 예약시간이 남았고 채널에 아직 없는 영상을 고름 (같은 제목이 채널에 있으면 건너뜀 → 중복 없음)
2. 그 편만 본편·쇼츠·썸네일 제작 (`make_video.py`)
3. 예약 공개로 업로드, 재생목록 추가, `upload_result.csv` 에 기록 (하루 최대 6건)

## 새 영상 추가
`episodes/` 폴더에 json 1개(=1편)를 넣으면 끝. 다음 18:30 실행 때 자동 제작·업로드됩니다.

## 비밀값 (Settings → Secrets and variables → Actions)
| 이름 | 내용 |
|---|---|
| `YT_TOKEN` | 유튜브 로그인 정보(token.json 내용, 프로덕션 게시 후 발급 — 만료 없음). 외부 공유 금지 |

## 바로 실행 / 확인
Actions 탭 → **유튜브 매일 자동 업로드** → Run workflow. "가상 실행"을 체크하면 업로드 없이 무엇을 올릴지만 보여줍니다.
실패하면 GitHub가 계정 이메일로 알림을 보냅니다.

## 설정 바꾸는 곳
- 실행 시각: `.github/workflows/daily-upload.yml` 의 `cron` (UTC 기준, 한국시간 −9시간)
- 하루 업로드 건수·여유 시간: `cloud_daily.py` 위쪽 설정
- 재생목록 ID·배경음악·연락처: `make_video.py` 위쪽 설정
- 설명 하단 회사 정보·공통 태그: `config.py`

## 하루 1편 공개 모드 (2026-11-25~)
`cloud_daily.py` 의 `DAILY_MODE = True` 이면 본편·쇼츠를 원래 순서대로 **매일 19:00 1편씩** 공개합니다.
이미 예약 업로드된 영상의 공개시각도 자동으로 이 일정에 맞춰 바꿉니다. 원래 월·수·금 일정으로 돌리려면 `False` 로.

## 실사형 영상 (2026-11-25~)
`episodes/*.json` 에 `"film"` 항목이 있는 편은 슬라이드 대신 **실사형**(`make_film.py`)으로 만듭니다.
- 소재: `assets/clips` (회사 4K 홍보영상에서 글자 없는 장면만 잘라낸 클립 23개, 목록은 `assets/clips/clip_list.py`), `assets/photos` (홈페이지 제품 사진)
- 사진 카메라 무빙 · 영화 톤 색보정 · 하단 작은 자막 · 실제 로고 엔딩 · 자체 작곡 음악(`film_music.py`)
- 쇼츠는 위 제목 · 가운데 실사 · 아래 자막의 세로 화면
- 구성 수정: `tools/add_film_specs.py` 에서 장면·자막을 고치고 `python tools/add_film_specs.py` 실행
- `"film"` 이 없는 편(투명·플렉시블·커스텀 LED, 생활 팁)은 기존 방식 그대로
- 직접 확인: `python make_film.py episodes/07_outdoor_led.json` (`--short` 를 붙이면 쇼츠)

## 내용 개정 교체 (2026-12-15~)
이미 예약 업로드된 편의 **영상 내용**을 고쳐야 하면 json 에 `"rev": 2` (다음엔 3…) 를 적으면 됩니다.
다음 실행 때 공개 전 예약 영상만 새로 만들어 올리고, 옛 영상은 비공개로 돌립니다(삭제 안 함).
제목을 바꾼 경우 `"old_titles": ["예전 본편 제목", "예전 쇼츠 제목"]` 을 함께 적습니다.
설명란·태그만 고친 경우는 `rev` 없이 json 만 고치면 매일 실행 때 자동 반영됩니다(하루 20건).
- 2026-12-15 전문성 개정: `tools/expert_revision_20261215.py`, 2월분 새 편: `tools/new_episodes_202702.py`
- `tools/add_film_specs.py` 는 11/26 한 번 실행용입니다. 지금 다시 실행하면 개정 내용을 덮어쓰니 실행하지 마세요.
