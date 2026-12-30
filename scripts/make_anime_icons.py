#!/usr/bin/env python3
"""
한국관광 방방곡곡 — 애니 일러스트 아이콘 리사이즈 스크립트
==========================================================
원본: verification/icon-anime-source.png (1024×1024, AI 생성 애니 스타일 일러스트)

만드는 파일
  assets/icon.png                        1024  RGB   — App Store 제출용 원본
  assets/capacitor/icon-only.png         1024  RGB
  assets/capacitor/icon-foreground.png   1024  RGBA  — Android 적응형 전경(가운데 원형, 바깥 투명)
  assets/capacitor/icon-background.png   1024  RGB   — Android 적응형 배경(하늘색 단색)
  www/icons/icon-512.png                 512
  www/icons/icon-192.png                 192
  www/icons/apple-touch-icon.png         180   RGB(불투명)
  www/icons/icon-maskable-512.png        512   (가운데 84% + 부드러운 하늘 배경 여백)
  docs/icons/*                           ← www/icons 와 같은 파일 복사

실행
  python3 scripts/make_anime_icons.py
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "verification" / "icon-anime-source.png"
WWW_ICONS = ROOT / "www" / "icons"
DOCS_ICONS = ROOT / "docs" / "icons"
ASSETS = ROOT / "assets"
CAPASSETS = ASSETS / "capacitor"


def main():
    src = Image.open(SRC).convert("RGB")
    if src.size != (1024, 1024):
        src = src.resize((1024, 1024), Image.LANCZOS)

    # --- 원본(1024) ---
    src.save(ASSETS / "icon.png", "PNG", optimize=True)
    src.save(CAPASSETS / "icon-only.png", "PNG", optimize=True)

    # --- Android 적응형: 배경 단색 + 전경(가운데 원형, 안전영역 66%) ---
    sky = src.getpixel((30, 30))
    bg = Image.new("RGB", (1024, 1024), sky)
    bg.save(CAPASSETS / "icon-background.png", "PNG", optimize=True)

    d_fg = 700
    fg_small = src.resize((d_fg, d_fg), Image.LANCZOS)
    mask = Image.new("L", (1024, 1024), 0)
    ImageDraw.Draw(mask).ellipse((512 - d_fg // 2, 512 - d_fg // 2, 512 + d_fg // 2, 512 + d_fg // 2), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(1.2))
    fg = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    layer = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    layer.paste(fg_small, (512 - d_fg // 2, 512 - d_fg // 2))
    fg.paste(layer, (0, 0), mask)
    fg.save(CAPASSETS / "icon-foreground.png", "PNG", optimize=True)

    # --- PWA 아이콘 ---
    for size, name in [(512, "icon-512.png"), (192, "icon-192.png")]:
        src.resize((size, size), Image.LANCZOS).save(WWW_ICONS / name, "PNG", optimize=True)
    src.resize((180, 180), Image.LANCZOS).convert("RGB").save(WWW_ICONS / "apple-touch-icon.png", "PNG", optimize=True)

    # --- maskable: 가장자리를 흐린 하늘 배경으로 채우고 가운데 84%를 선명하게 ---
    msize = 512
    soft_bg = src.resize((msize, msize), Image.LANCZOS).filter(ImageFilter.GaussianBlur(46))
    inner = int(msize * 0.84)
    fg2 = src.resize((inner, inner), Image.LANCZOS)
    mk = Image.new("L", (msize, msize), 0)
    off = (msize - inner) // 2
    ImageDraw.Draw(mk).rounded_rectangle((off + 6, off + 6, off + inner - 6, off + inner - 6), radius=72, fill=255)
    mk = mk.filter(ImageFilter.GaussianBlur(16))
    soft_bg.paste(fg2, (off, off), mk.crop((off, off, off + inner, off + inner)))
    soft_bg.save(WWW_ICONS / "icon-maskable-512.png", "PNG", optimize=True)

    # --- docs/icons 동기화 ---
    DOCS_ICONS.mkdir(parents=True, exist_ok=True)
    for p in WWW_ICONS.glob("*.png"):
        (DOCS_ICONS / p.name).write_bytes(p.read_bytes())
    print("icons done:", sorted(p.name for p in WWW_ICONS.glob("*.png")))


if __name__ == "__main__":
    main()
