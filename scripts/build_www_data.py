#!/usr/bin/env python3
"""
data/korservice2_spots.json → www/spots.js (앱이 읽는 window.KT) 빌드 스크립트
==========================================================================
- 입력: data/korservice2_spots.json (fetch_tourapi.py 산출물)
- 출력: www/spots.js
    window.KT = {
      sido: [17개 시·도],
      gu: [[시·군·구명, 시·도idx], ...],
      meta: {source, source_url, license, fetched_at, spots_count, ...},
      spots: [[관광지명, guIdx, 위도, 경도, contentid, 주소, firstimage, cpyrhtDivCd, 전화], ...]
    }
- 서비스키 등 비밀값은 전혀 포함하지 않습니다.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
WWW_DIR = ROOT / "www"


def main() -> int:
    src = DATA_DIR / "korservice2_spots.json"
    if not src.exists():
        print("ERROR: data/korservice2_spots.json 이 없습니다. 먼저 scripts/fetch_tourapi.py 를 실행하세요.", file=sys.stderr)
        return 2
    d = json.loads(src.read_text(encoding="utf-8"))
    meta = d["meta"]
    spots = []
    for s in d["spots"]:
        spots.append([
            s["title"],
            s["gu_idx"],
            s["lat"],
            s["lon"],
            s["contentid"],
            s.get("addr1", "") + (" " + s.get("addr2", "") if s.get("addr2") else ""),
            s.get("firstimage", ""),
            s.get("cpyrhtDivCd", ""),
            s.get("tel", ""),
        ])

    kt = {
        "sido": d["sido"],
        "gu": d["gu"],
        "meta": {
            "source": meta.get("source", ""),
            "source_url": meta.get("source_url", ""),
            "license": meta.get("license", ""),
            "contentTypeId": meta.get("contentTypeId", 12),
            "contentType": meta.get("contentType", "관광지"),
            "fetched_at": meta.get("fetched_at", ""),
            "api_total_count": meta.get("api_total_count", 0),
            "spots_count": len(spots),
            "rejected_count": meta.get("rejected_count", 0),
            "with_image": meta.get("with_image", 0),
            "without_image": meta.get("without_image", 0),
            "cpyrht_distribution": meta.get("cpyrht_distribution", {}),
        },
        "spots": spots,
    }

    header = (
        "/* 방방곡곡 — 한국관광공사 TourAPI KorService2 (국문 관광정보 서비스_GW) 관광지 데이터\n"
        f"   공공데이터포털 data.go.kr/data/15101578/openapi.do · 이용허락범위 제한 없음 · 수집 {meta.get('fetched_at','')}\n"
        f"   {len(spots):,}곳 · [관광지명, 시군구idx, 위도, 경도, contentid, 주소, firstimage, cpyrhtDivCd, 전화]\n"
        "   사진 저작권: cpyrhtDivCd Type1=공공누리 제1유형(출처표시), Type3=제3유형(출처표시·변경금지) */\n"
    )
    out = header + "window.KT = " + json.dumps(kt, ensure_ascii=False, separators=(",", ":")) + ";\n"
    (WWW_DIR / "spots.js").write_text(out, encoding="utf-8")
    print(f"www/spots.js 생성: {len(spots):,}곳 · {len(out)/1024/1024:.2f} MB · 시군구 {len(d['gu'])}개")
    return 0


if __name__ == "__main__":
    sys.exit(main())
