#!/usr/bin/env python3
"""
한국관광 방방곡곡 라이트 — TourAPI KorService2 공식 상세 정보 수집
===================================================================
- data/lite_selection.json 에 정리한 291곳(100선 구성 명소 146 + 지역 대표 145)에 대해
  KorService2 `detailCommon2`(개요·홈페이지·전화·주소·사진)와 `detailIntro2`(이용시간·휴무일·
  주차·문의·체험·요금·반려동물·유모차 등)를 수집한다.
- areaBasedList2(관광지)에 없어 API 보강 목록(API_ADDED)에 적은 16곳은 `searchKeyword2`로
  먼저 찾아 기본 정보를 확보한다.
- 서비스키는 환경변수 DATA_GO_KR_API_KEY 로만 읽고, 어떤 파일·로그에도 값을 남기지 않는다.
- 이미 받은 응답은 data/detail_cache_lite.json (검색은 data/lite_search_cache.json)에 캐시해
  중복 호출하지 않는다. 요청은 순차적으로, 실패 시 최대 2회 재시도.
- 결과
    data/korservice2_lite_spots.json  : 정제 데이터(메타·시도·시군구·관광지 291곳)
    lite/spots-lite.js                : 앱이 읽는 window.KT_LITE 스크립트

실행
  DATA_GO_KR_API_KEY=... python3 scripts/fetch_lite_details.py
"""
from __future__ import annotations

import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
LITE = ROOT / "lite"

API_BASE = "https://apis.data.go.kr/B551011/KorService2/"
SLEEP_SEC = 0.12
MAX_RETRY = 3  # 최초 1회 + 재시도 2회
KST = timezone(timedelta(hours=9))

SIDO = [
    "서울특별시", "부산광역시", "대구광역시", "인천광역시", "광주광역시",
    "대전광역시", "울산광역시", "세종특별자치시", "경기도", "강원특별자치도",
    "충청북도", "충청남도", "전북특별자치도", "전라남도", "경상북도",
    "경상남도", "제주특별자치도",
]
PREFIX_TO_SIDO = {
    "서울특별시": 0, "서울": 0, "부산광역시": 1, "부산": 1, "대구광역시": 2, "대구": 2,
    "인천광역시": 3, "인천": 3, "광주광역시": 4, "광주": 4, "대전광역시": 5, "대전": 5,
    "울산광역시": 6, "울산": 6, "세종특별자치시": 7, "세종": 7, "경기도": 8, "경기": 8,
    "강원특별자치도": 9, "강원도": 9, "강원": 9, "충청북도": 10, "충북": 10,
    "충청남도": 11, "충남": 11, "전북특별자치도": 12, "전라북도": 12, "전북": 12,
    "전라남도": 13, "전남": 13, "경상북도": 14, "경북": 14, "경상남도": 15, "경남": 15,
    "제주특별자치도": 16, "제주도": 16, "제주": 16,
}
GWANGJU_GU = {"동구", "서구", "남구", "북구", "광산구"}
MERGED = "전남광주통합특별시"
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


_calls = Counter()


def call_api(key: str, endpoint: str, params: dict) -> list[dict]:
    """KorService2 JSON 호출 → item 목록. 실패 시 최대 2회 재시도."""
    q = {
        "serviceKey": key,
        "MobileOS": "ETC",
        "MobileApp": "Bangbanggokgok",
        "_type": "json",
        "pageNo": "1",
        "numOfRows": "10",
    }
    q.update(params)
    url = API_BASE + endpoint + "?" + urllib.parse.urlencode(q, safe="")
    last_err = None
    for attempt in range(1, MAX_RETRY + 1):
        _calls[endpoint] += 1
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Bangbanggokgok/1.0 lite-data-build"})
            with urllib.request.urlopen(req, timeout=40) as resp:
                raw = resp.read().decode("utf-8", "replace")
            data = json.loads(raw)
            if "response" not in data:
                raise RuntimeError(f"API {data.get('resultCode')} {str(data.get('resultMsg'))[:120]}")
            header = data["response"].get("header", {})
            code = str(header.get("resultCode", ""))
            if code != "0000":
                raise RuntimeError(f"API resultCode={code} msg={str(header.get('resultMsg'))[:120]}")
            body = data["response"].get("body", {}) or {}
            items = (body.get("items") or {}).get("item", []) if body.get("items") else []
            if isinstance(items, dict):
                items = [items]
            return items or []
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:300]
            last_err = f"HTTP {e.code} {scrub(body, key)}"
        except Exception as e:  # noqa: BLE001
            last_err = f"{type(e).__name__}: {scrub(str(e), key)}"
        if attempt < MAX_RETRY:
            wait = min(20, 1.5 * attempt)
            print(f"    재시도 {attempt}/{MAX_RETRY - 1} ({last_err}) — {wait:.1f}s 대기")
            time.sleep(wait)
    raise RuntimeError(f"{endpoint} 수집 실패(contentId={params.get('contentId', params.get('keyword'))}): {last_err}")


