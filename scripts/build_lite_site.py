#!/usr/bin/env python3
"""
한국관광 방방곡곡 라이트 — index.html 조립 스크립트
=====================================================
- 기존 전체 버전(docs/index.html)의 `<style>` 블록(애니 일러스트 UI)은 그대로 가져오고
  라이트 전용 스타일(lite/lite.css)·본문(scripts/lite_body.html)을 합쳐
  lite/index.html을 만든다. 기존 파일은 읽기만 한다(변경 없음).
- korea-map.js · fonts/ · icons/ 를 lite/ 로 복사해 /lite/ 만으로 동작하게 한다.
- 이어서 docs/lite/ (GitHub Pages 배포 폴더)로 lite/ 파일을 복사한다.

실행: python3 scripts/build_lite_site.py
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
LITE = ROOT / "lite"
DEPLOY = DOCS / "lite"

HEAD = """<!doctype html>
<html lang="ko" data-wide>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>한국관광 방방곡곡 라이트</title>
<meta name="description" content="한국관광 방방곡곡 라이트 — 2025~2026 한국관광 100선과 지역 대표 명소 291곳. 안 가본 곳은 노랑, 가본 곳은 파랑으로 채우는 나만의 대한민국 관광지 방문 지도.">
<meta name="theme-color" content="#FFFBF2" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#1A2035" media="(prefers-color-scheme: dark)">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<meta name="apple-mobile-web-app-title" content="방방곡곡 라이트">
<meta name="mobile-web-app-capable" content="yes">
<link rel="preload" href="fonts/Jua-Regular.woff2" as="font" type="font/woff2" crossorigin>
<link rel="manifest" href="manifest.json">
<link rel="apple-touch-icon" sizes="180x180" href="icons/apple-touch-icon.png">
<link rel="icon" type="image/png" sizes="192x192" href="icons/icon-192.png">
<link rel="icon" type="image/png" sizes="512x512" href="icons/icon-512.png">
"""


def main() -> int:
    full = (DOCS / "index.html").read_text(encoding="utf-8")
    m = re.search(r"<style>(.*?)</style>", full, re.S)
    if not m:
        raise SystemExit("docs/index.html에서 <style> 블록을 찾지 못했습니다")
    base_css = m.group(1)

    body = (ROOT / "scripts" / "lite_body.html").read_text(encoding="utf-8")
    html = (
        HEAD
        + "<style>" + base_css + "</style>\n"
        + '<link rel="stylesheet" href="lite.css">\n'
        + "</head>\n<body>\n\n"
        + body
    )
    (LITE / "index.html").write_text(html, encoding="utf-8")

    # 정적 자원 복사 (기존 풀버전 파일은 그대로, lite 안에 독립 사본)
    shutil.copy2(DOCS / "korea-map.js", LITE / "korea-map.js")
    for sub in ("fonts", "icons"):
        dst = LITE / sub
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(DOCS / sub, dst)

    # GitHub Pages 배포 폴더(docs/lite)로 복사
    if DEPLOY.exists():
        shutil.rmtree(DEPLOY)
    DEPLOY.mkdir(parents=True)
    for p in LITE.iterdir():
        if p.is_file():
            shutil.copy2(p, DEPLOY / p.name)
    for sub in ("fonts", "icons"):
        shutil.copytree(LITE / sub, DEPLOY / sub)

    files = sorted(str(p.relative_to(ROOT)) for p in LITE.rglob("*") if p.is_file())
    print("lite/index.html 작성 완료 —", len(html), "bytes")
    print("lite/ 파일:", ", ".join(f.replace("lite/", "") for f in files if "/" not in f.replace("lite/", "")))
    print("docs/lite/ 배포 복사 완료")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
