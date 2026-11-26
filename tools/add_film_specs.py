# -*- coding: utf-8 -*-
"""
episodes/*.json 에 실사형 구성("film")을 넣는 스크립트 (한 번 실행용, 다시 실행하면 덮어씀)
  python tools/add_film_specs.py
자막 문구는 각 편 json 의 기존 내용(홈페이지 근거)에서만 가져옴. 실사 소재가 맞지 않는 편(투명·플렉시블·커스텀 LED, 생활 팁)은 넣지 않음 → 기존 방식으로 제작
"""
import json
import os

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "episodes")
NOTE = "※ 일반 사양이며 최종 사양은 사양서 기준"


def cap(kicker, text, chips=None):
    c = {"text": text}
    if kicker:
        c["kicker"] = kicker
    if chips:
        c["chips"] = chips
    return c


def C(clip, dur, c=None, fade=False, **kw):
    s = {"clip": clip, "dur": dur, **kw}
    if fade:
        s["in"] = "fade"
    if c:
        s["cap"] = c
    return s


def P(photo, dur, c=None, fade=False, zoom=(1.0, 1.1), fr=(0.5, 0.5), to=(0.5, 0.5), **kw):
    s = {"photo": photo, "dur": dur, "zoom": list(zoom), "from": list(fr), "to": list(to), **kw}
    if fade:
        s["in"] = "fade"
    if c:
        s["cap"] = c
    return s


