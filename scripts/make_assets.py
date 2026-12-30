#!/usr/bin/env python3
"""
방방곡곡 앱 아이콘·스플래시·PWA 아이콘 생성 스크립트
=====================================================

www/korea-map.js 의 대한민국 시·도 경계(남한) 좌표로 실제 한반도 실루엣을 그려
Playwright(Chromium)로 렌더링한 뒤 PNG로 저장합니다.

만들어지는 파일
  assets/icon.png             1024x1024  RGB(알파 없음) — App Store 제출용 원본 아이콘
  assets/splash.png           2732x2732  RGB  — 스플래시(밝은 테마)
  assets/splash-dark.png      2732x2732  RGB  — 스플래시(다크 테마)
  assets/capacitor/                 ← @capacitor/assets 가 읽는 폴더 (npm run assets 의 --assetPath)
      icon-only.png           1024x1024  RGB  (= assets/icon.png)
      icon-foreground.png     1024x1024  RGBA(투명 배경) — Android 적응형 아이콘 전경(안전영역 안에 배치)
      icon-background.png     1024x1024  RGB  — Android 적응형 아이콘 배경
      splash.png / splash-dark.png        (= assets/splash.png, assets/splash-dark.png)
  www/icons/icon-192.png      PWA 아이콘
  www/icons/icon-512.png      PWA 아이콘
  www/icons/icon-maskable-512.png  PWA maskable 아이콘(여백 넉넉)
  www/icons/apple-touch-icon.png   180x180 (불투명)

실행 예
  LD_LIBRARY_PATH=/workspace/tmp/pwdeps/x/usr/lib/x86_64-linux-gnu \
  python3 scripts/make_assets.py --font /workspace/tmp/bggg/fonts/DoHyeon-Regular.ttf

--font 에는 제목용 한글 글꼴(Do Hyeon, OFL) 경로를 넘깁니다. 없으면 기본 고딕으로 대체됩니다.
"""
import argparse
import json
import math
import os
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
WWW = ROOT / "www"
ASSETS = ROOT / "assets"
CAPASSETS = ASSETS / "capacitor"      # @capacitor/assets 커스텀 모드 입력 폴더
ICONS = WWW / "icons"

KX = math.cos(math.radians(36.4))   # 경도 보정(위도 36.4° 기준) — 앱 지도와 같은 투영
PIN_CITIES = [
    # (이름, 위도, 경도, 종류)  kind: 'visited'(파랑) / 'unvisited'(노랑)
    ("서울", 37.5665, 126.9780, "visited"),
    ("전주", 35.8242, 127.1480, "unvisited"),
    ("부산", 35.1587, 129.0600, "unvisited"),
]

# 색 — 앱의 선거맵 스타일(흰 땅 · 노랑 미방문 · 파랑 방문)과 같은 색을 씁니다.
C_SEA_1 = "#1B78EA"
C_SEA_2 = "#0E57BE"
C_SEA_3 = "#07327C"
C_SEA_DARK_1 = "#122A52"
C_SEA_DARK_2 = "#0B1B36"
C_SEA_DARK_3 = "#060E1E"
C_YELLOW = "#FACC15"
C_YELLOW_EDGE = "#78350F"
C_BLUE = "#2563EB"
C_WHITE = "#FFFFFF"


def load_rings(map_js_path: Path):
    """korea-map.js → [(prov_name, ring_points[(lon, lat), ...]), ...]"""
    s = map_js_path.read_text(encoding="utf-8")
    data = json.loads(s[s.index("{"):].rstrip().rstrip(";"))
    rings = []
    for p in data["provs"]:
        for r in p["r"]:
            pts = [(r[j], r[j + 1]) for j in range(0, len(r), 2)]
            rings.append((p["n"], pts))
    return rings


def pick_rings(rings, keep_remote_islands=False):
    """아이콘·스플래시용: 멀리 떨어진 서해 섬(백령도·흑산도 등, 경도 125.8 미만)과
    동해 울릉도·독도(경도 130.0 초과)를 빼고 본토+제주+가까운 섬만 남깁니다."""
    if keep_remote_islands:
        return rings
    out = []
    for name, pts in rings:
        cx = sum(p[0] for p in pts) / len(pts)
        if 125.8 <= cx <= 130.0:
            out.append((name, pts))
    return out


