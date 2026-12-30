#!/usr/bin/env python3
"""
한국관광공사 TourAPI `KorService2` (국문 관광정보 서비스_GW) 수집 스크립트
========================================================================
- 공공데이터포털 OpenAPI `areaBasedList2` 에서 contentTypeId=12(관광지) 전체를
  페이지당 500건씩 순차 호출해 수집합니다.
- 서비스키는 환경변수 `DATA_GO_KR_API_KEY` 로만 읽으며, 어떤 파일·로그·표준출력에도
  키 값을 남기지 않습니다.
- 결과
    data/korservice2_spots.json   : 정제된 관광지 목록 + 메타(수집 시각·건수·분포)
    data/rejected_spots.json      : 좌표 없음/비정상 등으로 지도에서 제외한 항목(투명 기록)
    data/tourapi_report.json      : 수집·검증 요약 보고서
- 지역 매핑
    2026년 개편된 법정동코드(lDongRegnCd)와 "전남광주통합특별시" 주소를 앱의
    17개 시·도(광주광역시/전라남도 분리 유지)와 시·군·구로 변환합니다.
- 라이선스: 공공데이터포털 「한국관광공사_국문 관광정보 서비스_GW」
  data.go.kr/data/15101578/openapi.do — 이용허락범위: 제한 없음
  (사진은 cpyrhtDivCd: Type1=공공누리 제1유형 출처표시, Type3=제3유형 출처표시·변경금지)

실행
  DATA_GO_KR_API_KEY=... python3 scripts/fetch_tourapi.py
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)

BASE_URL = "https://apis.data.go.kr/B551011/KorService2/areaBasedList2"
CONTENT_TYPE_ID = 12  # 관광지
NUM_OF_ROWS = 500
SLEEP_SEC = 0.18
MAX_RETRY = 5

KST = timezone(timedelta(hours=9))

# 앱(korea-map.js / 지도 17개 광역단체) 기준 시·도 순서
SIDO = [
    "서울특별시", "부산광역시", "대구광역시", "인천광역시", "광주광역시",
    "대전광역시", "울산광역시", "세종특별자치시", "경기도", "강원특별자치도",
    "충청북도", "충청남도", "전북특별자치도", "전라남도", "경상북도",
    "경상남도", "제주특별자치도",
]
SIDO_IDX = {name: i for i, name in enumerate(SIDO)}

# 주소 첫 토큰(약칭 포함) → 시·도 인덱스
PREFIX_TO_SIDO = {
    "서울특별시": 0, "서울": 0,
    "부산광역시": 1, "부산": 1,
    "대구광역시": 2, "대구": 2,
    "인천광역시": 3, "인천": 3,
    "광주광역시": 4, "광주": 4,
    "대전광역시": 5, "대전": 5,
    "울산광역시": 6, "울산": 6,
    "세종특별자치시": 7, "세종": 7,
    "경기도": 8, "경기": 8,
    "강원특별자치도": 9, "강원도": 9, "강원": 9,
    "충청북도": 10, "충북": 10,
    "충청남도": 11, "충남": 11,
    "전북특별자치도": 12, "전라북도": 12, "전북": 12,
    "전라남도": 13, "전남": 13,
    "경상북도": 14, "경북": 14,
    "경상남도": 15, "경남": 15,
    "제주특별자치도": 16, "제주도": 16, "제주": 16,
}
# 2026년 행정통합: 전남광주통합특별시 → 광주 5개 자치구는 광주광역시(4), 나머지는 전라남도(13)
GWANGJU_GU = {"동구", "서구", "남구", "북구", "광산구"}
MERGED_JEONNAM_GWANGJU = "전남광주통합특별시"

# 법정동코드 앞자리 → 시·도 (2026년 기준 데이터에서 확인된 코드 + 기존 코드 모두 수용)
LDONG_TO_SIDO = {
    "11": 0,   # 서울특별시
    "26": 1,   # 부산광역시
    "27": 2,   # 대구광역시
    "28": 3,   # 인천광역시
    "12": -1,  # 전남광주통합특별시 (주소/구 이름으로 광주·전남 분리)
    "29": 4, "24": 4,  # 광주광역시(구 코드 호환)
    "30": 5,   # 대전광역시
    "31": 6,   # 울산광역시
    "36": 7,   # 세종특별자치시
    "41": 8,   # 경기도
    "42": 9, "51": 9,  # 강원특별자치도
    "43": 10,  # 충청북도
    "44": 11,  # 충청남도
    "45": 12, "52": 12,  # 전북특별자치도
    "46": -1,  # 전라남도 → 주소/구로 광주 분리
    "47": 14,  # 경상북도
    "48": 15,  # 경상남도
    "50": 16,  # 제주특별자치도
}

GU_SUFFIX = ("구", "시", "군")


def get_key() -> str:
    key = os.environ.get("DATA_GO_KR_API_KEY", "").strip()
    if not key:
        print("ERROR: 환경변수 DATA_GO_KR_API_KEY 가 없습니다.", file=sys.stderr)
        sys.exit(2)
    return key


def scrub(text: str, key: str) -> str:
    if key:
        text = text.replace(key, "***").replace(urllib.parse.quote(key, safe=""), "***")
    return text


def fetch_page(key: str, page_no: int, num_rows: int = NUM_OF_ROWS) -> dict:
    params = {
        "serviceKey": key,
        "pageNo": str(page_no),
        "numOfRows": str(num_rows),
        "MobileOS": "ETC",
        "MobileApp": "Bangbanggokgok",
        "_type": "json",
        "contentTypeId": str(CONTENT_TYPE_ID),
    }
    url = BASE_URL + "?" + urllib.parse.urlencode(params, safe="")
    last_err = None
    for attempt in range(1, MAX_RETRY + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Bangbanggokgok/1.0 data-build"})
            with urllib.request.urlopen(req, timeout=45) as resp:
                raw = resp.read().decode("utf-8", "replace")
            data = json.loads(raw)
            header = data.get("response", {}).get("header", {})
            code = str(header.get("resultCode", ""))
            if code != "0000":
                raise RuntimeError(f"API resultCode={code} msg={header.get('resultMsg')}")
            return data["response"]["body"]
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:400]
            last_err = f"HTTP {e.code} {scrub(body, key)}"
        except Exception as e:  # noqa: BLE001
            last_err = f"{type(e).__name__}: {scrub(str(e), key)}"
        if attempt < MAX_RETRY:
            wait = min(30, 2.0 * attempt)
            print(f"  page {page_no} 재시도 {attempt}/{MAX_RETRY - 1} ({last_err}) — {wait:.1f}s 대기")
            time.sleep(wait)
    raise RuntimeError(f"page {page_no} 수집 실패: {last_err}")


def parse_region(addr1: str, l_dong_regn: str, extra_text: str = ""):
    """주소·법정동코드에서 (sido_idx, gu_name)을 계산한다. 반환: (sido_idx | None, gu | None, how)"""
    addr = (addr1 or "").strip()
    tokens = addr.split()
    sido_idx = None
    gu = None
    how = ""

    if tokens:
        head = tokens[0]
        if head == MERGED_JEONNAM_GWANGJU:
            # 광주 5개 자치구면 광주광역시, 아니면 전라남도
            cand = tokens[1] if len(tokens) > 1 else ""
            if cand in GWANGJU_GU:
                sido_idx = 4
                gu = cand
            else:
                sido_idx = 13
                gu = cand if cand.endswith(GU_SUFFIX) else None
            how = "addr1:전남광주통합"
        elif head in PREFIX_TO_SIDO:
            sido_idx = PREFIX_TO_SIDO[head]
            how = "addr1"
            if len(tokens) > 1 and tokens[1].endswith(GU_SUFFIX):
                gu = tokens[1]

    if sido_idx is None and l_dong_regn:
        mapped = LDONG_TO_SIDO.get(str(l_dong_regn))
        if mapped is not None and mapped >= 0:
            sido_idx = mapped
            how = "ldong"
        elif mapped == -1:
            # 통합특별시/전남 코드인데 주소가 없으면 구 이름으로 판별 시도
            for t in tokens[1:3]:
                if t in GWANGJU_GU:
                    sido_idx = 4
                    how = "ldong:광주구"
                    break
            if sido_idx is None:
                sido_idx = 13
                how = "ldong:전남"
    if gu is None:
        # addr2 나 주소 토큰에서 ~시/~군/~구 찾기 (시도 약칭 뒤에 바로 시·군·구가 오는 주소 포함)
        cand_tokens = []
        if tokens and tokens[0] not in PREFIX_TO_SIDO and tokens[0] != MERGED_JEONNAM_GWANGJU:
            cand_tokens.append(tokens[0])
        cand_tokens += tokens[1:3] + (extra_text or "").split()[:2]
        for t in cand_tokens:
            if t.endswith(GU_SUFFIX) and len(t) <= 10:
                gu = t
                break

    if sido_idx is None:
        return None, gu, "unmapped"
    # 세종특별자치시는 자치구가 없으므로 시 이름 자체를 구로 쓴다
    if sido_idx == 7 and not gu:
        gu = SIDO[7]
    if not gu:
        gu = "기타"
    return sido_idx, gu, how


def valid_coord(lat: float, lon: float) -> bool:
    # 대한민국 영토 범위(백령도·마라도·독도·울릉도 포함)
    return 33.0 <= lat <= 39.0 and 124.0 <= lon <= 132.5


def main() -> int:
    key = get_key()
    started = datetime.now(KST)
    print("TourAPI KorService2 (contentTypeId=12 관광지) 수집 시작 — 페이지당", NUM_OF_ROWS, "건")

    first = fetch_page(key, 1)
    total_count = int(first.get("totalCount") or 0)
    total_pages = (total_count + NUM_OF_ROWS - 1) // NUM_OF_ROWS if total_count else 0
    print(f"totalCount={total_count:,} → {total_pages}페이지")

    items = list(first.get("items", {}).get("item", []) or [])
    for page in range(2, total_pages + 1):
        time.sleep(SLEEP_SEC)
        body = fetch_page(key, page)
        batch = body.get("items", {}).get("item", []) or []
        if isinstance(batch, dict):
            batch = [batch]
        items.extend(batch)
        if page % 5 == 0 or page == total_pages:
            print(f"  {page}/{total_pages} 페이지 — 누적 {len(items):,}건")

    fetched_at = datetime.now(KST)
    print(f"수집 완료: 원시 {len(items):,}건 (API totalCount {total_count:,}) — {started.strftime('%H:%M:%S')}~{fetched_at.strftime('%H:%M:%S')}")

    # contentid 중복 제거(페이지 경계에서 중복·변동 가능)
    by_id = {}
    dup_count = 0
    for it in items:
        cid = str(it.get("contentid") or "").strip()
        if not cid:
            continue
        if cid in by_id:
            dup_count += 1
            continue
        by_id[cid] = it

    rejected = []
    parsed = []
    region_counter = Counter()
    cpyr_counter = Counter()
    img_count = 0
    no_img = 0

    for cid, it in by_id.items():
        title = (it.get("title") or "").strip()
        addr1 = (it.get("addr1") or "").strip()
        addr2 = (it.get("addr2") or "").strip()
        l_dong = str(it.get("lDongRegnCd") or "").strip()
        sido_idx, gu, how = parse_region(addr1, l_dong, addr2)
        region_counter[how] += 1

        # 좌표
        raw_x = str(it.get("mapx") or "").strip()  # 경도
        raw_y = str(it.get("mapy") or "").strip()  # 위도
        if not raw_x or not raw_y:
            rejected.append({"contentid": cid, "title": title, "reason": "missing_coord", "addr1": addr1})
            continue
        try:
            lon = float(raw_x)
            lat = float(raw_y)
        except ValueError:
            rejected.append({"contentid": cid, "title": title, "reason": "invalid_coord", "addr1": addr1,
                             "mapx": raw_x, "mapy": raw_y})
            continue
        if not valid_coord(lat, lon):
            # 가끔 mapx/mapy가 뒤바뀐 경우를 보정 시도
            if valid_coord(lon, lat):
                lat, lon = lon, lat
            else:
                rejected.append({"contentid": cid, "title": title, "reason": "out_of_korea_bounds", "addr1": addr1,
                                 "mapx": raw_x, "mapy": raw_y})
                continue

        if sido_idx is None:
            rejected.append({"contentid": cid, "title": title, "reason": "unmapped_region", "addr1": addr1,
                             "mapx": raw_x, "mapy": raw_y})
            continue

        img = (it.get("firstimage") or "").strip()
        img2 = (it.get("firstimage2") or "").strip()
        cpyrht = (it.get("cpyrhtDivCd") or "").strip()
        if img:
            img_count += 1
            cpyr_counter[cpyrht or "(blank)"] += 1
        else:
            no_img += 1

        parsed.append({
            "contentid": cid,
            "title": title,
            "sido_idx": sido_idx,
            "gu": gu,
            "lat": round(lat, 6),
            "lon": round(lon, 6),
            "addr1": addr1,
            "addr2": addr2,
            "tel": (it.get("tel") or "").strip(),
            "firstimage": img,
            "firstimage2": img2,
            "cpyrhtDivCd": cpyrht,
            "modifiedtime": str(it.get("modifiedtime") or ""),
            "lDongRegnCd": l_dong,
            "lDongSignguCd": str(it.get("lDongSignguCd") or "").strip(),
            "legal_gu_code": str(it.get("lDongSignguCd") or "").strip(),
        })

    # 시·군·구명이 비어 '기타'인 항목은 같은 법정동 시군구코드의 다른 관광지 이름으로 보완
    code_to_gu = {}
    for p in parsed:
        if p["gu"] != "기타" and p.get("lDongSignguCd"):
            key = (p["lDongRegnCd"], p["lDongSignguCd"])
            code_to_gu.setdefault(key, Counter())[p["gu"]] += 1
    code_to_gu = {k: v.most_common(1)[0][0] for k, v in code_to_gu.items()}
    filled_by_code = 0
    for p in parsed:
        if p["gu"] == "기타" and p.get("lDongSignguCd"):
            g = code_to_gu.get((p["lDongRegnCd"], p["lDongSignguCd"]))
            if g:
                p["gu"] = g
                filled_by_code += 1
    region_counter["signgu_code_fill"] = filled_by_code

    # 시·도 / 시·군·구 인덱스 구성 (시·도 순 → 구 이름 가나다)
    gu_set = {(p["gu"], p["sido_idx"]) for p in parsed}
    gu_list = sorted(gu_set, key=lambda x: (x[1], x[0]))
    gu_idx = {g: i for i, g in enumerate(gu_list)}
    for p in parsed:
        p["gu_idx"] = gu_idx[(p["gu"], p["sido_idx"])]

    # 정렬: 시·도 → 시·군·구 → 이름 (입장객 통계가 결합되면 build 단계에서 통계순으로 재정렬)
    parsed.sort(key=lambda p: (p["sido_idx"], gu_idx[(p["gu"], p["sido_idx"])], p["title"], p["contentid"]))

    sido_dist = Counter(SIDO[p["sido_idx"]] for p in parsed)
    gu_top = Counter((SIDO[p["sido_idx"]], p["gu"]) for p in parsed).most_common(15)

    meta = {
        "source": "한국관광공사 TourAPI KorService2 (국문 관광정보 서비스_GW) areaBasedList2",
        "source_url": "https://www.data.go.kr/data/15101578/openapi.do",
        "contentTypeId": CONTENT_TYPE_ID,
        "contentType": "관광지",
        "license": "이용허락범위 제한 없음 (공공데이터포털)",
        "fetched_at": fetched_at.isoformat(timespec="seconds"),
        "api_total_count": total_count,
        "raw_items": len(items),
        "deduped": len(by_id),
        "duplicate_items": dup_count,
        "spots_count": len(parsed),
        "rejected_count": len(rejected),
        "with_image": img_count,
        "without_image": no_img,
        "cpyrht_distribution": dict(cpyr_counter),
        "sido_distribution": [sido_dist.get(s, 0) for s in SIDO],
        "gu_count": len(gu_list),
    }

    out = {
        "meta": meta,
        "sido": SIDO,
        "gu": [[name, sido] for name, sido in gu_list],
        "spots": parsed,
    }
    (DATA_DIR / "korservice2_spots.json").write_text(
        json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (DATA_DIR / "rejected_spots.json").write_text(
        json.dumps({
            "count": len(rejected),
            "by_reason": dict(Counter(r["reason"] for r in rejected)),
            "items": rejected,
        }, ensure_ascii=False, indent=2), encoding="utf-8")

    report = {
        **meta,
        "started_at": started.isoformat(timespec="seconds"),
        "rejected_by_reason": dict(Counter(r["reason"] for r in rejected)),
        "region_match_methods": dict(region_counter),
        "gu_count": len(gu_list),
        "top_gu": [{"sido": s, "gu": g, "count": c} for (s, g), c in gu_top],
        "sido_distribution": {SIDO[i]: sido_dist.get(SIDO[i], 0) for i in range(17)},
        "top_rejected": rejected[:30],
    }
    (DATA_DIR / "tourapi_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"정제 완료: {len(parsed):,}곳 (제외 {len(rejected):,}곳) · 시군구 {len(gu_list)}개 · 사진 {img_count:,}곳")
    for i, s in enumerate(SIDO):
        print(f"  {s}: {sido_dist.get(s, 0):,}")
    if rejected:
        print("제외 사유:", dict(Counter(r["reason"] for r in rejected)))
    print("저장:", DATA_DIR / "korservice2_spots.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
