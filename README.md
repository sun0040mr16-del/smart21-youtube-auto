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
| `YT_CLIENT_SECRET` | PC의 `client_secret.json` 파일 내용 전체 |
| `YT_TOKEN` | PC의 `token.json` 파일 내용 전체 (로그인 정보 — 외부 공유 금지) |

## 바로 실행 / 확인
Actions 탭 → **유튜브 매일 자동 업로드** → Run workflow. "가상 실행"을 체크하면 업로드 없이 무엇을 올릴지만 보여줍니다.
실패하면 GitHub가 계정 이메일로 알림을 보냅니다.

## 설정 바꾸는 곳
- 실행 시각: `.github/workflows/daily-upload.yml` 의 `cron` (UTC 기준, 한국시간 −9시간)
- 하루 업로드 건수·여유 시간: `cloud_daily.py` 위쪽 설정
- 재생목록 ID·배경음악·연락처: `make_video.py` 위쪽 설정
- 설명 하단 회사 정보·공통 태그: `config.py`