class Frame:
    """경위도 → 화면 픽셀 변환기. 실루엣과 핀을 같은 좌표계로 그립니다."""

    def __init__(self, rings, cx, cy, pitch=None, height=None):
        # 투영 좌표(월드) = (lon*KX, -lat)
        self.world = []
        for name, pts in rings:
            self.world.append((name, [(lon * KX, -lat) for lon, lat in pts]))
        xs = [x for _, pts in self.world for x, _ in pts]
        ys = [y for _, pts in self.world for _, y in pts]
        self.minx, self.maxx = min(xs), max(xs)
        self.miny, self.maxy = min(ys), max(ys)
        w, h = self.maxx - self.minx, self.maxy - self.miny
        self.scale = (height / h) if height is not None else (pitch * KX)  # px per world unit
        self.cx, self.cy = cx, cy
        self.front_w = w * self.scale
        self.front_h = h * self.scale
        self.wcx = (self.minx + self.maxx) / 2
        self.wcy = (self.miny + self.maxy) / 2

    def pt(self, lon, lat):
        wx, wy = lon * KX, -lat
        return (self.cx + (wx - self.wcx) * self.scale,
                self.cy + (wy - self.wcy) * self.scale)

    def path_d(self):
        parts = []
        for _, pts in self.world:
            seg = []
            for i, (wx, wy) in enumerate(pts):
                X = self.cx + (wx - self.wcx) * self.scale
                Y = self.cy + (wy - self.wcy) * self.scale
                seg.append(("M" if i == 0 else "L") + f"{X:.1f} {Y:.1f}")
            parts.append(" ".join(seg) + " Z")
        return " ".join(parts)


def pin_svg(x, y, kind, R):
    """꼬리 끝이 (x, y)인 지도 핀. 높이 ≈ 3.15R, 너비 ≈ 2.2R(+테두리)."""
    hx, hy = x, y - 2.05 * R
    d = (
        f"M {x:.1f} {y:.1f} "
        f"C {x - 0.22 * R:.1f} {y - 0.78 * R:.1f} {x - 1.1 * R:.1f} {y - 1.28 * R:.1f} {x - 1.1 * R:.1f} {hy:.1f} "
        f"A {1.1 * R:.1f} {1.1 * R:.1f} 0 1 1 {x + 1.1 * R:.1f} {hy:.1f} "
        f"C {x + 1.1 * R:.1f} {y - 1.28 * R:.1f} {x + 0.22 * R:.1f} {y - 0.78 * R:.1f} {x:.1f} {y:.1f} Z"
    )
    if kind == "visited":
        body = (f'<path d="{d}" fill="{C_BLUE}" stroke="{C_WHITE}" stroke-width="{0.24 * R:.1f}" '
                f'stroke-linejoin="round"/>')
        hole = f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="{0.40 * R:.1f}" fill="{C_WHITE}"/>'
    else:
        body = (f'<path d="{d}" fill="{C_YELLOW}" stroke="{C_YELLOW_EDGE}" stroke-width="{0.17 * R:.1f}" '
                f'stroke-linejoin="round"/>')
        hole = f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="{0.36 * R:.1f}" fill="{C_WHITE}"/>'
    return body + hole


def land_and_pins(rings, target_h=None, target_pitch=None, center=(512, 512), pin_r_ratio=0.072,
                  include_pins=True):
    """실루엣 + 핀 SVG 묶음을 만들고, 핀까지 포함한 내용의 경계 상자를 돌려줍니다.
    target_h: 땅(실루엣) 높이(px)로 크기 지정 / target_pitch: 종횡비 유지한 다른 척도."""
    if target_pitch is None:
        # 먼저 임시 프레임으로 땅 높이 확정
        rings_sel = rings
        xs = [lon * KX for _, pts in rings_sel for lon, _ in pts]
        ys = [-lat for _, pts in rings_sel for _, lat in pts]
        h_world = max(ys) - min(ys)
        target_pitch = target_h / h_world
    fr = Frame(rings, center[0], center[1], pitch=target_pitch)
    R = pin_r_ratio * fr.front_h
    path = fr.path_d()
    pins = []
    bbox = [fr.cx - fr.front_w / 2, fr.cy - fr.front_h / 2, fr.cx + fr.front_w / 2, fr.cy + fr.front_h / 2]
    if include_pins:
        for _, lat, lon, kind in PIN_CITIES:
            px, py = fr.pt(lon, lat)
            pins.append(pin_svg(px, py, kind, R))
            bbox[0] = min(bbox[0], px - 1.1 * R - 0.15 * R)
            bbox[2] = max(bbox[2], px + 1.1 * R + 0.15 * R)
            bbox[1] = min(bbox[1], py - 3.15 * R - 0.15 * R)
            bbox[3] = max(bbox[3], py)
    return fr, path, pins, bbox


