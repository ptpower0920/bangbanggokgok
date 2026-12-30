#!/usr/bin/env python3
"""
한국관광 방방곡곡 애니 일러스트 UI 검수 스크립트 (헤드리스 Chromium / Playwright)
=====================================================================
- www/ 를 임시 로컬 HTTP 서버로 서빙하고 모바일(390x844)·데스크톱(1280x720)·다크 모드로 엽니다.
- 애니 리디자인 후 스크린샷(verification/anime-*.png)과 기능 검수(콘솔 에러 0, 방문 체크 저장,
  드릴다운, 상세 시트, 랭킹, 내 기록, 가로 넘침 없음)를 기록합니다.

실행 예
  LD_LIBRARY_PATH=/workspace/tmp/pwdeps/x/usr/lib/x86_64-linux-gnu python3 scripts/verify_redesign.py
"""
import functools
import http.server
import json
import socketserver
import sys
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
WWW = ROOT / "www"
OUT = ROOT / "verification"
OUT.mkdir(exist_ok=True)

TINY_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000d49444154789c63000100000500010d0a2db40000000049454e44ae426082"
)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def start_server():
    Handler = functools.partial(Quiet, directory=str(WWW))
    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.TCPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port


def main():
    srv, port = start_server()
    base = f"http://127.0.0.1:{port}"
    checks = []
    errors = []
    failed = []

    def check(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})
        print(("PASS " if ok else "FAIL ") + name + ((" — " + str(detail)[:200]) if detail else ""))

    def route_images(route):
        url = route.request.url
        if "visitkorea.or.kr" in url:
            route.fulfill(status=200, content_type="image/png", body=TINY_PNG)
        else:
            route.continue_()

    def attach_route(ctx):
        ctx.route("http://tong.visitkorea.or.kr/**", route_images)
        ctx.route("https://tong.visitkorea.or.kr/**", route_images)

    def wire(page, tag):
        page.on("console", lambda m: errors.append(f"{tag} console.{m.type}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"{tag} pageerror: {e}"))
        page.on("requestfailed", lambda r: failed.append(f"{tag} {r.url} :: {r.failure}"))
        page.on("response", lambda r: failed.append(f"{tag} HTTP {r.status} {r.url}") if r.status >= 400 and "127.0.0.1" in r.url else None)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--no-sandbox"])

        # ---------- 모바일 390x844 ----------
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR", timezone_id="Asia/Seoul")
        attach_route(ctx)
        page = ctx.new_page()
        wire(page, "mobile")
        page.goto(base + "/index.html", wait_until="networkidle")
        page.wait_for_timeout(900)

        ov = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check("모바일 가로 넘침 없음", ov <= 0, ov)
        check("제목 == 한국관광 방방곡곡", page.title() == "한국관광 방방곡곡", page.title())
        check("헤더 h1 == 한국관광 방방곡곡", page.inner_text("h1").strip() == "한국관광 방방곡곡", page.inner_text("h1"))
        check("헤더 제목이 정복률 카드를 침범하지 않음", page.evaluate("""() => {
            const h = document.querySelector('.nat-title h1').getBoundingClientRect();
            const t = document.querySelector('.nattotal').getBoundingClientRect();
            return h.right <= t.left + 1;
        }"""))
        check("Jua 글꼴 로드됨", page.evaluate("document.fonts.check('20px Jua')"))
        man = page.request.get(base + "/manifest.json").json()
        check("manifest 이름 == 한국관광 방방곡곡", man.get("name") == "한국관광 방방곡곡" and man.get("short_name") == "한국관광 방방곡곡", man.get("name"))
        for path in ["/icons/icon-192.png", "/icons/icon-512.png", "/icons/icon-maskable-512.png", "/icons/apple-touch-icon.png", "/fonts/Jua-Regular.woff2"]:
            r = page.request.get(base + path)
            check(f"리소스 {path} 200", r.status == 200, r.status)
        box = page.evaluate("() => { const r = document.querySelector('.nathead').getBoundingClientRect(); return {h: Math.round(r.height), w: Math.round(r.width)}; }")
        check("헤더 높이 90px 이하", box["h"] <= 96, box)
        nt = page.evaluate("() => { const r = document.querySelector('.nattotal').getBoundingClientRect(); return {w: Math.round(r.width), h: Math.round(r.height), right: Math.round(r.right), left: Math.round(r.left)}; }")
        check("정복률 카드가 헤더 오른쪽 안에 들어옴", nt["right"] <= 390 - 8 and nt["left"] > 150, nt)
        check("헤더 제목·부제 겹침 없음", page.evaluate("""() => {
            const a = document.querySelector('.nat-title-row').getBoundingClientRect();
            const t = document.querySelector('.nattotal').getBoundingClientRect();
            return a.right <= t.left + 1;
        }"""))
        # 관광지 카드 줄바꿈/넘침 점검 (광역단체 칸)
        cell = page.evaluate("""() => {
            const cells = [...document.querySelectorAll('.provcell')];
            const bad = [];
            for (const c of cells) {
                if (c.scrollWidth > c.clientWidth + 1) bad.push(c.innerText.replace(/\\n/g, ' '));
            }
            return {count: cells.length, bad: bad};
        }""")
        check("광역단체 17칸 내용 넘침 없음", cell["count"] == 17 and not cell["bad"], cell)
        page.screenshot(path=str(OUT / "anime-01-map-mobile.png"))

        # 방문 체크 → 지도 색 변화·저장
        page.evaluate("window.__KT_DEBUG.toggleVisit(0)")
        page.wait_for_timeout(250)
        check("toggleVisit → localStorage v_0", page.evaluate("localStorage.getItem('v_0')") == "1")
        page.screenshot(path=str(OUT / "anime-02-map-mobile-1visited.png"))
        page.evaluate("window.__KT_DEBUG.toggleVisit(0)")
        page.wait_for_timeout(200)

        # 검색
        page.fill("#natSearch", "경복궁")
        page.wait_for_timeout(400)
        check("전국 검색 결과 표시", page.locator("#natSearchList li button").count() >= 1, page.locator("#natSearchList li button").count())
        page.screenshot(path=str(OUT / "anime-03-search.png"))
        page.click("#natSearchClear")
        page.wait_for_timeout(200)

        # 서울 드릴다운
        page.locator('#sidoGrid button[data-sido="0"]').click()
        page.wait_for_timeout(700)
        check("서울 드릴다운 열림", page.is_visible("#view-sido") and page.inner_text("#sdName").strip() == "서울특별시")
        sov = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check("드릴다운 가로 넘침 없음", sov <= 0, sov)
        head = page.evaluate("""() => {
            const b = document.querySelector('#sdClose').getBoundingClientRect();
            const t = document.querySelector('.sdtitle h2').getBoundingClientRect();
            return {btnTop: Math.round(b.top), btnRight: Math.round(b.right), btnH: Math.round(b.height), tRight: Math.round(t.right), btnLeft: Math.round(b.left)};
        }""")
        check("드릴다운 완료 버튼 헤더 안에 들어옴", head["btnRight"] <= 390 and head["tRight"] <= head["btnLeft"] + 1, head)
        page.screenshot(path=str(OUT / "anime-04-sido-seoul.png"))

        # 관광지 카드 토글(첫 카드)
        first_cell = page.locator("#sdGrid .spotcell").first
        idx = int(first_cell.get_attribute("data-i"))
        first_cell.locator(".spotmain").click()
        page.wait_for_timeout(350)
        check("관광지 카드 클릭 → 방문 저장", page.evaluate("(i) => localStorage.getItem('v_' + i)", idx) == "1")
        check("관광지 카드 클릭 → .on 스타일", "on" in (first_cell.get_attribute("class") or ""))
        card_ov = page.evaluate("""() => {
            const bad = [];
            for (const c of document.querySelectorAll('#sdGrid .spotcell')) {
                if (c.scrollWidth > c.clientWidth + 1) bad.push(c.innerText.slice(0, 30));
            }
            return bad;
        }""")
        check("관광지 카드 내용 넘침 없음", not card_ov, card_ov[:3])
        page.screenshot(path=str(OUT / "anime-05-sido-seoul-1visited.png"))

        # 상세 시트
        first_cell.locator(".spotpin").click()
        page.wait_for_timeout(500)
        check("상세 시트 열림", page.is_visible("#sdSheet"))
        sheet_ov = page.evaluate("() => { const s = document.querySelector('#sdSheet'); return s.scrollWidth - s.clientWidth; }")
        check("상세 시트 가로 넘침 없음", sheet_ov <= 0, sheet_ov)
        page.screenshot(path=str(OUT / "anime-06-spot-sheet.png"))
        page.click("#sdSheet [data-act='shtoggle']")
        page.wait_for_timeout(250)
        check("상세 시트 버튼으로 방문 해제", page.evaluate("(i) => localStorage.getItem('v_' + i)", idx) is None)
        page.click("#sdSheet [data-act='shclose']")
        page.wait_for_timeout(200)
        page.click("#sdClose")
        page.wait_for_timeout(500)
        check("드릴다운 닫으면 지도 화면 복귀", page.is_visible("#view-map"))

        # 유저 랭킹
        page.click('#tabbar button[data-tab="rank"]')
        page.wait_for_timeout(500)
        check("유저 랭킹 탭 렌더", "유저 랭킹" in page.inner_text("#view-rank h2"))
        page.screenshot(path=str(OUT / "anime-07-rank.png"))

        # 내 기록
        page.click('#tabbar button[data-tab="me"]')
        page.wait_for_timeout(500)
        check("내 기록 탭 렌더", "내 기록" in page.inner_text("#view-me h2"))
        page.screenshot(path=str(OUT / "anime-08-me-top.png"))
        page.evaluate("document.querySelector('#view-me .page').scrollTop = 760")
        page.wait_for_timeout(350)
        page.screenshot(path=str(OUT / "anime-09-me-mid.png"))
        page.evaluate("document.querySelector('#view-me .page').scrollTop = 99999")
        page.wait_for_timeout(350)
        page.screenshot(path=str(OUT / "anime-10-me-bottom.png"))
        me_ov = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check("내 기록 가로 넘침 없음", me_ov <= 0, me_ov)

        # 앱 정보 모달
        page.click("[data-info-open]")
        page.wait_for_timeout(300)
        page.screenshot(path=str(OUT / "anime-11-info-modal.png"))
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)

        ctx.close()

        # ---------- 데스크톱 1280x720 ----------
        dctx = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1, locale="ko-KR")
        attach_route(dctx)
        dp = dctx.new_page()
        wire(dp, "desktop")
        dp.goto(base + "/index.html", wait_until="networkidle")
        dp.wait_for_timeout(900)
        dov = dp.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check("데스크톱 가로 넘침 없음", dov <= 0, dov)
        dp.screenshot(path=str(OUT / "anime-12-map-desktop.png"))
        # 서울 위에 마우스 호버 → 연한 블루 하이라이트
        pt = dp.evaluate("window.__KT_DEBUG.provScreen(0)")
        box = dp.evaluate("() => { const r = document.getElementById('mapCanvas').getBoundingClientRect(); return {x: r.left, y: r.top}; }")
        dp.mouse.move(box["x"] + pt["x"], box["y"] + pt["y"])
        dp.wait_for_timeout(400)
        hov = dp.evaluate("window.__KT_DEBUG.nat.hover")
        check("지도 마우스 호버 → 지역 하이라이트", hov == 0, hov)
        dp.screenshot(path=str(OUT / "anime-13-map-desktop-hover.png"))
        dp.mouse.move(4, 4)
        dp.wait_for_timeout(200)
        check("호버 해제", dp.evaluate("window.__KT_DEBUG.nat.hover") == -1)

        # 데스크톱 드릴다운
        dp.locator('#sidoGrid button[data-sido="0"]').click()
        dp.wait_for_timeout(700)
        dp.screenshot(path=str(OUT / "anime-14-sido-desktop.png"))
        dso = dp.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check("데스크톱 드릴다운 가로 넘침 없음", dso <= 0, dso)
        dp.click("#sdClose")
        dp.wait_for_timeout(400)

        # 데스크톱 랭킹·내 기록
        dp.click('#tabbar button[data-tab="rank"]')
        dp.wait_for_timeout(500)
        dp.screenshot(path=str(OUT / "anime-15-rank-desktop.png"))
        dp.click('#tabbar button[data-tab="me"]')
        dp.wait_for_timeout(500)
        dp.screenshot(path=str(OUT / "anime-16-me-desktop.png"))
        dctx.close()

        # ---------- 다크 모드 390x844 ----------
        kctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR", color_scheme="dark")
        attach_route(kctx)
        kp = kctx.new_page()
        wire(kp, "dark")
        kp.goto(base + "/index.html", wait_until="networkidle")
        kp.wait_for_timeout(900)
        bg = kp.evaluate("getComputedStyle(document.body).backgroundColor")
        check("다크 모드 배경 #1A2035", bg == "rgb(26, 32, 53)", bg)
        kp.evaluate("window.__KT_DEBUG.toggleVisit(0)")
        kp.wait_for_timeout(250)
        kp.screenshot(path=str(OUT / "anime-17-map-dark.png"))
        kp.locator('#sidoGrid button[data-sido="0"]').click()
        kp.wait_for_timeout(700)
        kp.screenshot(path=str(OUT / "anime-18-sido-dark.png"))
        kp.click("#sdClose")
        kp.wait_for_timeout(400)
        kp.click('#tabbar button[data-tab="me"]')
        kp.wait_for_timeout(500)
        kp.screenshot(path=str(OUT / "anime-19-me-dark.png"))
        kctx.close()

        browser.close()

    srv.shutdown()
    check("콘솔 에러 0건", len(errors) == 0, errors[:5])
    check("실패한 요청 0건", len(failed) == 0, failed[:5])

    passed = sum(1 for c in checks if c["ok"])
    rep = {
        "checked_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total": len(checks),
        "passed": passed,
        "failed": len(checks) - passed,
        "console_errors": errors,
        "failed_requests": failed,
        "checks": checks,
    }
    (OUT / "anime-report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n요약: {passed}/{len(checks)} 통과, 콘솔 에러 {len(errors)}건, 실패 요청 {len(failed)}건")
    sys.exit(0 if passed == len(checks) else 1)


if __name__ == "__main__":
    main()