def clean_text(s) -> str:
    if s is None:
        return ""
    s = str(s)
    if not s.strip():
        return ""
    s = html.unescape(s)
    s = re.sub(r"(?i)<br\s*/?>", "\n", s)
    s = re.sub(r"(?i)</(p|div|li|tr)\s*>", "\n", s)
    s = re.sub(r"(?i)<li[^>]*>", "- ", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s)
    s = s.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ").replace("\u200b", "")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in s.split("\n")]
    out: list[str] = []
    for ln in lines:
        if not ln:
            if out and out[-1] != "":
                out.append("")
        else:
            out.append(ln)
    while out and out[-1] == "":
        out.pop()
    return "\n".join(out).strip()


def clean_url(s) -> str:
    if not s:
        return ""
    s = html.unescape(str(s)).strip()
    m = re.search(r'href\s*=\s*["\']([^"\']+)["\']', s, re.I)
    cand = m.group(1).strip() if m else s
    if re.match(r"^https?://", cand, re.I):
        return cand
    return ""


def pick(d: dict, *keys: str) -> str:
    for k in keys:
        v = d.get(k)
        if v is None:
            continue
        v = clean_text(v)
        if v:
            return v
    return ""


def parse_region(addr1: str):
    addr = (addr1 or "").strip()
    tokens = addr.split()
    sido_idx = None
    gu = None
    if tokens:
        head = tokens[0]
        if head == MERGED:
            cand = tokens[1] if len(tokens) > 1 else ""
            if cand in GWANGJU_GU:
                sido_idx, gu = 4, cand
            else:
                sido_idx, gu = 13, (cand if cand.endswith(GU_SUFFIX) else None)
        elif head in PREFIX_TO_SIDO:
            sido_idx = PREFIX_TO_SIDO[head]
            if len(tokens) > 1 and tokens[1].endswith(GU_SUFFIX):
                gu = tokens[1]
    if sido_idx is None:
        raise RuntimeError(f"지역 판별 실패: {addr}")
    if sido_idx == 7 and not gu:
        gu = SIDO[7]
    if not gu:
        gu = "기타"
    return sido_idx, gu


def norm_info(intro: dict) -> dict:
    """contentTypeId별 detailIntro2 필드를 라이트 앱 공통 항목으로 정리."""
    info = {
        "hours": pick(intro, "usetime", "usetimeculture", "usetimeleports", "opentime"),
        "off": pick(intro, "restdate", "restdateculture", "restdateleports", "restdateshopping"),
        "park": pick(intro, "parking", "parkingculture", "parkingleports", "parkingshopping",
                     "parkingfee", "parkingfeeleports", "parkingfeeleports"),
        "tel": pick(intro, "infocenter", "infocenterculture", "infocenterleports", "infocentershopping"),
        "exp": pick(intro, "expguide", "expguideculture", "expguideleports"),
        "fee": pick(intro, "usefee", "usefeeleports"),
        "spend": pick(intro, "spendtime", "spendtimeculture", "spendtimeleports"),
        "pet": pick(intro, "chkpet", "chkpetculture", "chkpetleports", "chkpetshopping"),
        "baby": pick(intro, "chkbabycarriage", "chkbabycarriageculture", "chkbabycarriageleports", "chkbabycarriageshopping"),
        "sale": pick(intro, "saleitem"),
        "restroom": pick(intro, "restroom"),
        "dist": pick(intro, "distance"),
        "sched": pick(intro, "schedule"),
        "taketime": pick(intro, "taketime"),
        "theme": pick(intro, "theme"),
        "opendate": pick(intro, "opendate"),
    }
    return {k: v for k, v in info.items() if v}