def icon_svg(rings, size=1024, bg=True, scale_fit="icon"):
    """아이콘 한 장(1024)을 만듭니다.
    scale_fit='icon': 핀 포함 내용 높이를 화면의 66%로 맞추고 가운데 정렬.
    scale_fit='safe': 내용의 외접원이 반지름 size*0.33(적응형 안전영역) 안에 들어오도록 축소.
    """
    cx = cy = size / 2
    if scale_fit == "safe":
        # 임의 크기로 먼저 그려 내용 경계를 잰 뒤, 외접원 반지름이 안전영역에 맞도록 축소
        fr0, path0, pins0, bb0 = land_and_pins(rings, target_h=600, center=(0, 0))
        rmax = max(math.hypot(x, y) for x in (bb0[0], bb0[2]) for y in (bb0[1], bb0[3]))
        rad = size * 0.325
        k = rad / rmax
        # 내용 중심을 화면 중심으로
        bcx, bcy = (bb0[0] + bb0[2]) / 2, (bb0[1] + bb0[3]) / 2
        tx, ty = cx - bcx * k, cy - bcy * k
        content = (f'<g transform="translate({tx:.2f} {ty:.2f}) scale({k:.5f})">'
                   f'<path d="{path0}" fill="{C_WHITE}" stroke="{C_WHITE}" stroke-width="3" '
                   f'stroke-linejoin="round"/>'
                   f'<g style="filter:drop-shadow(0 12px 14px rgba(3,18,52,.45))">{"".join(pins0)}</g>'
                   f'</g>')
        ring_c = f'<circle cx="{cx}" cy="{cy}" r="{rad:.0f}"/>'
        return scene_svg(size, content, bg=bg, decor=False), None

    # 일반 아이콘: 내용(핀 포함) 높이가 화면의 약 64%가 되게
    fr_tmp, _, _, bb_tmp = land_and_pins(rings, target_h=600, center=(0, 0))
    H_bb = bb_tmp[3] - bb_tmp[1]
    land_h = 600 * (size * 0.665) / H_bb
    fr, path, pins, bb = land_and_pins(rings, target_h=land_h, center=(0, 0))
    bcx, bcy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
    tx, ty = cx - bcx, cy - bcy - size * 0.005
    content = (f'<g transform="translate({tx:.2f} {ty:.2f})">'
               f'<path d="{path}" fill="{C_WHITE}" stroke="{C_WHITE}" stroke-width="{max(2.0, size * 0.0025):.1f}" '
               f'stroke-linejoin="round"/>'
               f'<g style="filter:drop-shadow(0 {size * 0.012:.1f}px {size * 0.014:.1f}px rgba(3,18,52,.45))">'
               f'{"".join(pins)}</g>'
               f'</g>')
    # 실루엣 뒤 옅은 동심원(지도 레이더 느낌)
    ring_c = (f'<circle cx="{cx}" cy="{cy}" r="{size * 0.455:.0f}" fill="none" stroke="#fff" stroke-opacity=".09" stroke-width="2"/>'
              f'<circle cx="{cx}" cy="{cy}" r="{size * 0.365:.0f}" fill="none" stroke="#fff" stroke-opacity=".07" stroke-width="2"/>')
    return scene_svg(size, ring_c + content, bg=bg, decor=True), fr


