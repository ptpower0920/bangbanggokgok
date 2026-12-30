#!/usr/bin/env python3
"""
한국관광 방방곡곡 라이트 — 헤드리스 Chromium 검수 스크립트
============================================================
- 기본: 라이브 URL https://ptpower0920.github.io/bangbanggokgok/lite/ 를 검증하고
  verification/lite-regions-mobile.png · lite-regions-desktop.png (첫 화면 17개 지역 카드)와
  lite-live-detail.png · lite-live-sido.png · lite-live-rank.png · lite-live-me.png · lite-live-info.png 를 저장한다.
- --local: docs/ 를 임시 HTTP 서버로 띄워 /lite/ 경로를 먼저 검증한다(스크린샷은 lite-local-*.png).

실행 예
  LD_LIBRARY_PATH=/workspace/tmp/pwdeps/x/usr/lib/x86_64-linux-gnu python3 scripts/verify_lite.py --local
  LD_LIBRARY_PATH=/workspace/tmp/pwdeps/x/usr/lib/x86_64-linux-gnu python3 scripts/verify_lite.py
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import socketserver
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
OUT = ROOT / "verification"
LIVE = "https://ptpower0920.github.io/bangbanggokgok/lite/"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def start_server():
    Handler = functools.partial(Quiet, directory=str(DOCS))
    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.TCPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", action="store_true")
    args = ap.parse_args()

    checks: list[dict] = []

    def check(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})
        print(("PASS " if ok else "FAIL ") + name + ((" — " + str(detail)[:220]) if detail not in ("", None) else ""))

    base = LIVE
    srv = None
    if args.local:
        srv, port = start_server()
        base = f"http://127.0.0.1:{port}/lite/"
    prefix = "lite-local" if args.local else "lite-live"
    full_url = base.rstrip("/").rsplit("/lite", 1)[0] + "/"
    shot_mobile = OUT / ("lite-local-regions-mobile.png" if args.local else "lite-regions-mobile.png")
    shot_desktop = OUT / ("lite-local-regions-desktop.png" if args.local else "lite-regions-desktop.png")

    errors, failed = [], []

    def wire(page, tag, site_origin):
        page.on("console", lambda m: errors.append(f"{tag} console.{m.type}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"{tag} pageerror: {e}"))
        page.on("requestfailed", lambda r: failed.append(f"{tag} {r.url} :: {r.failure}"))
        page.on("response", lambda r: failed.append(f"{tag} HTTP {r.status} {r.url}") if r.status >= 400 and r.url.startswith(site_origin) else None)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--no-sandbox"])

        # ---------- 모바일 390×844 ----------
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR", timezone_id="Asia/Seoul")
        page = ctx.new_page()
        site_origin = base.split("/lite/")[0]
        wire(page, "mobile", site_origin)
        resp = page.goto(base, wait_until="load")
        page.wait_for_timeout(1500)
        check("라이브 /lite/ HTTP 200", resp is not None and resp.status == 200, resp.status if resp else None)
        check("제목 == 한국관광 방방곡곡 라이트", page.title() == "한국관광 방방곡곡 라이트", page.title())
        h1 = " ".join(page.inner_text("h1").split())
        check("헤더 h1 == 한국관광 방방곡곡 라이트", h1 == "한국관광 방방곡곡 라이트", h1)
        check("Jua 글꼴 로드됨", page.evaluate("document.fonts.check('20px Jua')"))
        check("모바일 가로 넘침 없음", page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0)
        sub = page.inner_text("#natSub")
        check("부제에 100선·지역 대표 명소·291곳", "한국관광 100선" in sub and "지역 대표 명소" in sub and "291" in sub, sub)

        man = page.request.get(base + "manifest.json").json()
        check("manifest 이름·start_url·scope", man.get("name") == "한국관광 방방곡곡 라이트" and man.get("start_url") == "./" and man.get("scope") == "./", man.get("name"))
        for path in ["index.html", "manifest.json", "spots-lite.js", "app.js", "korea-map.js", "lite.css",
                     "icons/icon-192.png", "icons/icon-512.png", "icons/icon-maskable-512.png", "icons/apple-touch-icon.png", "fonts/Jua-Regular.woff2"]:
            r = page.request.get(base + path)
            check(f"리소스 {path} 200", r.status == 200, r.status)

        d = page.evaluate("window.KT_LITE && window.KT_LITE.meta")
        check("데이터 291곳 · 100선 146 · 지역 145", d and d["spots_count"] == 291 and d["tour100_spots"] == 146 and d["region_spots"] == 145 and d["tour100"]["units_matched"] == 100, d and {k: d[k] for k in ("spots_count", "tour100_spots", "region_spots")})
        check("기준 연도 2025~2026 한국관광 100선", d and d["tour100"]["name"] == "2025~2026 한국관광 100선" and d["tour100"]["announced"] == "2025-01-20", d and d["tour100"])

        chips = page.eval_on_selector_all("#natChips .chip", "els => els.map(e => e.innerText.replace(/\\n/g,' ').trim())")
        check("상단 필터 칩 5개", len(chips) == 5, chips)
        check("칩 개수 (전체 291 · 100선 146 · 지역 145 · 미방문 291 · 방문 0)",
              any("전체 291" in c for c in chips) and any("한국관광 100선 146" in c for c in chips) and any("지역 대표 명소 145" in c for c in chips)
              and any("미방문 291" in c for c in chips) and any("방문 완료 0" in c for c in chips), chips)

        # ----- 첫 화면: 관광지 목록 없이 17개 시·도 지역 카드 -----
        check("첫 화면: 지역별 현황 섹션 보임", page.is_visible("#regionSec"))
        check("첫 화면: 관광지 목록 섹션 숨김", not page.is_visible("#spotListSec") and page.locator("#spotList .lcard").count() == 0,
              (page.is_visible("#spotListSec"), page.locator("#spotList .lcard").count()))
        check("첫 화면: 개별 관광지 카드 0개", page.locator(".view.active .lcard").count() == 0, page.locator(".view.active .lcard").count())
        check("첫 화면: 제목 '지역별 현황'", "지역별 현황" in page.inner_text("#regionSec .gridhead") and "17개 시·도" in page.inner_text("#regionSec .gridhead"), page.inner_text("#regionSec .gridhead").replace("\n", " | "))
        check("첫 화면: 시·도 카드 17개", page.locator("#sidoGrid .provcell").count() == 17, page.locator("#sidoGrid .provcell").count())
        cards = page.evaluate("""() => [...document.querySelectorAll('#sidoGrid .provcell')].map(b => ({
            name: (b.querySelector('.pc-name') || {}).textContent || '',
            pct: (b.querySelector('.pc-pct') || {}).textContent || '',
            count: (b.querySelector('.pc-count') || {}).textContent || '',
            barW: ((b.querySelector('.pc-bar i') || {}).style || {}).width || '',
            aria: b.getAttribute('aria-label') || '' }))""")
        check("17개 카드 모두 이름·방문율(%)·방문/전체·진행바",
              len(cards) == 17 and all(c["name"] and c["pct"].endswith("%") and "/" in c["count"] and c["barW"] for c in cards)
              and cards[0]["name"] == "서울" and cards[0]["pct"] == "0.0%" and cards[0]["count"] == "0/30곳",
              (len(cards), cards[0] if cards else None))
        gens = page.evaluate("getComputedStyle(document.getElementById('sidoGrid')).gridTemplateColumns.split(' ').length")
        check("모바일 지역 카드 2열 그리드", gens == 2, gens)
        first_box = page.locator("#sidoGrid .provcell >> nth=0").bounding_box()
        last_box = page.locator("#sidoGrid .provcell >> nth=16").bounding_box()
        check("마지막 홀수 카드(제주)는 두 칸 차지해 자연스럽게 배치", last_box and first_box and last_box["width"] > first_box["width"] * 1.8,
              (first_box and round(first_box["width"]), last_box and round(last_box["width"])))
        check("모바일 지역 카드 스티커 스타일 (Jua·2px 외곽선·하드 그림자)",
              page.evaluate("""() => { const b = document.querySelector('#sidoGrid .provcell'); const n = b.querySelector('.pc-name'); const cs = getComputedStyle(b); const ns = getComputedStyle(n);
                return cs.borderTopWidth === '2px' && parseFloat(cs.boxShadow.split(' ')[2] || '0') >= 0 && cs.boxShadow !== 'none' && /Jua/.test(ns.fontFamily) && ns.fontSize === '18px'; }"""))
        page.screenshot(path=str(shot_mobile))

        # ----- 상단 필터 → 시·도 카드 숫자·진행 바 갱신 -----
        def click_chip(f):
            page.locator(f'#natChips .chip[data-f="{f}"]').click()
            page.wait_for_timeout(350)
        click_chip("tour100")
        check("필터 100선 → 서울 카드 0/21곳 · 0.0%", page.inner_text('#sidoGrid .provcell[data-sido="0"] .pc-count').strip() == "0/21곳"
              and page.inner_text('#sidoGrid .provcell[data-sido="0"] .pc-pct').strip() == "0.0%",
              page.inner_text('#sidoGrid .provcell[data-sido="0"]').replace("\n", " | "))
        check("필터 100선 → 제주 카드 0/6곳", page.inner_text('#sidoGrid .provcell[data-sido="16"] .pc-count').strip() == "0/6곳",
              page.inner_text('#sidoGrid .provcell[data-sido="16"]').replace("\n", " | "))
        check("필터 100선 → 관광지 목록 여전히 없음", not page.is_visible("#spotListSec") and page.locator(".view.active .lcard").count() == 0)
        click_chip("region")
        check("필터 지역 대표 → 서울 카드 0/9곳", page.inner_text('#sidoGrid .provcell[data-sido="0"] .pc-count').strip() == "0/9곳",
              page.inner_text('#sidoGrid .provcell[data-sido="0"]').replace("\n", " | "))
        click_chip("unvisited")
        check("필터 미방문 → 서울 카드 0/30곳", page.inner_text('#sidoGrid .provcell[data-sido="0"] .pc-count').strip() == "0/30곳")
        click_chip("all")
        check("필터 전체 복귀 → 서울 카드 0/30곳 · 0.0%", page.inner_text('#sidoGrid .provcell[data-sido="0"] .pc-count').strip() == "0/30곳"
              and page.inner_text('#sidoGrid .provcell[data-sido="0"] .pc-pct').strip() == "0.0%")

        # ----- 검색 → 결과 목록 → 상세 모달 -----
        page.fill("#natSearch", "경복궁")
        page.wait_for_timeout(450)
        check("검색 '경복궁' → 지역 카드 숨김 · 검색 결과 목록 노출",
              (not page.is_visible("#regionSec")) and page.is_visible("#spotListSec"))
        nres = page.locator("#spotList .lcard").count()
        check("검색 '경복궁' 결과 카드 표시", nres >= 1 and "경복궁" in page.inner_text("#spotList .lcard >> nth=0"), nres)
        check("검색 결과 제목·개수", "'경복궁' 검색 결과" in page.inner_text("#spotListTitle") and "1곳" in page.inner_text("#spotListSub"),
              page.inner_text("#spotListTitle") + " / " + page.inner_text("#spotListSub"))
        page.locator("#spotList .lcard >> nth=0").locator(".lmain").click()
        page.wait_for_timeout(1800)
        check("검색 결과 클릭 → 상세 모달 열림", page.is_visible("#spotOver") and page.is_visible(".spotdlg"))
        check("상세 제목 경복궁", page.inner_text("#spotTitle").strip() == "경복궁", page.inner_text("#spotTitle"))
        badges = " ".join(page.inner_text("#spotBadges").split())
        check("상세 배지: 🏆 한국관광 100선 · 5대 고궁 · 서울특별시 종로구", "한국관광 100선" in badges and "5대 고궁" in badges and "서울특별시 종로구" in badges, badges)
        img_ok = page.evaluate("""() => { const im = document.querySelector('#spotPhoto img'); return !!im && im.complete && im.naturalWidth > 0; }""")
        check("대표 사진 로드됨", img_ok)
        check("소개(개요) 단락 3개 이상", page.locator("#spotOv p").count() >= 3, page.locator("#spotOv p").count())
        labels = [x.strip() for x in page.eval_on_selector_all("#spotInfo .dik", "els => els.map(e => e.innerText)")]
        check("이용 정보: 주소·이용시간·휴무일·주차·문의전화", all(k in labels for k in ["주소", "이용시간", "휴무일", "주차", "문의전화"]), labels)
        info_text = page.inner_text("#spotInfo")
        check("이용 정보 값(주소·이용시간·휴무·주차·전화 실제 값)", "사직로 161" in info_text and "09:00" in info_text and "화요일" in info_text and "02-3700-3900" in info_text, info_text[:160].replace("\n", " | "))
        check("문의전화 tel: 링크", page.locator('#spotInfo a[href^="tel:"]').count() >= 1, page.locator('#spotInfo a[href^="tel:"]').first.get_attribute("href"))
        check("주소 복사 버튼", page.locator('#spotInfo .copybtn[data-act="copy"]').count() == 1)
        foot = " ".join(page.inner_text("#spotFoot").split())
        check("하단 고정 버튼: 가봤어요 ✓ · 지도에서 보기", "가봤어요 ✓" in foot and "지도에서 보기" in foot, foot)
        check("상세 모달 가로 넘침 없음", page.evaluate("document.querySelector('#spotScroll').scrollWidth - document.querySelector('#spotScroll').clientWidth") <= 0)
        page.screenshot(path=str(OUT / f"{prefix}-detail.png"))
        page.evaluate("const s = document.querySelector('#spotScroll'); s.scrollTop = s.scrollHeight;")
        page.wait_for_timeout(500)
        page.screenshot(path=str(OUT / f"{prefix}-detail-info.png"))

        # ----- 방문 체크 저장·분리 -----
        page.locator('#spotFoot [data-act="dtoggle"]').click()
        page.wait_for_timeout(500)
        check("가봤어요 → localStorage v_lite_126508=1", page.evaluate("localStorage.getItem('v_lite_126508')") == "1")
        keys = page.evaluate("Object.keys(localStorage)")
        check("풀버전 키(v_<번호>·kt_nick)와 섞이지 않음", not any(k.startswith("v_") and not k.startswith("v_lite_") for k in keys) and "kt_nick" not in keys, keys)
        check("버튼이 '방문 취소'로 바뀜", "방문 취소" in page.inner_text("#spotFoot"))
        page.screenshot(path=str(OUT / f"{prefix}-detail-visited.png"))
        page.click("#spotClose")
        page.wait_for_timeout(350)
        check("상세 닫기", not page.is_visible("#spotOver"))
        check("헤더 가본 곳 1/291", page.inner_text("#natVis").strip() == "1" and page.inner_text("#natTot").strip() == "/291")

        # 검색어를 지우면 다시 17개 시·도 카드
        page.click("#natSearchClear")
        page.wait_for_timeout(400)
        check("검색어 지우기 → 17개 시·도 카드로 복귀",
              page.input_value("#natSearch") == "" and page.is_visible("#regionSec") and (not page.is_visible("#spotListSec"))
              and page.locator("#spotList .lcard").count() == 0 and page.locator("#sidoGrid .provcell").count() == 17)
        seoul_txt = page.inner_text('#sidoGrid .provcell[data-sido="0"]').replace("\n", " | ")
        check("방문 체크 후 서울 카드 1/30곳 · 3.3% · 진행 바 3.3%",
              page.inner_text('#sidoGrid .provcell[data-sido="0"] .pc-count').strip() == "1/30곳"
              and page.inner_text('#sidoGrid .provcell[data-sido="0"] .pc-pct').strip() == "3.3%"
              and page.evaluate("document.querySelector('#sidoGrid .provcell[data-sido=\\\"0\\\"] .pc-bar i').style.width") == "3.3%",
              seoul_txt)
        check("방문 체크 후 서울 카드 has 스타일", "has" in (page.get_attribute('#sidoGrid .provcell[data-sido="0"]', "class") or ""),
              page.get_attribute('#sidoGrid .provcell[data-sido="0"]', "class"))

        page.reload(wait_until="load")
        page.wait_for_timeout(1200)
        check("새로고침 후 방문 유지 (v_lite_126508=1, 헤더 1)", page.evaluate("localStorage.getItem('v_lite_126508')") == "1" and page.inner_text("#natVis").strip() == "1")
        check("새로고침 후 풀버전 키 없음", page.evaluate("localStorage.getItem('v_0') === null && localStorage.getItem('kt_nick') === null"))
        check("새로고침 후 첫 화면 지역 카드 17개 · 서울 1/30곳",
              page.is_visible("#regionSec") and page.locator("#sidoGrid .provcell").count() == 17
              and page.inner_text('#sidoGrid .provcell[data-sido="0"] .pc-count').strip() == "1/30곳")
        chips2 = page.eval_on_selector_all("#natChips .chip", "els => els.map(e => e.innerText.replace(/\\n/g,' ').trim())")
        check("방문 체크 후 칩: 미방문 290 · 방문 완료 1", any("미방문 290" in c for c in chips2) and any("방문 완료 1" in c for c in chips2), chips2)

        click_chip("visited")
        check("필터 방문 완료 → 서울 카드 1/1곳 · 100.0%",
              page.inner_text('#sidoGrid .provcell[data-sido="0"] .pc-count').strip() == "1/1곳"
              and page.inner_text('#sidoGrid .provcell[data-sido="0"] .pc-pct').strip() == "100.0%")
        check("필터 방문 완료 → 제주 카드 0/0곳 · —", page.inner_text('#sidoGrid .provcell[data-sido="16"] .pc-count').strip() == "0/0곳"
              and page.inner_text('#sidoGrid .provcell[data-sido="16"] .pc-pct').strip() == "—")
        click_chip("all")
        check("필터 전체 복귀 → 서울 카드 1/30곳 · 3.3%",
              page.inner_text('#sidoGrid .provcell[data-sido="0"] .pc-count').strip() == "1/30곳"
              and page.inner_text('#sidoGrid .provcell[data-sido="0"] .pc-pct').strip() == "3.3%")

        # ----- 시·도 카드 클릭 → 드릴다운 -----
        page.locator('#sidoGrid .provcell[data-sido="0"]').click()
        page.wait_for_timeout(800)
        check("서울 카드 클릭 → 서울 드릴다운 열림", page.is_visible("#view-sido") and page.inner_text("#sdName").strip() == "서울특별시")
        check("드릴다운 서울 30곳 중 1곳", page.inner_text("#sdTot").strip() == "30" and page.inner_text("#sdVis").strip() == "1", page.inner_text("#sdVis") + "/" + page.inner_text("#sdTot"))
        check("드릴다운 카드 30곳 표시", page.locator("#sdGrid .lcard").count() == 30, page.locator("#sdGrid .lcard").count())
        check("드릴다운 첫 카드 경복궁(가본 곳)", "경복궁" in page.inner_text("#sdGrid .lcard >> nth=0") and "on" in (page.locator("#sdGrid .lcard").first.get_attribute("class") or ""))
        page.screenshot(path=str(OUT / f"{prefix}-sido.png"))
        page.locator('#sdGrid .lcard >> nth=1').locator('.lcheck').click()
        page.wait_for_timeout(450)
        check("카드 체크 버튼 → 두 번째 관광지 v_lite 저장", page.evaluate("Object.keys(localStorage).filter(k => k.indexOf('v_lite_') === 0).length") == 2, page.evaluate("Object.keys(localStorage)"))
        page.locator('#sdGrid .lcard >> nth=0').locator('.lmain').click()
        page.wait_for_timeout(1500)
        check("시·도 목록 카드 클릭 → 상세 모달", page.is_visible("#spotOver") and page.inner_text("#spotTitle").strip() == "경복궁")
        page.locator('#spotFoot [data-act="dmap"]').click()
        page.wait_for_timeout(700)
        check("'지도에서 보기' → 상세 닫고 시·도 지도 유지", (not page.is_visible("#spotOver")) and page.is_visible("#view-sido"))
        page.click("#sdClose")
        page.wait_for_timeout(700)
        check("드릴다운 닫기 → 전국 지도 복귀 + 토스트", page.is_visible("#view-map") and page.is_visible("#natToast"))
        check("드릴다운 닫은 뒤 서울 카드 2/30곳 · 6.7% · 지역 카드 17개",
              page.is_visible("#regionSec") and page.locator("#sidoGrid .provcell").count() == 17
              and page.inner_text('#sidoGrid .provcell[data-sido="0"] .pc-count').strip() == "2/30곳"
              and page.inner_text('#sidoGrid .provcell[data-sido="0"] .pc-pct').strip() == "6.7%",
              page.inner_text('#sidoGrid .provcell[data-sido="0"]').replace("\n", " | "))
        # 시험으로 남긴 방문 기록 되돌리기
        page.evaluate("window.__KT_LITE_DEBUG.toggleVisit(window.__KT_LITE_DEBUG.CID.indexOf('126508'))")
        page.wait_for_timeout(500)

        # ----- 정복 현황 탭 -----
        page.click('#tabbar button[data-tab="rank"]')
        page.wait_for_timeout(600)
        check("정복 현황 탭 렌더", "정복 현황" in page.inner_text("#view-rank h2"))
        tsum = " ".join(page.inner_text("#t100Summary").split())
        check("100선 정복 요약(2025~2026 · 146곳)", "146곳" in tsum and "2025~2026 한국관광 100선" in tsum, tsum[:120])
        check("100선 선정 단위 목록 12개 + 더 보기", page.locator("#t100Units .unitrow").count() == 12 and page.is_visible("#t100UnitsMore"))
        check("시·도별 방문율 순위 17행", page.locator("#lbSidoRank .sbrow, #lbSidoRank .lbrow.sido").count() == 17, page.locator("#lbSidoRank .lbrow.sido").count())
        check("배지 9개", page.locator("#lbBadges .badge").count() == 9, page.locator("#lbBadges .badge").count())
        page.screenshot(path=str(OUT / f"{prefix}-rank.png"))

        # ----- 내 기록 탭 -----
        page.click('#tabbar button[data-tab="me"]')
        page.wait_for_timeout(600)
        check("내 기록 탭 렌더", "내 기록" in page.inner_text("#view-me h2"))
        check("내 기록: 시·도 17행 · 추천 10 · 통계 6", page.locator("#meSido .sbrow").count() == 17 and page.locator("#meRecs .rcard").count() == 10 and page.locator("#meStats .statcard").count() == 6,
              (page.locator("#meSido .sbrow").count(), page.locator("#meRecs .rcard").count(), page.locator("#meStats .statcard").count()))
        check("내 기록: 전체 버전 링크 ../ · 개인정보 ../privacy.html", page.locator('#view-me a[href="../"]').count() >= 1 and page.locator('#view-me a[href="../privacy.html"]').count() >= 1)
        page.screenshot(path=str(OUT / f"{prefix}-me.png"))

        # ----- 정보 모달 -----
        page.click('#tabbar button[data-tab="map"]')
        page.wait_for_timeout(400)
        page.click("#infoOpen")
        page.wait_for_timeout(400)
        check("정보 모달 열림", page.is_visible("#infoOver"))
        it = page.inner_text("#infoOver")
        check("정보 모달: 2025~2026 한국관광 100선 · 2025-01-20 표기", "2025~2026 한국관광 100선" in it and "2025-01-20" in it)
        check("정보 모달: 개발자 김경문 · ptpower1@naver.com", "김경문" in it and "ptpower1@naver.com" in it)
        check("정보 모달: 전체 버전 ../ · 개인정보 ../privacy.html 링크", page.locator('#infoOver a[href="../"]').count() == 1 and page.locator('#infoOver a[href="../privacy.html"]').count() == 1)
        check("정보 모달: TourAPI 출처 · 이용허락범위 제한 없음", "TourAPI" in it and "이용허락범위 제한 없음" in it)
        page.screenshot(path=str(OUT / f"{prefix}-info.png"))
        page.click("#infoClose")
        page.wait_for_timeout(250)

        check("콘솔 에러 0건", len(errors) == 0, errors[:3])
        check("실패 요청 0건", len(failed) == 0, failed[:3])
        ctx.close()

        # ---------- 데스크톱 1280×800 ----------
        ctx2 = browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1, locale="ko-KR", timezone_id="Asia/Seoul")
        page2 = ctx2.new_page()
        wire(page2, "desktop", site_origin)
        r2 = page2.goto(base, wait_until="load")
        page2.wait_for_timeout(1500)
        check("데스크톱 HTTP 200", r2 is not None and r2.status == 200)
        check("데스크톱 가로 넘침 없음", page2.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0)
        check("데스크톱 첫 화면: 지도 + 지역별 현황 17개 · 관광지 목록 없음",
              page2.is_visible("#mapCanvas") and page2.is_visible("#regionSec") and (not page2.is_visible("#spotListSec"))
              and page2.locator("#sidoGrid .provcell").count() == 17 and page2.locator("#spotList .lcard").count() == 0)
        dcols = page2.evaluate("getComputedStyle(document.getElementById('sidoGrid')).gridTemplateColumns.split(' ').length")
        check("데스크톱 지역 카드 3열 그리드", dcols == 3, dcols)
        rscroll = page2.evaluate("(() => { const e = document.querySelector('.natright'); return [e.scrollHeight, e.clientHeight]; })()")
        lastb = page2.locator("#sidoGrid .provcell >> nth=16").bounding_box()
        check("데스크톱 17개 지역 카드가 스크롤 없이 한눈에 (오른쪽 패널)", rscroll[0] <= rscroll[1] + 2 and lastb and lastb["y"] + lastb["height"] <= 800 and lastb["x"] + lastb["width"] <= 1280,
              (rscroll, lastb and (round(lastb["y"]), round(lastb["height"]), round(lastb["x"] + lastb["width"]))))
        page2.screenshot(path=str(shot_desktop))
        # 데스크톱 검색 → 결과 목록 → 상세
        page2.fill("#natSearch", "경복궁")
        page2.wait_for_timeout(450)
        check("데스크톱 검색 → 지역 카드 숨김 · 결과 목록 표시",
              (not page2.is_visible("#regionSec")) and page2.is_visible("#spotListSec") and page2.locator("#spotList .lcard").count() >= 1)
        page2.locator("#spotList .lcard >> nth=0").locator(".lmain").click()
        page2.wait_for_timeout(1500)
        check("데스크톱 검색 결과 클릭 → 상세 모달 열림", page2.is_visible(".spotdlg") and page2.inner_text("#spotTitle").strip() == "경복궁")
        page2.screenshot(path=str(OUT / f"{prefix}-desktop-detail.png"))
        page2.click("#spotClose")
        page2.wait_for_timeout(300)
        page2.click("#natSearchClear")
        page2.wait_for_timeout(350)
        check("데스크톱 검색어 지우기 → 17개 지역 카드 복귀", page2.is_visible("#regionSec") and page2.locator("#sidoGrid .provcell").count() == 17 and (not page2.is_visible("#spotListSec")))
        check("데스크톱 콘솔 에러 0건", len([e for e in errors if e.startswith("desktop")]) == 0, [e for e in errors if e.startswith("desktop")][:3])
        check("데스크톱 실패 요청 0건", len([e for e in failed if e.startswith("desktop")]) == 0, [e for e in failed if e.startswith("desktop")][:3])
        ctx2.close()

        # ---------- 기존 풀버전 정상 유지 ----------
        ctx3 = browser.new_context(viewport={"width": 1280, "height": 800}, locale="ko-KR")
        page3 = ctx3.new_page()
        wire(page3, "full", full_url.split("/bangbanggokgok/")[0])
        r3 = page3.goto(full_url, wait_until="load")
        page3.wait_for_timeout(1200)
        check("기존 풀버전 HTTP 200 유지", r3 is not None and r3.status == 200, r3.status if r3 else None)
        check("기존 풀버전 제목 == 한국관광 방방곡곡", page3.title() == "한국관광 방방곡곡", page3.title())
        ctx3.close()
        browser.close()

    if srv:
        srv.shutdown()

    ok = sum(1 for c in checks if c["ok"])
    print(f"\n=== 결과: {ok}/{len(checks)} 통과 ===")
    (OUT / f"{prefix}-report.json").write_text(json.dumps({"base": base, "checks": checks}, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if ok == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