def atomic_write(path: Path, text: str):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def main() -> int:
    key = get_key()
    started = datetime.now(KST)

    sel = json.loads((DATA / "lite_selection.json").read_text(encoding="utf-8"))
    src = json.loads((DATA / "korservice2_spots.json").read_text(encoding="utf-8"))
    by_cid = {str(s["contentid"]): s for s in src["spots"]}
    api_added = sel["api_added"]

    search_cache_path = DATA / "lite_search_cache.json"
    search_cache = json.loads(search_cache_path.read_text(encoding="utf-8")) if search_cache_path.exists() else {}
    cache_path = DATA / "detail_cache_lite.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}

    # 1) API 보강 명소: searchKeyword2 (캐시 우선)
    api_items: dict[str, dict] = {}
    for cid, kw in api_added.items():
        if cid in by_cid:
            continue  # 이미 areaBasedList2 데이터에 있으면 그대로 사용
        if kw not in search_cache:
            print(f"  searchKeyword2 '{kw}'")
            items = call_api(key, "searchKeyword2", {"keyword": kw, "numOfRows": "10"})
            search_cache[kw] = items
            atomic_write(search_cache_path, json.dumps(search_cache, ensure_ascii=False))
            time.sleep(SLEEP_SEC)
        hit = None
        for it in search_cache[kw]:
            if str(it.get("contentid")) == cid:
                hit = it
                break
        if not hit:
            raise RuntimeError(f"searchKeyword2 '{kw}' 결과에서 contentId {cid} 를 찾지 못했습니다")
        api_items[cid] = hit
    print(f"API 보강 명소 확보: {len(api_items)}곳 (호출 누적 {sum(_calls.values())}회)")

    # 2) 상세 정보 수집 (detailCommon2 + detailIntro2) — 캐시에 없을 때만 호출
    spots_meta = sel["spots"]
    for n, sp in enumerate(spots_meta, 1):
        cid = sp["contentid"]
        local = by_cid.get(cid)
        api_it = api_items.get(cid)
        ct = str((api_it or {}).get("contenttypeid") or "12")
        entry = cache.get(cid) or {}
        changed = False
        if not entry.get("common"):
            items = call_api(key, "detailCommon2", {"contentId": cid})
            entry["common"] = items[0] if items else {}
            changed = True
            time.sleep(SLEEP_SEC)
        if not entry.get("intro"):
            items = call_api(key, "detailIntro2", {"contentId": cid, "contentTypeId": ct})
            entry["intro"] = items[0] if items else {}
            changed = True
            time.sleep(SLEEP_SEC)
        entry["contentTypeId"] = ct
        if changed:
            entry["fetched_at"] = datetime.now(KST).isoformat(timespec="seconds")
            cache[cid] = entry
            atomic_write(cache_path, json.dumps(cache, ensure_ascii=False))
        if n % 25 == 0 or n == len(spots_meta):
            print(f"  상세 {n}/{len(spots_meta)} — 누적 호출 {sum(_calls.values())}회")

    # 3) 정제 데이터 조립
    gu_index: dict[tuple[int, str], int] = {}
    gu_list: list[list] = []

    def gu_idx(si: int, name: str) -> int:
        k = (si, name)
        if k not in gu_index:
            gu_index[k] = len(gu_list)
            gu_list.append([name, si])
        return gu_index[k]

    spots: list[dict] = []
    fill = Counter()
    for sp in spots_meta:
        cid = sp["contentid"]
        local = by_cid.get(cid)
        api_it = api_items.get(cid)
        entry = cache.get(cid, {})
        common = entry.get("common", {}) or {}
        intro = entry.get("intro", {}) or {}
        ct = str(entry.get("contentTypeId") or (api_it or {}).get("contenttypeid") or "12")

        if local:
            si = local["sido_idx"]
            gu_name = local["gu"]
            title = local["title"]
            lat, lon = float(local["lat"]), float(local["lon"])
            addr1 = common.get("addr1") or local.get("addr1") or ""
            addr2 = common.get("addr2") or local.get("addr2") or ""
            tel = common.get("tel") or local.get("tel") or ""
            img = common.get("firstimage") or local.get("firstimage") or ""
            cpy = common.get("cpyrhtDivCd") or local.get("cpyrhtDivCd") or ""
        else:
            si, gu_name = parse_region(api_it.get("addr1", ""))
            title = api_it.get("title", "")
            lat, lon = float(api_it.get("mapy")), float(api_it.get("mapx"))
            addr1 = common.get("addr1") or api_it.get("addr1") or ""
            addr2 = common.get("addr2") or api_it.get("addr2") or ""
            tel = common.get("tel") or api_it.get("tel") or ""
            img = common.get("firstimage") or api_it.get("firstimage") or ""
            cpy = common.get("cpyrhtDivCd") or api_it.get("cpyrhtDivCd") or ""

        overview = clean_text(common.get("overview"))
        homepage = clean_url(common.get("homepage"))
        info = norm_info(intro)

        rec = {
            "c": cid,
            "t": title,
            "s": si,
            "g": gu_idx(si, gu_name),
            "lat": round(lat, 6),
            "lon": round(lon, 6),
            "ct": ct,
            "k": sp["kind"],
            "u": sp.get("unit"),
            "ia": clean_text(addr1),
            "ib": clean_text(addr2),
            "tel": clean_text(tel),
            "img": img,
            "cpy": cpy,
            "hp": homepage,
            "ov": overview,
            "info": info,
        }
        spots.append(rec)
        fill["image"] += 1 if img else 0
        fill["overview"] += 1 if overview else 0
        fill["homepage"] += 1 if homepage else 0
        fill["info_any"] += 1 if info else 0
        for k in ("hours", "off", "park", "tel", "exp", "fee", "pet", "baby"):
            if info.get(k):
                fill[k] += 1

    n = len(spots)
    tour_n = sum(1 for s in spots if s["k"] == "tour100")
    region_n = sum(1 for s in spots if s["k"] == "region")
    sido_dist = Counter(s["s"] for s in spots)
    units_matched = len({s["u"] for s in spots if s["u"]})
    with_img = fill["image"]
    meta = {
        "name": "한국관광 방방곡곡 라이트",
        "source": "한국관광공사 TourAPI KorService2 (국문 관광정보 서비스_GW) detailCommon2·detailIntro2·searchKeyword2",
        "source_url": "https://www.data.go.kr/data/15101578/openapi.do",
        "license": "이용허락범위 제한 없음 (공공데이터포털)",
        "fetched_at": datetime.now(KST).isoformat(timespec="seconds"),
        "tour100": {
            "name": "2025~2026 한국관광 100선",
            "announced": "2025-01-20",
            "publisher": "문화체육관광부·한국관광공사",
            "units": 100,
            "units_matched": units_matched,
            "spots": tour_n,
        },
        "spots_count": n,
        "tour100_spots": tour_n,
        "region_spots": region_n,
        "with_image": with_img,
        "detail_fill": {
            "image": fill["image"],
            "overview": fill["overview"],
            "homepage": fill["homepage"],
            "info_any": fill["info_any"],
            "hours": fill["hours"],
            "off": fill["off"],
            "park": fill["park"],
            "tel": fill["tel"],
            "exp": fill["exp"],
            "fee": fill["fee"],
            "pet": fill["pet"],
            "baby": fill["baby"],
        },
        "sido_distribution": [
            {"sido": SIDO[i], "count": sido_dist.get(i, 0)} for i in range(17)
        ],
        "api_calls_this_run": dict(_calls),
    }
    out = {"meta": meta, "sido": SIDO, "gu": gu_list, "spots": spots}
    json_text = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
    atomic_write(DATA / "korservice2_lite_spots.json", json_text)

    LITE.mkdir(exist_ok=True)
    js = (
        "/* 한국관광 방방곡곡 라이트 — 한국관광공사 TourAPI KorService2(국문 관광정보 서비스_GW)\n"
        "   detailCommon2 · detailIntro2 · searchKeyword2 수집 · 공공데이터포털 이용허락범위 제한 없음\n"
        f"   {n:,}곳 (2025~2026 한국관광 100선 구성 명소 {tour_n}곳 + 지역 대표 명소 {region_n}곳) · 수집 {meta['fetched_at']}\n"
        "   구성: contentid, 제목, 시도idx, 시군구idx, 위도, 경도, contentTypeId, 구분(tour100|region), 100선 단위, 주소1/2, 전화, 사진, 사진저작권, 홈페이지, 개요, 이용정보 */\n"
        "window.KT_LITE = " + json_text + ";\n"
    )
    atomic_write(LITE / "spots-lite.js", js)

    print("\n=== 완료 ===")
    print(f"총 {n}곳 · 100선 {tour_n}곳(선정 단위 {units_matched}/100 매칭) · 지역 대표 {region_n}곳")
    print(f"사진 {fill['image']}곳 · 개요 {fill['overview']}곳 · 홈페이지 {fill['homepage']}곳 · 이용정보 1개 이상 {fill['info_any']}곳")
    print(f"이용시간 {fill['hours']} · 휴무일 {fill['off']} · 주차 {fill['park']} · 문의 {fill['tel']} · 체험 {fill['exp']} · 요금 {fill['fee']} · 반려동물 {fill['pet']} · 유모차 {fill['baby']}")
    print("시·도별: " + ", ".join(f"{SIDO[i]} {sido_dist.get(i, 0)}" for i in range(17)))
    print(f"API 호출(이번 실행): {dict(_calls)} — 시작 {started.strftime('%H:%M:%S')} 종료 {datetime.now(KST).strftime('%H:%M:%S')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