def scene_svg(size, inner, bg=True, decor=True, dark=False):
    if bg:
        c1, c2, c3 = (C_SEA_DARK_1, C_SEA_DARK_2, C_SEA_DARK_3) if dark else (C_SEA_1, C_SEA_2, C_SEA_3)
        glow = ('rgba(120,180,255,.30)' if dark else 'rgba(120,190,255,.55)')
        bgcss = (f"radial-gradient(120% 95% at 22% 8%, {glow} 0%, rgba(120,190,255,0) 56%),"
                 f"linear-gradient(155deg, {c1} 0%, {c2} 46%, {c3} 100%)")
    else:
        bgcss = "transparent"
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><style>
html,body{{margin:0;padding:0;width:{size}px;height:{size}px;overflow:hidden;background:transparent}}
.scene{{position:relative;width:{size}px;height:{size}px;background:{bgcss};}}
svg{{position:absolute;inset:0;width:{size}px;height:{size}px;display:block}}
</style></head><body><div class="scene">
<svg viewBox="0 0 {size} {size}" width="{size}" height="{size}" xmlns="http://www.w3.org/2000/svg">
{inner}
</svg></div></body></html>"""


def splash_html(rings, size, dark, font_path):
    """스플래시(2732) — 세로 화면 가운데 잘림(CENTER_CROP)에도 다 보이도록
    모든 내용을 가운데 1100px 폭 안에 세로로 쌓습니다."""
    cx = size / 2
    land_h = 930
    fr_tmp, _, _, bb0 = land_and_pins(rings, target_h=600, center=(0, 0))
    H_bb = bb0[3] - bb0[1]
    land_h_fit = 600 * land_h / H_bb
    fr, path, pins, bb = land_and_pins(rings, target_h=land_h_fit, center=(0, 0))
    # 내용 뭉치: 실루엣+핀을 (cx, top+land_h/2) 근처에 놓기
    top = size / 2 - 810          # 위에서부터: 지도 → 제목 → 부제
    bcx, bcy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
    map_cy = top + (bb[3] - bb[1]) / 2
    tx, ty = cx - bcx, map_cy - bcy
    map_g = (f'<g transform="translate({tx:.2f} {ty:.2f})">'
             f'<path d="{path}" fill="{C_WHITE}" stroke="{C_WHITE}" stroke-width="4" stroke-linejoin="round"/>'
             f'<g style="filter:drop-shadow(0 16px 18px rgba(3,18,52,.45))">{"".join(pins)}</g>'
             f'</g>')
    map_bottom = map_cy + (bb[3] - bb[1]) / 2
    title_y = map_bottom + 290
    sub_y = title_y + 165
    legend_y = sub_y + 250
    c1, c2, c3 = (C_SEA_DARK_1, C_SEA_DARK_2, C_SEA_DARK_3) if dark else (C_SEA_1, C_SEA_2, C_SEA_3)
    glow = 'rgba(120,180,255,.28)' if dark else 'rgba(120,190,255,.52)'
    font_face = ""
    if font_path:
        uri = Path(font_path).resolve().as_uri()
        font_face = f"@font-face{{font-family:'BGBGTitle';src:url('{uri}') format('truetype');}}"
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><style>
{font_face}
html,body{{margin:0;padding:0;width:{size}px;height:{size}px;overflow:hidden;background:{c3}}}
.scene{{position:relative;width:{size}px;height:{size}px;overflow:hidden;
  background:radial-gradient(120% 95% at 24% 8%, {glow} 0%, rgba(120,190,255,0) 56%),
             linear-gradient(165deg, {c1} 0%, {c2} 46%, {c3} 100%);}}
svg{{position:absolute;inset:0;width:{size}px;height:{size}px;display:block}}
.title{{position:absolute;left:0;right:0;top:{title_y - 170:.0f}px;height:340px;display:flex;align-items:center;justify-content:center;
  font-family:'BGBGTitle','Noto Sans CJK KR',sans-serif;font-size:268px;line-height:1;color:#fff;letter-spacing:10px;
  text-shadow:0 10px 30px rgba(3,18,52,.35);}}
.sub{{position:absolute;left:0;right:0;top:{sub_y:.0f}px;text-align:center;line-height:1.42;
  font-family:'Noto Sans CJK KR','Noto Sans KR',sans-serif;font-weight:600;font-size:72px;letter-spacing:1px;color:rgba(255,255,255,.95);}}
.sub span{{font-weight:400;font-size:66px;color:rgba(255,255,255,.86);}}
.legend{{position:absolute;left:0;right:0;top:{legend_y:.0f}px;display:flex;justify-content:center;gap:64px;
  font-family:'Noto Sans CJK KR','Noto Sans KR',sans-serif;font-weight:500;font-size:58px;color:rgba(255,255,255,.86);}}
.legend span{{display:inline-flex;align-items:center;gap:20px;}}
.dot{{width:54px;height:54px;border-radius:50%;display:inline-block;box-sizing:border-box}}
.dot.y{{background:{C_YELLOW};border:8px solid {C_YELLOW_EDGE}}}
.dot.b{{background:{C_BLUE};border:8px solid #fff;box-shadow:0 0 0 4px #93C5FD}}
</style></head><body><div class="scene">
<svg viewBox="0 0 {size} {size}" width="{size}" height="{size}" xmlns="http://www.w3.org/2000/svg">
  <circle cx="{cx}" cy="{size * 0.36:.0f}" r="820" fill="none" stroke="#fff" stroke-opacity=".06" stroke-width="3"/>
  <circle cx="{cx}" cy="{size * 0.36:.0f}" r="660" fill="none" stroke="#fff" stroke-opacity=".05" stroke-width="3"/>
  {map_g}
</svg>
<div class="title">방방곡곡</div>
<div class="sub">한국관광공사 TourAPI 관광지 12,820곳<br><span>나만의 대한민국 관광지 지도</span></div>
<div class="legend"><span><i class="dot y"></i>안 가본 곳</span><span><i class="dot b"></i>가본 곳</span></div>
</div></body></html>"""


