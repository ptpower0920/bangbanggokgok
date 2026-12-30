# 방방곡곡 (bangbanggokgok)

한국관광공사 **TourAPI (`KorService2`)**의 관광지 **12,820곳**을 **노란 점(안 가본 곳)**·**파란 점(가본 곳)**으로 채워 가는 대한민국 관광지 방문 지도 앱.
원본 미니앱 `한국 관광지 지도 · 순위`(`mini-apps/korea-tourism-map/`, 원본은 손대지 않음)를 복사해 **Capacitor 9**(iOS·Android) 프로젝트로 구성했습니다.

> **데이터 교체 (2026-12-29)** — 기존 한국문화관광연구원 「주요관광지점 입장객통계」(2,295곳) 데이터를 **완전히 제거**하고, 공공데이터포털에서 **이용허락범위 제한 없음**(상업적 이용·변경·재배포 가능)으로 개방된 **한국관광공사 TourAPI `KorService2`** 관광지 데이터로 전면 교체했습니다.

| 파일 | 설명 |
|---|---|
| `BUILD_GUIDE.md` | Mac(Xcode)·Android Studio에서 `npm install` → `cap add/sync` → 빌드 → 실기기 테스트 → 스토어 업로드 단계별 안내 |
| `CLOUD_BUILD_GUIDE.md` | 맥 없이 **GitHub Actions · Codemagic** 으로 클라우드 빌드·스토어 업로드하는 초보자용 안내 (`.github/workflows/`, `codemagic.yaml`) |
| `LEADERBOARD_GUIDE.md` | **유저 간 순위(리더보드)** 서버(Supabase·Firebase 등) 연동 설계 — 스키마·SQL·어댑터 교체 방법·개인정보 원칙 |
| `RELEASE_CHECKLIST.md` | ‘방방곡곡’ 이름·상표 중복 조사, 공공데이터·지도 라이선스 확인 결과, 개인정보처리방침·스크린샷·앱 설명 초안 |
| `capacitor.config.json` | appId `kr.danbi.bangbanggokgok`(출시 전 본인 도메인 기준 변경), appName `방방곡곡`, webDir `www` |
| `package.json` | scripts: `assets`, `sync`, `add:ios`, `add:android`, `build:ios`, `build:android`, `build:android:release`, `serve` |
| `www/` | 앱 본체 — `index.html`(제목·상단 제목 ‘방방곡곡’, ⓘ 앱 정보 모달, 저장 키 `v_<번호>` 유지), `spots.js`(TourAPI 12,820곳), `korea-map.js`, `leaderboard-adapter.js`, `manifest.json`, `privacy.html`, `icons/` |
| `assets/` | `icon.png`(1024×1024, RGB·알파 없음), `splash.png`, `splash-dark.png`(2732×2732), `capacitor/`(`npm run assets` 가 읽는 @capacitor/assets 입력) |
| `scripts/` | `fetch_tourapi.py`(TourAPI 전체 수집), `build_www_data.py`(`www/spots.js` 생성), `make_assets.py`(아이콘·스플래시 생성), `verify_page.py`(헤드리스 Chromium 검증), `ci_android_signing.py` |
| `data/` | `korservice2_spots.json`(정제 데이터 12,820곳), `tourapi_report.json`(수집·시도 분포), `rejected_spots.json`(좌표 없음·범위 밖 58곳 기록) |
| `verification/` | 검증 보고서 `report.json`과 화면 스크린샷 |

## 데이터 다시 만들기

```bash
# 1) TourAPI KorService2 수집 (서비스키는 환경변수로만 — 파일·로그에 남기지 않음)
DATA_GO_KR_API_KEY=... python3 scripts/fetch_tourapi.py
# 2) www/spots.js 생성
python3 scripts/build_www_data.py
# 3) 헤드리스 Chromium 검증
python3 scripts/verify_page.py
```

### 데이터·라이선스 요약
- **관광지 정보·사진**: 한국관광공사 TourAPI — 국문 관광정보 서비스_GW(`KorService2`, `contentTypeId=12` 관광지) · <https://www.data.go.kr/data/15101578/openapi.do> · **이용허락범위 제한 없음**(상업적 이용 가능) · 2026-12-29 수집(API 전체 12,879곳 중 좌표 없는 47곳·국내 범위 밖 11곳 제외 → **12,820곳**).
- **사진 저작권**: `cpyrhtDivCd` — `Type1` = 공공누리 제1유형(출처표시), `Type3` = 공공누리 제3유형(출처표시·변경금지). 상세 화면에 출처와 유형을 표시하고 원본 비율을 자르거나 변형하지 않습니다.
- **지도 경계**: 통계청(KOSTAT) 시·도 경계(`southkorea/southkorea-maps` 공개 데이터) 단순화본.
- **입장객 통계 없음**: 이전 버전의 한국문화관광연구원 입장객 통계는 **사용하지 않습니다**(데이터 완전 제거). 앱의 순위·랭킹은 방문 기록 기반입니다.
- **유저 간 순위**: 서버가 없는 로컬 앱이므로 **가짜 유저 데이터를 넣지 않았습니다**. `www/leaderboard-adapter.js`의 기본 어댑터가 `connected:false`를 반환하고, 앱은 "서버 연결 전" 안내와 함께 **내 등급·배지·시·도별 방문율 순위**를 보여 줍니다. 서버를 붙일 때는 `LEADERBOARD_GUIDE.md` 참고.

## 빠른 시작

```bash
npm install
npx cap add ios && npx cap add android
npm run assets
npx cap sync
npx cap open ios      # 또는 npx cap open android
```

자세한 내용은 [`BUILD_GUIDE.md`](BUILD_GUIDE.md) 를 보세요.
