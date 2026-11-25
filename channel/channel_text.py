# -*- coding: utf-8 -*-
"""채널 메인 화면 문구 모음  ← 문구는 여기만 바꾸면 됨
근거: smart21m.co.kr / smart21led.com 공개 내용"""

# ── 채널 소개 (1,000자 이내) ─────────────────────────────
CHANNEL_DESC = """▶ 제품 상담·견적: https://est.smart21m.co.kr
☎ 1899-2021 (평일 10:00~17:00)

스마트21(SMART21)은 LED전광판 · DID(디지털 사이니지) · 키오스크 · ESL(전자가격표시기) · 비디오월을 설계부터 생산 · 시공 · 운영까지 한 번에 맡는 디지털 사이니지 토털 솔루션 기업입니다.

이 채널에서는
· 설치 공간에 맞는 LED전광판 고르는 법 (피치 · COB/GOB/SMD)
· 로비 · 관공서 · 학교 · 매장의 DID와 키오스크 적용 사례
· ESL 전자가격표시기 · 전자명패 활용법
· 조달청 · 학교장터 구매 안내
를 짧고 쉽게 소개합니다.

■ 스마트21
· 2010년 법인 설립
· 광주 본사·1공장 · 시흥 2공장 · 서울지사
· 실내 · 옥외 LED 피치 라인업 P0.93~P10
· 자체 CMS 소프트웨어, 정보통신공사 직접 시공 · A/S
· 조달청 다수공급자계약(MAS) · 학교장터(S2B) 등록

■ 상담 안내
· 전화 1899-2021 (평일 10:00~17:00)
· 제품상담 https://est.smart21m.co.kr
· A/S 접수 https://as.smart21m.co.kr
· 홈페이지 https://smart21m.co.kr
· LED 전문관 https://led.smart21m.co.kr · https://smart21led.com"""

# ── 채널 키워드 (띄어쓰기 있는 말은 큰따옴표) ─────────────────
CHANNEL_KEYWORDS = ('스마트21 SMART21 LED전광판 "LED전광판 제작" "LED전광판 시공" 옥외전광판 실내전광판 '
                    'DID "디지털 사이니지" 키오스크 ESL 전자가격표시기 전자명패 비디오월 멀티비전 LED포스터 '
                    '학교전광판 강당전광판 조달청MAS 학교장터 광주LED전광판')

# ── 예고편(채널 첫 화면 자동재생 영상) ──────────────────────
TRAILER_TITLE = "스마트21 기업 소개 30초 | LED전광판·DID·키오스크·ESL 디지털 사이니지 토털 솔루션"
TRAILER_FALLBACK_ID = "T_pdGTPJBfI"   # 새 영상 업로드가 안 되면 첫 홍보영상을 예고편으로
TRAILER_DESC = """공간에 가치를 더하는 디지털 사이니지, 스마트21(SMART21) 기업 소개 영상입니다.
설계 · 디자인 · 생산 · 설치까지 LED전광판 · DID · 키오스크 · ESL을 한 번에 책임집니다.

▶ 상담 전화 1899-2021 (평일 10:00~17:00)
▶ 제품상담 https://est.smart21m.co.kr
▶ A/S 접수 https://as.smart21m.co.kr
▶ 홈페이지 https://smart21m.co.kr · https://led.smart21m.co.kr · https://smart21led.com

#스마트21 #디지털사이니지 #LED전광판"""
TRAILER_TAGS = ["스마트21", "SMART21", "디지털사이니지", "LED전광판", "DID", "키오스크", "ESL",
                "전자가격표시기", "비디오월", "기업소개"]

# ── 재생목록 설명 (재생목록 이름 일부만 맞아도 찾음) ─────────────
PLAYLIST_DESC = {
    "회사·제품 소개": "스마트21(SMART21) 회사 · 제품 소개 영상 모음. LED전광판 · DID · 키오스크 · ESL을 설계부터 생산 · 시공 · 운영까지. 상담 1899-2021",
    "LED전광판": "실내 · 옥외 LED전광판 영상 모음. 피치(P값) 고르는 법, COB · GOB · SMD 비교, 강당 · 로비 · 외벽 설치 사례. 상담 1899-2021",
    "DID": "DID · 디지털 사이니지 영상 모음. 스탠드 · 벽부 · 양면 · 옥외형 DID와 CMS 원격 송출, 로비 · 관공서 · 매장 안내. 상담 1899-2021",
    "키오스크": "키오스크 영상 모음. 주문 · 결제 · 안내 · 길찾기 키오스크, 함체 설계부터 화면 프로그램까지. 상담 1899-2021",
    "ESL": "ESL 전자가격표시기 · 전자명패 영상 모음. 마트 · 편의점 · 약국 · 오피스 · 호텔 적용 방법. 상담 1899-2021",
    "시공 사례": "스마트21 LED전광판 · DID · 키오스크 · ESL 설치 · 시공 사례 모음. 상담 1899-2021",
}

# ── 홈 탭 섹션 순서 (위에서부터) ───────────────────────────
SECTIONS = [
    {"type": "recentUploads"},                       # 최신 영상
    {"type": "singlePlaylist", "playlist": "회사·제품 소개"},
    {"type": "singlePlaylist", "playlist": "LED전광판"},
    {"type": "singlePlaylist", "playlist": "DID"},
    {"type": "singlePlaylist", "playlist": "키오스크"},
    {"type": "singlePlaylist", "playlist": "ESL"},
    {"type": "singlePlaylist", "playlist": "시공 사례"},
    {"type": "popularUploads"},                      # 인기 영상
]