FILMS = {
    "06_procurement": dict(
        end_sub="나라장터 · 학교장터 공공구매", thumb_photo="p_outh.webp", thumb_focus=[0.6, 0.5],
        shots=[
            C("did_lobby_kiosk", 4.0, cap("공공구매", "공공기관 · 학교 담당자분들께"), fade=True),
            P("pano_slobby.webp", 3.6, cap("", "나라장터 · 학교장터에서\n바로 구매하실 수 있습니다"), zoom=(1.0, 1.12)),
            P("p_dbig.webp", 3.4, cap("나라장터", "조달청 다수공급자계약(MAS)", ["종합쇼핑몰 주문", "공공기관 · 지자체"]), zoom=(1.12, 1.0)),
            P("p_outh.webp", 3.4, cap("학교장터", "학교장터(S2B) 등록", ["LED 안내전광판", "실내 · 옥외"]), fade=True, fr=(0.45, 0.5), to=(0.6, 0.45)),
            C("design_3d_cad", 2.8, cap("맞춤 계약", "규격품에 없는 맞춤 제작은\n제안 · 협의 후 계약")),
            P("pano_archive.webp", 3.6, cap("서류 지원", "규격서부터 준공 서류까지 준비합니다", ["규격서 · 견적서", "시험성적서 · 인증서", "준공 서류"]), fade=True, zoom=(1.0, 1.15)),
            C("factory_led_module", 4.0, cap("등록 현황", "2025.03  조달청 MAS 등록\n2026.06  학교장터 LED 안내전광판 등록")),
            P("p_smd.webp", 3.6, cap("", "기관 구매 절차에 맞춰 진행합니다"), fade=True, zoom=(1.0, 1.1)),
        ]),
    "07_outdoor_led": dict(
        end_sub="옥외 LED전광판", end_note=NOTE, thumb_photo="p_outc.webp", thumb_focus=[0.6, 0.5],
        shots=[
            C("led_outdoor_city", 3.2, cap("옥외 LED전광판", "한낮의 햇빛 아래서도,\n비 오는 밤에도 선명하게"), fade=True),
            P("p_outc.webp", 3.6, cap("", "옥외는 밝기와 방수가 핵심입니다", ["최대 12,000nit", "IP65 방수 · 방진"]), zoom=(1.0, 1.12), fr=(0.5, 0.5), to=(0.6, 0.45)),
            C("led_wave_building", 4.0, cap("SPEC", "P2.5 ~ P10 피치 라인업")),
            P("p_outh.webp", 3.4, cap("IP65", "먼지가 들어가지 않고\n물 분사에 견디는 등급"), fade=True, zoom=(1.12, 1.0)),
            C("factory_glove_module", 2.6, cap("CABINET", "스틸 960×960 · 옥상 · 외벽 대형 고정", ["P5 ~ P10", "후면 서비스"])),
            C("led_media_hall", 2.8, cap("CABINET", "알루미늄 500 · 가벼워 행사 · 임대용", ["P2.6 ~ P4.81", "퀵락 체결"])),
            P("p_pout.webp", 3.4, cap("옥외 포스터", "매장 입구 · 광장", ["P4 ~ P8", "양면", "IP65"]), fade=True, zoom=(1.0, 1.12)),
            C("design_3d_cad", 2.8, cap("NOTE", "하중 · 전원 · 설치 위치를\n먼저 확인하고 규격을 정합니다")),
        ]),
    "08_cms": dict(
        end_sub="자체 개발 CMS · 폐쇄망 CMS-LITE", thumb_photo="p_in.webp", thumb_focus=[0.6, 0.5],
        shots=[
            C("cms_control_room", 3.4, cap("CMS", "여러 곳의 화면을\n한 곳에서 바꿉니다"), fade=True),
            P("p_in.webp", 3.6, cap("", "사무실 PC에서\n화면 내용을 한 번에 바꾸는 프로그램"), zoom=(1.0, 1.12)),
            C("design_3d_cad", 2.8, cap("자체 개발", "스마트21이 직접 개발한 송출 프로그램", ["기능 · 화면 · 권한 맞춤 개발"])),
            P("p_dw00.webp", 3.4, cap("FEATURES", "재난센서 · 방송 · 공공데이터 연동"), fade=True, zoom=(1.12, 1.0)),
            P("p_kdl.webp", 3.4, cap("FEATURES", "원격제어 · 유튜브 · 실시간 방송 송출")),
            P("p_ns01k.webp", 3.4, cap("폐쇄망", "인터넷이 없는 내부망 기관은 CMS-LITE", ["본사-지점 권한 관리"]), fade=True),
            C("did_airport_kiosk", 3.0, cap("USE CASE", "지자체 · 학교 · 프랜차이즈", ["읍면동 통합 관리", "교육청 일괄 공지", "전국 지점 메뉴 변경"])),
            P("p_dbig.webp", 3.4, cap("재난 · 안전", "재난센서 · 방송 연동 시\n긴급 화면 자동 전환"), fade=True, zoom=(1.0, 1.12)),
        ]),
    "09_esl_office": dict(
        end_sub="전자명패 · 도어사인 · 전자 사원증", end_extra="ESL 전문관  esl.smart21m.co.kr",
        thumb_photo="p_ename.webp", thumb_focus=[0.62, 0.55],
        shots=[
            P("p_ename.webp", 4.0, cap("ESL · 전자명패", "명패와 표찰을\n종이 대신 전자종이로"), fade=True, zoom=(1.0, 1.12), to=(0.55, 0.52)),
            P("p_edoor.webp", 3.4, cap("OFFICE", "회의실 도어사인", ["예약 일정과 맞춰 갱신"]), zoom=(1.12, 1.0)),
            P("p_ebadge.webp", 3.2, cap("OFFICE", "자율좌석 · 부서 명패 · 전자 사원증"), fade=True),
            P("p_egw.webp", 3.6, cap("", "인사이동 · 회의실 예약이 바뀌면\n표시도 함께 바뀝니다"), zoom=(1.0, 1.14)),
            P("pano_slobby.webp", 3.4, cap("기관 · 학교", "교실 · 민원창구 · 회의실 표찰"), fade=True),
            C("esl_laptop_update", 3.8, cap("", "표찰을 다시 인쇄하지 않아도 됩니다")),
            P("p_dw00w.webp", 3.4, cap("NOTE", "연동 범위는\n고객 시스템 확인 후 결정합니다", ["배선 공사 없이 설치"]), fade=True),
        ]),
    "10_led_poster": dict(
        end_sub="LED 포스터 · 실내 · 옥외 · 스탠드 · 폴더블", end_note=NOTE, thumb_photo="p_pout.webp", thumb_focus=[0.4, 0.5],
        shots=[
            P("p_pin.webp", 3.6, cap("LED 포스터", "종이 포스터 대신\n움직이는 LED 포스터"), fade=True, zoom=(1.0, 1.12)),
            P("p_gob.webp", 3.4, cap("", "매장 입구 · 쇼윈도 · 로비 · 전시 부스"), zoom=(1.12, 1.0)),
            P("p_sd01.webp", 3.4, cap("스탠드형", "640×1920mm · 단면 · 양면"), fade=True),
            P("p_sd01w.webp", 3.0, cap("실내 포스터", "초슬림 · 접이식", ["P1.25 ~ P3.076"]), fr=(0.45, 0.5), to=(0.55, 0.5)),
            C("led_lobby_wall", 2.6, cap("연결", "여러 대를 이어\n하나의 와이드 화면으로")),
            P("p_lsk.webp", 3.4, cap("", "한 영상을 나눠 동기 재생,\n행사 후 다시 분리"), fade=True),
            P("p_pout.webp", 3.4, cap("옥외 포스터", "양면 · IP65 · P4 ~ P8"), zoom=(1.0, 1.12)),
            P("p_sd01.webp", 3.2, cap("NOTE", "USB · Wi-Fi · LAN · 원격 관리", ["모델별 상이"]), fade=True, zoom=(1.15, 1.05)),
        ]),
    "11_school": dict(
        end_sub="학교장터(S2B) 등록 제품", thumb_photo="p_outh.webp", thumb_focus=[0.55, 0.5],
        shots=[
            P("p_outh.webp", 3.8, cap("학교 · 교육", "정문부터 강당까지,\n학교에 필요한 화면"), fade=True, zoom=(1.0, 1.12)),
            C("led_auditorium", 3.6, cap("강당 · 체육관", "대형 벽면 SMD LED", ["램프 단위 수리"])),
            P("p_dw00.webp", 3.4, cap("복도 · 로비", "GOB LED · DID", ["충격에 강한 표면"]), fade=True),
            P("p_edoor.webp", 3.2, cap("교실 · 교무실", "ESL 표찰", ["학사 일정 반영"]), zoom=(1.1, 1.0)),
            C("cms_control_room", 3.0, cap("CMS", "공지와 학사일정을 원격으로", ["학교별 공지", "교육청 일괄 공지"])),
            P("p_dbigw.webp", 3.4, cap("", "재난 · 방송 연동 시\n긴급 화면 전환"), fade=True),
            P("pano_archive.webp", 3.2, cap("학교장터", "학교장터에서 바로 구매", ["규격서 · 준공 서류 준비"]), zoom=(1.0, 1.15)),
        ]),
    "12_onestop": dict(
        end_sub="기획 · 설계 · 생산 · 시공 · 운영", thumb_photo="s_fac.webp", thumb_focus=[0.6, 0.5],
        shots=[
            C("factory_led_module", 4.4, cap("원스톱", "상담부터 운영까지,\n책임이 나뉘지 않습니다"), fade=True),
            C("design_3d_cad", 2.8, cap("설계 · 견적", "3D 시뮬레이션으로 설계합니다")),
            C("factory_assembly", 3.6, cap("생산 · 검사", "광주 · 시흥 자체 공장")),
            C("factory_glove_module", 2.6, cap("", "입고 검사 · 조립 · 색 보정")),
            P("s_fac.webp", 3.6, cap("", "장시간 에이징 후 출하 검사", ["에이징 = 출하 전 장시간 켜 두고 확인"]), fade=True, zoom=(1.0, 1.12)),
            C("led_wave_lobby", 3.6, cap("시공", "정보통신공사 면허로 직접 시공")),
            C("cms_control_room", 3.0, cap("운영", "자체 CMS · 원격 점검 · A/S")),
            C("led_galaxy_concert", 4.0, cap("SINCE 2010", "디지털 사이니지를 직접 개발해 왔습니다", ["벤처기업 인증", "ISO 9001 · 14001", "기업부설연구소"]), fade=True),
        ]),
    "13_indoor_cabinet": dict(
        end_sub="실내 LED전광판 캐비닛", end_note=NOTE, thumb_photo="p_gob.webp", thumb_focus=[0.6, 0.5],
        shots=[
            C("led_lobby_wall", 2.6, cap("실내 LED전광판", "캐비닛부터 고르세요"), fade=True),
            C("factory_glove_module", 2.6, cap("", "캐비닛 = LED 모듈을 담은 틀\n이어 붙여 화면 크기를 만듭니다")),
            C("led_auditorium", 3.6, cap("640×480", "벽 크기에 맞춰 이어 붙이는 기본형", ["P1.25 ~ P4", "회의실 · 강당 · 로비"])),
            P("p_gob.webp", 3.4, cap("640×640", "1:1 정사각 · 가로 · 세로 · 큐브형 벽", ["전시장 · 호텔 로비"]), fade=True, zoom=(1.0, 1.12)),
            P("p_in.webp", 3.6, cap("640×360", "16:9 비율 그대로 · 앞에서 부품 교체", ["관제실 · 방송 · 회의실"]), zoom=(1.12, 1.0)),
            C("cms_control_room", 3.0, cap("4K", "P2.5 캐비닛 15×15 = 4K")),
            C("design_3d_cad", 2.8, cap("NOTE", "현장 실측 후\n캐비닛 수량과 해상도를 정합니다")),
        ]),
    "15_golf_esl": dict(
        end_sub="골프장 ESL · 카트 태그 · 락커 명패", end_extra="ESL 전문관  esl.smart21m.co.kr",
        thumb_photo="pano_cart.webp", thumb_focus=[0.6, 0.5],
        shots=[
            P("pano_cart.webp", 3.8, cap("골프장 ESL", "카트 태그와 락커 명패,\n예약 정보로 자동 표시"), fade=True, zoom=(1.08, 1.08), fr=(0.42, 0.5), to=(0.58, 0.5)),
            P("pano_assem.webp", 3.6, cap("카트", "동반자 이름 태그"), zoom=(1.0, 1.12)),
            P("p_ename.webp", 3.2, cap("락커", "락커 명패"), fade=True, zoom=(1.12, 1.0)),
            P("p_eprice.webp", 3.2, cap("프로숍", "가격표"), zoom=(1.0, 1.12)),
            C("esl_laptop_update", 3.6, cap("", "같은 관리 프로그램으로 운영")),
            P("pano_cart.webp", 3.4, cap("", "배선 공사 없이 설치", ["예약 시스템 연동은 고객 시스템 확인 후 결정"]), fade=True, zoom=(1.0, 1.15), fr=(0.5, 0.5), to=(0.5, 0.4)),
        ]),
    "17_public_office": dict(
        end_sub="LED전광판 · DID · 안내 키오스크 · CMS-LITE", thumb_photo="p_dstand.webp", thumb_focus=[0.6, 0.5],
        shots=[
            C("did_lobby_kiosk", 4.0, cap("공공기관", "민원실부터 홍보관까지,\n기관 안내를 화면으로"), fade=True),
            P("p_dstand.webp", 3.4, cap("민원실", "민원 대기 안내 DID"), zoom=(1.0, 1.12)),
            C("led_wave_lobby", 3.6, cap("로비 · 홍보관", "정책 홍보 LED전광판")),
            P("p_kns03.webp", 3.4, cap("안내", "안내 키오스크 · 길찾기"), fade=True, zoom=(1.12, 1.0)),
            P("p_dbig.webp", 3.4, cap("운영", "재난 · 비상 안내 화면")),
            C("cms_control_room", 3.0, cap("CMS-LITE", "내부망 기관은 폐쇄망 전용 CMS-LITE")),
            P("pano_archive.webp", 3.2, cap("나라장터", "나라장터 등록 제품으로\n구매 절차가 간단합니다"), fade=True, zoom=(1.0, 1.15)),
        ]),
    "18_hotel_esl": dict(
        end_sub="호텔 · 웨딩 · 문화시설 ESL", end_extra="ESL 전문관  esl.smart21m.co.kr",
        thumb_photo="pano_banquet.webp", thumb_focus=[0.6, 0.6],
        shots=[
            P("pano_banquet.webp", 4.0, cap("호텔 · 문화", "연회 일정과 뷔페 메뉴,\n다국어로 바로 바꿉니다"), fade=True, zoom=(1.0, 1.1)),
            P("pano_banquet.webp", 3.4, cap("연회장", "연회 · 예식 일정 안내"), zoom=(1.25, 1.15), fr=(0.5, 0.75), to=(0.45, 0.7)),
            P("p_eprice.webp", 3.4, cap("레스토랑", "뷔페 메뉴 표찰"), fade=True, zoom=(1.0, 1.12)),
            C("esl_laptop_update", 3.6, cap("다국어", "외국인 손님도 바로 읽을 수 있게", ["다국어 자동 전환"])),
            C("esl_fruit_tags", 3.4, cap("", "종이 대신 전자종이로 표시합니다")),
            P("p_edoor.webp", 3.2, cap("", "인쇄 · 교체 작업을 줄입니다"), fade=True),
        ]),
    "19_control_room": dict(
        end_sub="관제실 LED전광판", end_note=NOTE, thumb_photo="p_in.webp", thumb_focus=[0.5, 0.5],
        shots=[
            C("cms_control_room", 3.6, cap("관제실", "관제실 LED전광판,\n세 가지만 보세요"), fade=True),
            P("p_in.webp", 3.6, cap("", "가까이서, 오래,\n잘리지 않게 보는 화면"), zoom=(1.0, 1.12)),
            C("factory_glove_module", 2.6, cap("01 · COB", "COB 미세 피치", ["근거리 초고화질", "깊은 검정"])),
            C("led_auditorium", 3.4, cap("02 · 16:9", "16:9 캐비닛 640×360", ["영상 비율 그대로", "4K 구성"])),
            C("factory_worker", 3.0, cap("03 · 프론트 서비스", "벽에 붙여 설치 · 앞에서 교체")),
            C("led_lobby_wall", 2.6, cap("4K", "P2.5 캐비닛 15×15 = 4K 해상도")),
            C("design_3d_cad", 2.8, cap("NOTE", "입력 신호와 화면 분할까지\n함께 설계합니다")),
        ]),
    "20_event_led": dict(
        end_sub="행사 · 무대 LED", end_note=NOTE, thumb_photo="pano_banquet.webp", thumb_focus=[0.5, 0.4],
        shots=[
            C("led_galaxy_concert", 4.2, cap("행사 · 무대", "빨리 세우고,\n빨리 걷는 행사용 LED"), fade=True),
            P("pano_banquet.webp", 3.4, cap("", "가볍고 설치가 빨라야 합니다"), zoom=(1.0, 1.12), to=(0.5, 0.4)),
            C("factory_glove_module", 2.6, cap("알루미늄 캐비닛", "500×500 · 500×1000", ["퀵락 체결", "곡면 연결", "IP65 · P2.6 ~ P4.81"])),
            C("led_media_hall", 2.8, cap("", "스틸보다 가벼워\n행사용으로 많이 씁니다")),
            P("p_smd.webp", 3.4, cap("행잉 배너", "천장에 거는 14mm 초슬림 화면", ["약 12kg/㎡", "와이어로 원하는 높이에"]), fade=True, zoom=(1.12, 1.0)),
            C("led_auditorium", 3.4, cap("NOTE", "행사 장소와 일정을 알려주시면\n구성을 제안드립니다")),
        ]),
    "21_quote_ready": dict(
        end_sub="LED전광판 견적 상담", thumb_photo="pano_slobby.webp", thumb_focus=[0.6, 0.5],
        shots=[
            C("led_wave_lobby", 3.8, cap("견적 안내", "설치 공간과 원하는 크기만\n알려주세요"), fade=True),
            P("pano_slobby.webp", 3.4, cap("01", "설치할 곳 사진"), zoom=(1.0, 1.12)),
            C("design_3d_cad", 2.8, cap("02", "원하는 화면 크기 (가로 × 세로)")),
            C("led_outdoor_city", 2.8, cap("03", "실내 / 옥외")),
            C("led_auditorium", 3.4, cap("04", "보는 거리 (시청 거리)")),
            P("p_gob.webp", 3.2, cap("05", "용도와 보여줄 내용"), fade=True, zoom=(1.12, 1.0)),
            P("p_egw.webp", 3.6, cap("TIP", "도면 · 사이즈 계산기 결과를\n함께 보내주세요", ["DWG · DXF · PDF", "est.smart21m.co.kr"]), zoom=(1.0, 1.12)),
        ]),
    "23_office_building": dict(
        end_sub="LED전광판 · DID · ESL · CMS", thumb_photo="p_dw00.webp", thumb_focus=[0.6, 0.5],
        shots=[
            C("did_lobby_kiosk", 4.0, cap("기업 사옥", "로비부터 회의실까지,\n사옥의 모든 화면"), fade=True),
            C("led_wave_lobby", 3.6, cap("로비", "LED전광판 · DID", ["환영 인사 · 홍보"])),
            P("p_dw00.webp", 3.4, cap("층별", "층별 DID · 사내 공지"), fade=True, zoom=(1.0, 1.12)),
            P("p_edoor.webp", 3.2, cap("회의실", "ESL 도어사인 · 예약 일정 연동"), zoom=(1.12, 1.0)),
            P("p_ename.webp", 3.2, cap("사무실", "자율좌석 · 좌석 명패"), fade=True),
            C("cms_control_room", 3.0, cap("CMS", "여러 층과 지점의 화면을\n한 곳에서 관리", ["본사-지점 권한", "가로 · 세로 화면", "실시간 원격제어"])),
        ]),
    "24_as_service": dict(
        end_sub="A/S 온라인 접수 · 원격 점검", end_extra="A/S 접수  as.smart21m.co.kr", thumb_photo="s_fac.webp", thumb_focus=[0.55, 0.5],
        shots=[
            C("led_wave_building", 4.2, cap("A/S · 유지보수", "설치한 날부터\n운영이 시작됩니다"), fade=True),
            C("design_3d_cad", 2.8, cap("A/S 접수", "홈페이지에서 고장 증상만 선택하면 접수", ["as.smart21m.co.kr"])),
            C("cms_control_room", 3.0, cap("원격", "원격 점검 · 자체 CMS 원격 관리")),
            P("pano_slobby.webp", 3.2, cap("교육", "운영 교육"), fade=True, zoom=(1.0, 1.12)),
            C("factory_assembly", 3.6, cap("자체 공장", "광주 · 시흥")),
            C("led_wave_lobby", 3.6, cap("직접 시공", "정보통신공사 면허")),
            C("factory_worker", 2.8, cap("", "만든 회사가\n직접 시공하고 관리합니다")),
        ]),
}

if __name__ == "__main__":
    for key, film in FILMS.items():
        path = os.path.join(BASE, key + ".json")
        with open(path, encoding="utf-8") as f:
            ep = json.load(f)
        ep["film"] = film
        with open(path, "w", encoding="utf-8") as f:
            json.dump(ep, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print("film 추가:", key, f"{len(film['shots'])}장면")