def shoot(pw, html, out_path, size, transparent=False):
    browser = pw.chromium.launch(args=["--no-sandbox"])
    try:
        ctx = browser.new_context(viewport={"width": size, "height": size}, device_scale_factor=1)
        page = ctx.new_page()
        page.set_content(html, wait_until="load")
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(250)
        tmp = str(out_path) + ".raw.png"
        page.screenshot(path=tmp, omit_background=transparent, clip={"x": 0, "y": 0, "width": size, "height": size})
        ctx.close()
    finally:
        browser.close()
    im = Image.open(tmp)
    if transparent:
        im = im.convert("RGBA")
        im.save(out_path, "PNG", optimize=True)
    else:
        if im.mode != "RGB":
            bg = Image.new("RGB", im.size, (255, 255, 255))
            if im.mode == "RGBA":
                bg.paste(im, mask=im.split()[3])
            else:
                bg = im.convert("RGB")
            im = bg
        im = im.convert("RGB")
        im.save(out_path, "PNG", optimize=True)
    os.remove(tmp)
    return Image.open(out_path)


def resize_rgb(src: Path, out: Path, size: int, resample=Image.LANCZOS):
    im = Image.open(src).convert("RGB")
    im.resize((size, size), resample).save(out, "PNG", optimize=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--font", default=None, help="제목용 한글 폰트(.ttf/.otf). 예: DoHyeon-Regular.ttf")
    args = ap.parse_args()

    ASSETS.mkdir(parents=True, exist_ok=True)
    CAPASSETS.mkdir(parents=True, exist_ok=True)
    ICONS.mkdir(parents=True, exist_ok=True)

    rings_all = load_rings(WWW / "korea-map.js")
    rings = pick_rings(rings_all)
    print(f"rings: {len(rings_all)} → 사용 {len(rings)}")

    with sync_playwright() as pw:
        # 1) 앱 아이콘 (불투명 RGB)
        html_icon, fr = icon_svg(rings, 1024, bg=True, scale_fit="icon")
        im = shoot(pw, html_icon, ASSETS / "icon.png", 1024)
        print("icon.png", im.size, im.mode)
        im.save(CAPASSETS / "icon-only.png", "PNG", optimize=True)

        # 2) Android 적응형: 전경(투명) / 배경
        html_fg, _ = icon_svg(rings, 1024, bg=False, scale_fit="safe")
        shoot(pw, html_fg, CAPASSETS / "icon-foreground.png", 1024, transparent=True)
        # 배경은 그라데이션만: 빈 내용으로 장면 생성
        html_bg = scene_svg(1024, "", bg=True, decor=False)
        shoot(pw, html_bg, CAPASSETS / "icon-background.png", 1024)
        print("adaptive fg/bg done")

        # 3) 스플래시 (밝은/다크)
        shoot(pw, splash_html(rings, 2732, False, args.font), ASSETS / "splash.png", 2732)
        shoot(pw, splash_html(rings, 2732, True, args.font), ASSETS / "splash-dark.png", 2732)
        print("splash done")

    # 4) PWA / 웹 아이콘
    resize_rgb(ASSETS / "icon.png", ICONS / "icon-192.png", 192)
    resize_rgb(ASSETS / "icon.png", ICONS / "icon-512.png", 512)
    resize_rgb(ASSETS / "icon.png", ICONS / "apple-touch-icon.png", 180)
    # maskable: 여백을 더 준 변형(안전영역 원 안에 내용)
    with sync_playwright() as pw:
        html_m, _ = icon_svg(rings, 512, bg=True, scale_fit="safe")
        shoot(pw, html_m, ICONS / "icon-maskable-512.png", 512)

    # capacitor-assets 입력 폴더의 스플래시는 상위 assets/ 와 같은 파일로 동기화
    (CAPASSETS / "splash.png").write_bytes((ASSETS / "splash.png").read_bytes())
    (CAPASSETS / "splash-dark.png").write_bytes((ASSETS / "splash-dark.png").read_bytes())

    for p in [ASSETS / "icon.png", ASSETS / "splash.png", ASSETS / "splash-dark.png",
              CAPASSETS / "icon-only.png", CAPASSETS / "icon-foreground.png",
              CAPASSETS / "icon-background.png", CAPASSETS / "splash.png", CAPASSETS / "splash-dark.png",
              ICONS / "icon-192.png", ICONS / "icon-512.png", ICONS / "icon-maskable-512.png",
              ICONS / "apple-touch-icon.png"]:
        im = Image.open(p)
        print(f"{p.relative_to(ROOT)}  {im.size[0]}x{im.size[1]}  {im.mode}  {p.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()
