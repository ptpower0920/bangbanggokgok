#!/usr/bin/env python3
"""
방방곡곡 www/ 페이지 검증 스크립트 (헤드리스 Chromium / Playwright)
==================================================================
- www/ 를 임시 로컬 HTTP 서버로 서빙하고 모바일(390x844) 화면으로 엽니다.
- 한국관광공사 TourAPI 데이터(12,820곳) 로드, 지도 렌더, 앱 정보 모달(출처),
  개인정보처리방침, 방문 표시 저장(localStorage v_<id>), 광역 드릴다운·상세 시트(사진·출처),
  유저 랭킹 탭(서버 미연결 안내·내 방문율 순위·배지), 내 기록 탭, 다크 모드, 넓은 화면을 확인합니다.
- 토큰/서비스키 같은 비밀값은 이 스크립트가 다루지 않습니다.

실행 예
  LD_LIBRARY_PATH=/workspace/tmp/pwdeps/x/usr/lib/x86_64-linux-gnu python3 scripts/verify_page.py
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
DATA_FILE = ROOT / "data" / "korservice2_spots.json"

# 1x1 투명 PNG — 상세 화면 사진(외부 tong.visitkorea.or.kr) 요청을 테스트에서만 대체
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
    expected_spots = 12820
    if DATA_FILE.exists():
        expected_spots = len(json.loads(DATA_FILE.read_text(encoding="utf-8"))["spots"])
    print(f"기대 관광지 수: {expected_spots:,}")

    srv, port = start_server()
    base = f"http://127.0.0.1:{port}"
    checks = []
    errors = []
    failed_requests = []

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

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--no-sandbox"])
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  locale="ko-KR", timezone_id="Asia/Seoul")
        attach_route(ctx)
        page = ctx.new_page()
        page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        page.on("requestfailed", lambda r: failed_requests.append(f"{r.url} :: {r.failure}"))
        page.on("response", lambda r: failed_requests.append(f"HTTP {r.status} {r.url}")
                if r.status >= 400 and "127.0.0.1" in r.url else None)

        page.goto(base + "/index.html", wait_until="networkidle")
        page.wait_for_timeout(700)

        # 1) 제목·앱 이름·헤드
        check("document.title == 한국관광 방방곡곡", page.title() == "한국관광 방방곡곡", page.title())
        h1 = page.inner_text("h1")
        check("상단 제목 h1 == 한국관광 방방곡곡", h1.strip() == "한국관광 방방곡곡", h1)
        check("viewport-fit=cover 메타", "viewport-fit=cover" in (page.get_attribute('meta[name="viewport"]', "content") or ""))
        check("manifest 링크", page.evaluate("!!document.querySelector('link[rel=manifest]')"))
        check("apple-touch-icon 링크", page.evaluate("!!document.querySelector('link[rel=apple-touch-icon]')"))
        meta_desc = page.get_attribute('meta[name="description"]', "content") or ""
        check("메타 설명에 TourAPI·12,820 반영", "TourAPI" in meta_desc and "12,820" in meta_desc, meta_desc)
        check("헤더 부제 TourAPI·12,820", "TourAPI" in page.inner_text("#natSub") and "12,820" in page.inner_text("#natSub"),
              page.inner_text("#natSub"))
        check("헤더 총계 /12,820", page.inner_text("#natTot").strip() == "/12,820", page.inner_text("#natTot"))

        # 2) 리소스 200 확인
        for path in ["/manifest.json", "/icons/icon-192.png", "/icons/icon-512.png",
                     "/icons/icon-maskable-512.png", "/icons/apple-touch-icon.png",
                     "/privacy.html", "/leaderboard-adapter.js", "/spots.js", "/korea-map.js"]:
            r = page.request.get(base + path)
            check(f"리소스 {path} 200", r.status == 200, r.status)

        # 3) TourAPI 데이터·지도 렌더
        painted = page.evaluate("""() => {
            const c = document.getElementById('mapCanvas');
            const g = c.getContext('2d');
            const d = g.getImageData(0, 0, c.width, c.height).data;
            let n = 0; for (let i = 3; i < d.length; i += 4 * 97) if (d[i] > 0) n++;
            return {w: c.width, h: c.height, sampled: n, total: Math.floor(d.length / (4 * 97))};
        }""")
        check("전국 지도 캔버스 렌더링", painted["sampled"] > painted["total"] * 0.5, painted)
        spots = page.evaluate("window.KT.spots.length")
        check(f"관광지 데이터 {expected_spots:,}곳", spots == expected_spots, spots)
        meta = page.evaluate("window.KT.meta")
        check("데이터 출처 TourAPI(KorService2)", "TourAPI" in (meta.get("source") or "") and "KorService2" in (meta.get("source") or ""),
              meta.get("source"))
        check("이용허락범위 제한 없음", "제한 없음" in (meta.get("license") or ""), meta.get("license"))
        check("시·도 17개", page.evaluate("window.KT.sido.length") == 17)
        sido_dist = page.evaluate("""() => {
            const K = window.KT, c = new Array(17).fill(0);
            for (const s of K.spots) c[K.gu[s[1]][1]]++;
            return c;
        }""")
        check("17개 시·도 모두 관광지 존재", all(v > 0 for v in sido_dist), sido_dist)
        check("지도 화면에 '광역단체 17' 칸", page.locator("#sidoGrid button").count() == 17, page.locator("#sidoGrid button").count())
        page.screenshot(path=str(OUT / "01-map-light.png"))

        # 4) 앱 정보 모달 (ⓘ 버튼)
        page.click("#infoOpen")
        page.wait_for_timeout(250)
        check("ⓘ 버튼 → 앱 정보 모달 열림", page.is_visible("#infoOver .infodlg"))
        modal_text = page.inner_text("#infoOver .infodlg")
        for needle in ["방방곡곡", "한국관광공사", "TourAPI", "KorService2", "data.go.kr",
                       "이용허락범위 제한 없음", "공공누리", "cpyrhtDivCd",
                       "southkorea/southkorea-maps", "localStorage", "개인정보처리방침"]:
            check(f"모달에 '{needle}' 포함", needle in modal_text)
        for bad in ["한국문화관광연구원", "제4유형", "2,295", "입장객통계"]:
            check(f"모달에 '{bad}' 없음", bad not in modal_text)
        page.screenshot(path=str(OUT / "02-info-modal-top.png"))
        page.evaluate("document.querySelector('#infoOver .infodlg').scrollTop = 99999")
        page.wait_for_timeout(200)
        page.screenshot(path=str(OUT / "03-info-modal-bottom.png"))
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
        check("Esc → 모달 닫힘", not page.is_visible("#infoOver .infodlg"))

        # 5) 내 기록 탭 → 앱 정보 카드 → 모달 → 배경 클릭 닫기
        page.click('#tabbar button[data-tab="me"]')
        page.wait_for_timeout(350)
        check("내 기록 탭 렌더", "내 기록" in page.inner_text("#view-me h2"))
        check("여행 통계 카드 6개", page.locator("#meStats .statcard").count() == 6,
              page.locator("#meStats .statcard").count())
        check("안 가본 추천 10곳", page.locator("#meRecs li").count() == 10,
              page.locator("#meRecs li").count())
        page.locator(".infohome").scroll_into_view_if_needed()
        page.wait_for_timeout(200)
        check("내 기록 하단 앱 정보 카드 보임", page.is_visible(".infohome"))
        page.screenshot(path=str(OUT / "04-me-tab.png"))
        page.click("[data-info-open]")
        page.wait_for_timeout(250)
        check("내 기록 버튼 → 모달 열림", page.is_visible("#infoOver .infodlg"))
        page.mouse.click(195, 30)
        page.wait_for_timeout(200)
        check("배경 클릭 → 모달 닫힘", not page.is_visible("#infoOver .infodlg"))

        # 6) 개인정보처리방침 링크 → privacy.html → 돌아오기
        page.click("[data-info-open]")
        page.wait_for_timeout(200)
        page.locator('#infoOver .infodlg a[href="privacy.html"]').scroll_into_view_if_needed()
        page.click('#infoOver .infodlg a[href="privacy.html"]')
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(300)
        check("privacy.html 로드", page.url.endswith("/privacy.html"), page.url)
        check("privacy.html 제목", "개인정보처리방침" in page.title(), page.title())
        ptxt = page.inner_text("body")
        for needle in ["수집하는 개인정보", "localStorage", "Google 지도", "TourAPI", "문의처", "시행일"]:
            check(f"privacy.html에 '{needle}' 포함", needle in ptxt)
        check("privacy.html에 '제4유형' 없음", "제4유형" not in ptxt)
        page.screenshot(path=str(OUT / "05-privacy.png"))
        page.click("a.backbtn")
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(400)
        check("돌아가기 → index.html", page.url.endswith("/index.html"), page.url)

        # 7) 방문 표시(localStorage v_<id>) — 토글·유지
        page.evaluate("window.__KT_DEBUG.toggleVisit(0)")
        page.wait_for_timeout(200)
        check("toggleVisit → localStorage v_0 == '1'", page.evaluate("localStorage.getItem('v_0')") == "1")
        page.reload(wait_until="networkidle")
        page.wait_for_timeout(600)
        check("새로고침 후에도 방문 기록 유지", page.inner_text("#natVis").strip() == "1", page.inner_text("#natVis"))
        page.evaluate("window.__KT_DEBUG.toggleVisit(0)")
        page.wait_for_timeout(150)
        check("되돌리기 → localStorage v_0 제거", page.evaluate("localStorage.getItem('v_0')") is None)

        # 8) 광역단체 드릴다운 + 상세 시트(사진·출처·Google 지도)
        page.evaluate("window.__KT_DEBUG.openSido(0)")
        page.wait_for_timeout(500)
        check("서울 드릴다운 열림", page.is_visible("#view-sido") and page.inner_text("#sdName").strip() == "서울특별시")
        check("서울 총계 = 데이터 서울 건수", page.inner_text("#sdTot").strip() == str(sido_dist[0]),
              (page.inner_text("#sdTot"), sido_dist[0]))
        check("서울 시·군·구 선택 옵션 있음", page.locator("#sdGu option").count() > 2,
              page.locator("#sdGu option").count())
        check("정렬 기본값 옵션", page.evaluate("document.getElementById('sdSort').value") == "default")
        page.screenshot(path=str(OUT / "06-sido-seoul.png"))

        # 사진이 있는 서울 관광지 하나를 골라 상세 시트 열기
        img_idx = page.evaluate("""() => {
            const K = window.KT;
            for (let i = 0; i < K.spots.length; i++) {
                const s = K.spots[i];
                if (K.gu[s[1]][1] === 0 && s[6]) return i;
            }
            return -1;
        }""")
        check("사진 있는 서울 관광지 존재", img_idx >= 0, img_idx)
        if img_idx >= 0:
            page.evaluate("(i) => window.__KT_DEBUG.openSido(0, {focus: i})", img_idx)
            page.wait_for_timeout(450)
            page.locator(f'#sdGrid .spotcell[data-i="{img_idx}"] [data-act="detail"]').click()
            page.wait_for_timeout(400)
            check("상세 시트 열림", page.is_visible("#sdSheet") and page.inner_text("#sdSheet .sh-name").strip() != "")
            img_loc = page.locator("#sdSheet .sh-img img")
            check("상세 시트 사진 표시", img_loc.count() == 1 and "visitkorea.or.kr" in (img_loc.first.get_attribute("src") or ""),
                  img_loc.first.get_attribute("src") if img_loc.count() else "")
            check("사진 로드 완료(naturalWidth>0)", img_loc.count() == 1 and img_loc.first.evaluate("el => el.complete && el.naturalWidth > 0"))
            sheet_text = page.inner_text("#sdSheet")
            check("사진 출처·공공누리 표기", "사진: 한국관광공사 TourAPI" in sheet_text and "공공누리" in sheet_text)
            check("상세 시트 TourAPI contentId·이용허락범위", "contentId" in sheet_text and "이용허락범위 제한 없음" in sheet_text)
            check("상세 시트 주소 표시", page.locator("#sdSheet .sh-addr").count() >= 1)
            check("상세 시트에 옛 입장객 통계 없음", "내국인" not in sheet_text and "2025년 합계" not in sheet_text)
            a = page.locator('#sdSheet a[href^="https://www.google.com/maps"]').first
            check("Google 지도 링크 존재", a.count() == 1)
            check("Google 지도 링크 target=_blank·noopener",
                  a.get_attribute("target") == "_blank" and "noopener" in (a.get_attribute("rel") or ""),
                  (a.get_attribute("target"), a.get_attribute("rel")))
            check("Google 지도 링크 형식", a.get_attribute("href").startswith("https://www.google.com/maps/search/?api=1&query="),
                  a.get_attribute("href"))
            page.screenshot(path=str(OUT / "07-spot-sheet.png"))
            # 시트 안 버튼으로 방문 체크 → 저장 → 해제
            page.click('#sdSheet [data-act="shtoggle"]')
            page.wait_for_timeout(200)
            check("상세 시트에서 방문 체크 저장", page.evaluate("(i) => localStorage.getItem('v_' + i)", img_idx) == "1")
            page.click('#sdSheet [data-act="shtoggle"]')
            page.wait_for_timeout(200)
            check("상세 시트에서 방문 해제", page.evaluate("(i) => localStorage.getItem('v_' + i)", img_idx) is None)
            page.click("#sdSheet [data-act='shclose']")
        page.click("#sdClose")
        page.wait_for_timeout(300)
        check("드릴다운 닫으면 지도 화면 복귀", page.is_visible("#view-map"))

        # 9) 유저 랭킹 탭 (서버 미연결 정직 안내 + 내 기록 기준)
        page.click('#tabbar button[data-tab="rank"]')
        page.wait_for_timeout(400)
        check("유저 랭킹 탭 렌더", "유저 랭킹" in page.inner_text("#view-rank h2"))
        check("내 프로필 카드(닉네임 입력) 있음", page.locator("#lbMe .lbme #lbNick").count() == 1)
        notice = page.inner_text("#lbMe .lbnotice") if page.locator("#lbMe .lbnotice").count() else ""
        check("서버 미연결 안내 표시", "서버" in notice and "연결" in notice, notice[:120])
        check("가짜 유저 행 없음", page.locator("#lbBoard .lbrow").count() == 0, page.locator("#lbBoard .lbrow").count())
        board_txt = page.inner_text("#lbBoard")
        check("유저 순위 빈 상태 안내", "서버 연결 전" in board_txt, board_txt[:120])
        check("유저 순위 열 머리글(순위·닉네임·가본 곳·정복률)",
              all(k in board_txt for k in ["순위", "닉네임", "가본 곳", "정복률"]), board_txt[:120])
        check("어댑터 로컬(미연결) 상태", page.evaluate("window.BGLeaderboard.isConnected()") is False)
        adapter_res = page.evaluate("window.BGLeaderboard.fetchTop({limit: 5})")
        check("어댑터 fetchTop → connected false·빈 rows",
              adapter_res.get("connected") is False and adapter_res.get("rows") == [], adapter_res)
        check("내 방문율 순위 17개 시·도", page.locator("#lbSidoRank .lbrow.sido").count() == 17,
              page.locator("#lbSidoRank .lbrow.sido").count())
        check("배지 8개 표시", page.locator("#lbBadges .badge").count() == 8,
              page.locator("#lbBadges .badge").count())
        # 닉네임은 기기에만 저장
        page.fill("#lbNick", "단비")
        page.dispatch_event("#lbNick", "change")
        page.wait_for_timeout(250)
        check("닉네임 localStorage(kt_nick) 저장", page.evaluate("localStorage.getItem('kt_nick')") == "단비")
        check("닉네임 바꿔도 유저 행은 여전히 없음(가짜 없음)", page.locator("#lbBoard .lbrow").count() == 0)
        page.screenshot(path=str(OUT / "08-rank.png"))
        # 시·도 방문율 행 → 드릴다운
        page.locator("#lbSidoRank .lbrow.sido").first.click()
        page.wait_for_timeout(400)
        check("방문율 순위 행 → 시·도 드릴다운", page.is_visible("#view-sido"))
        page.click("#sdClose")
        page.wait_for_timeout(300)

        # 10) 다크 모드
        dark = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                   locale="ko-KR", color_scheme="dark")
        attach_route(dark)
        dp = dark.new_page()
        dp.on("console", lambda m: errors.append(f"dark console.{m.type}: {m.text}") if m.type == "error" else None)
        dp.on("pageerror", lambda e: errors.append(f"dark pageerror: {e}"))
        dp.goto(base + "/index.html", wait_until="networkidle")
        dp.wait_for_timeout(700)
        dp.screenshot(path=str(OUT / "09-map-dark.png"))
        dp.click("#infoOpen")
        dp.wait_for_timeout(250)
        dp.screenshot(path=str(OUT / "10-info-modal-dark.png"))
        bg = dp.evaluate("getComputedStyle(document.body).backgroundColor")
        check("다크 모드 배경 적용", bg not in ("rgb(238, 242, 247)", ""), bg)
        dark.close()

        # 11) 넓은 화면(태블릿/데스크톱)
        wide = browser.new_context(viewport={"width": 1100, "height": 820}, device_scale_factor=1, locale="ko-KR")
        attach_route(wide)
        wp = wide.new_page()
        wp.goto(base + "/index.html", wait_until="networkidle")
        wp.wait_for_timeout(700)
        wp.screenshot(path=str(OUT / "11-wide.png"))
        overflow = wp.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check("넓은 화면 가로 넘침 없음", overflow <= 0, overflow)
        wide.close()

        # 12) 모바일 가로 넘침
        ov = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check("모바일 가로 넘침 없음", ov <= 0, ov)

        ctx.close()
        browser.close()

    srv.shutdown()

    check("콘솔 에러 0건", len(errors) == 0, errors[:5])
    check("실패한 요청 0건", len(failed_requests) == 0, failed_requests[:5])

    report = {
        "checked_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "url": "www/index.html (local http server)",
        "total": len(checks),
        "passed": sum(1 for c in checks if c["ok"]),
        "failed": sum(1 for c in checks if not c["ok"]),
        "console_errors": errors,
        "failed_requests": failed_requests,
        "checks": checks,
    }
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n{report['passed']}/{report['total']} checks passed; console errors: {len(errors)}; failed requests: {len(failed_requests)}")
    print("report:", OUT / "report.json")
    return 0 if report["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
