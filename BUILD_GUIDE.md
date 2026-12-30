# 방방곡곡 — 빌드·출시 가이드 (iOS / Android)

> 단비님의 **『한국 관광지 지도 · 순위』** 미니앱을 **‘방방곡곡’**이라는 이름의 정식 휴대폰 앱으로 만드는
> **Capacitor 9** 프로젝트입니다. 웹 앱 본체(`www/`)는 이미 완성·검증되어 있고, 이 가이드는 단비님(또는 도와주는 분)이
> **Mac(Xcode)** 과 **Android Studio** 에서 이어서 빌드·실기기 테스트·스토어 업로드만 하면 되도록 정리한 설명서입니다.
>
> ☁️ **맥북 없이 클라우드(GitHub Actions·Codemagic)에서 빌드·업로드**하려면 → [`CLOUD_BUILD_GUIDE.md`](CLOUD_BUILD_GUIDE.md)

---

## 0. 지금 들어 있는 것 / 직접 해야 하는 것

| 구분 | 내용 |
|---|---|
| ✅ 이미 완성 | `www/` (앱 화면·데이터·아이콘·개인정보처리방침), `assets/` (앱 아이콘 1024·스플래시 2732), `capacitor.config.json`, `package.json`, 이 문서, `RELEASE_CHECKLIST.md`, 헤드리스 Chrome 검증 결과(`verification/`) |
| ⚠️ 이 환경에서 못 한 것 | 이 작업 환경에는 **Node.js·npm·Xcode·Android SDK가 없어** `npm install`, `npx cap add ios/android`, `@capacitor/assets generate`, 실제 빌드는 실행하지 못했습니다. `android/`, `ios/` 폴더는 아래 2단계에서 단비님 컴퓨터에서 만들어집니다. |
| 👉 단비님이 할 일 | 아래 1~6단계를 순서대로 (약 30분 + 스토어 심사 대기) |

> **앱 꾸미기(아이콘·스플래시)는 이미 끝났습니다.** `assets/` 의 PNG를 그대로 쓰므로 다시 만들 필요가 없고,
> 굳이 바꾸고 싶을 때만 `scripts/make_assets.py` 를 다시 돌리면 됩니다(아래 7절).

---

## 1. 준비물

### 공통
- **Node.js 24 LTS 이상** — <https://nodejs.org> 에서 설치 (Capacitor 9는 Node 24 이상을 요구합니다. `node -v` 로 확인)
- 이 프로젝트 폴더 (`bangbanggokgok-app/`) — 압축(`bangbanggokgok-capacitor.zip`)을 풀면 나옵니다.

### iPhone (iOS) — Mac 필요
- **macOS** 가 설치된 Mac
- **Xcode 27 이상** (Mac App Store에서 설치, 용량이 커서 시간이 걸립니다)
- **Apple Developer Program** 가입 — 연 **$99** (개인/개인사업자 모두 가입 가능, <https://developer.apple.com/programs/>)
- 실기기 테스트는 아이폰을 USB로 연결(또는 같은 Wi‑Fi)
- Capacitor 9는 Swift Package Manager(SPM)를 쓰므로 **CocoaPods 설치는 필요 없습니다.**

### Android — Windows/Mac 모두 가능
- **Android Studio 2026.1.4 이상** + Android SDK(최신 플랫폼, API 36 포함)
- **Google Play Console** 개발자 계정 — 1회 **$25** (<https://play.google.com/console/signup>)
- 실기기 테스트는 안드로이드 폰에 **USB 디버깅**을 켜고 연결 (설정 → 휴대전화 정보 → 빌드번호 7번 탭 → 개발자 옵션 → USB 디버깅)

---

## 2. 프로젝트 설치하고 웹 화면 먼저 확인하기

터미널을 열고 프로젝트 폴더로 이동합니다.

```bash
cd bangbanggokgok-app
npm install
npm run serve          # http://localhost:5173 을 브라우저에서 열어 미리보기 (선택)
```

- `npm install` 이 끝나면 `node_modules/` 가 생깁니다(압축 파일에는 일부러 넣지 않았습니다).
- npm 12 이상에서는 설치 스크립트가 막혀 있을 수 있습니다. `npx cap doctor` 가 막힌 패키지를 알려 주면
  안내대로 `npm install-scripts approve <패키지>` 후 `npm rebuild` 를 실행하세요.
- 브라우저 미리보기에서 **제목 ‘방방곡곡’**, 지도, ⓘ(앱 정보) 모달, 개인정보처리방침, 다크 모드를 한 번 눌러 보세요.

### 앱 ID(번들 ID)를 먼저 정하세요
`capacitor.config.json` 의 `"appId": "kr.danbi.bangbanggokgok"` 은 임시 값입니다.
**출시 전에 단비님이 소유한 도메인 기준으로 바꾸는 것을 권장**합니다. (예: 도메인이 `example.co.kr` → `kr.co.example.bangbanggokgok`)

```json
{
  "appId": "kr.내도메인.bangbanggokgok",
  "appName": "방방곡곡",
  "webDir": "www"
}
```

> ⚠️ `appId` 는 **`npx cap add` 로 플랫폼 폴더를 만들기 전에** 바꾸는 것이 가장 쉽습니다.
> 나중에 바꾸려면 Xcode의 Bundle Identifier와 Android의 `applicationId`/패키지 폴더를 함께 고쳐야 합니다.
> `appName` 은 휴대폰 홈 화면에 보이는 이름입니다(나중에 바꾸려면 Xcode의 Display Name, Android의 `strings.xml`의 `app_name`).

---

## 3. iOS·Android 플랫폼 폴더 만들기 + 아이콘·스플래시 반영

```bash
npx cap add ios
npx cap add android
npm run assets          # assets/ 의 아이콘·스플래시를 Xcode/Android 리소스로 변환 (@capacitor/assets)
npx cap sync            # www/ 와 플러그인(StatusBar, SplashScreen)을 네이티브 프로젝트에 복사
```

- `npm run assets` 결과로 `ios/App/App/Assets.xcassets/...` 와 `android/app/src/main/res/mipmap-*/...`, `drawable*/splash.png` 가 채워집니다.
  - 쓰이는 파일: `assets/capacitor/` 안의 `icon-only.png`(1024, 알파 없음), `icon-foreground.png` + `icon-background.png`(Android 적응형 아이콘),
    `splash.png` / `splash-dark.png`(2732×2732). 이 폴더는 `scripts/make_assets.py` 가 `assets/icon.png`·`assets/splash*.png` 에서 자동으로 만든 복사본입니다.
  - (왜 `assets/icon.png` 가 아니라 `assets/capacitor/` 를 읽는지: `@capacitor/assets` 는 `assets/` 에 `icon.png` 가 있으면 자동으로 ‘로고 한 장’ 모드도 함께 돌려 스플래시를 다시 만들어 덮어쓰기 때문에, 커스텀 모드 전용 폴더를 지정해 두었습니다.)
- `npx cap sync` 는 **웹 파일을 고칠 때마다** 다시 실행해야 합니다. (`www/` → 네이티브 앱 내부 복사본)

---

## 4. iPhone 빌드 · 실기기 테스트 · 스토어 업로드

```bash
npx cap open ios       # Xcode가 열립니다
```

### Xcode에서
1. 왼쪽 프로젝트 목록에서 **App** 선택 → **Signing & Capabilities** 탭
   - **Team**: 단비님의 Apple Developer 계정 팀 선택 → *Automatically manage signing* 체크
   - **Bundle Identifier**: 위에서 정한 `appId` 와 같은지 확인
2. **General** 탭
   - Display Name: `방방곡곡` (홈 화면 이름)
   - Version: `1.0.0`, Build: `1`
   - Deployment Target: Capacitor 9 기본값 그대로
   - (아이폰 전용으로 내고 싶으면 *iPhone only* 로 바꾸면 iPad 스크린샷·심사가 줄어듭니다. iPad도 지원하면 그대로 두세요.)
3. 아이폰을 USB로 연결하고 상단 기기 선택에서 아이폰을 고른 뒤 **▶ Run**.
   - 처음 한 번은 아이폰 **설정 → 일반 → VPN 및 기기 관리** 에서 개발자 앱을 신뢰해 줍니다.
4. 실기기에서 꼭 확인할 것
   - [ ] 스플래시(파란 화면 + 한반도 + ‘방방곡곡’)가 뜬 뒤 지도 화면이 나온다
   - [ ] 상단 **상태표시줄 글자**가 흰 배경에서 잘 보인다(다크 모드에서도 잘 보인다)
   - [ ] 지도·지역 화면·관광지 칸을 누르면 노랑 → 파랑으로 바뀌고, 앱을 껐다 켜도 유지된다
   - [ ] ⓘ 모달이 홈 인디케이터(맨 아래 흰 막대)에 가리지 않는다
   - [ ] 관광지 상세의 **Google 지도** 를 누르면 Safari/Google 지도 앱으로 열린다
5. **아카이브 → 업로드**
   - 상단 기기를 *Any iOS Device (arm64)* 로 바꾸고 → 메뉴 **Product → Archive**
   - Organizer 창에서 **Distribute App → App Store Connect → Upload**
6. **App Store Connect**(<https://appstoreconnect.apple.com>)에서
   - 나의 앱 → **+ 새 앱**: 이름·부제·번들 ID·SKU(예: `bangbanggokgok-01`)
   - 앱 정보: 카테고리 **여행**, 가격 무료, 연령 등급 설문, **개인정보처리방침 URL**(`RELEASE_CHECKLIST.md` ③ 참고), 앱 설명·키워드·스크린샷
   - 빌드 선택 → **심사에 제출**

---

## 5. Android 빌드 · 실기기 테스트 · 스토어 업로드

```bash
npx cap open android   # Android Studio가 열립니다
```

### Android Studio에서
1. Gradle 동기화가 끝날 때까지 기다립니다(처음엔 몇 분).
2. 안드로이드 폰을 USB로 연결(USB 디버깅 켜기) → 상단 기기 선택에서 폰 선택 → **▶ Run**.
3. 실기기에서 iPhone과 같은 체크리스트를 확인합니다.
   - Android 15/16 기기는 **화면이 상태표시줄·내비게이션 바까지 꽉 차게(edge‑to‑edge)** 그려집니다.
     앱 화면은 이미 그에 맞춰 여백(CSS `env(safe-area-inset-*)`)을 잡아 두었습니다.
4. **디버그 APK** (빠른 확인용): 터미널에서 `npm run build:android`
5. **플레이스토어 올릴 파일(.aab)**
   - 메뉴 **Build → Generate Signed App Bundle / APK → Android App Bundle**
   - **keystore 새로 만들기**: 파일 경로·비밀번호를 **꼭 따로 보관**(분실하면 앱을 업데이트할 수 없습니다)
   - build variant: **release** → 완료되면 `android/app/release/app-release.aab`
6. **Google Play Console**(<https://play.google.com/console>)
   - 앱 만들기 → 앱 이름 `방방곡곡`, 기본 언어 한국어, 무료, 앱/게임 → 앱
   - **내부 테스트(Internal testing)** 트랙에 `.aab` 업로드 → 링크로 먼저 단비님 폰에 설치해 확인 (심사 전에 가장 안전)
   - **앱 콘텐츠**: 개인정보처리방침 URL, 데이터 안전 양식(“앱에서 데이터를 수집하지 않음”), 광고 없음, 연령 등급 설문, 타깃 연령
   - **스토어 등록정보**: 설명·스크린샷(휴대폰 최소 2장, 태블릿용 권장) → 프로덕션 → 심사 제출

---

## 6. 자주 겪는 문제

| 증상 | 해결 |
|---|---|
| `www/` 를 고쳤는데 앱에 반영이 안 됨 | `npx cap sync` 를 다시 실행하고 앱을 재빌드 |
| `npx cap add ios` 후 서명 오류 | Xcode → Signing & Capabilities → Team 선택, Bundle Identifier가 계정에 등록된 값인지 확인 |
| 앱을 열면 흰 화면 | `npx cap sync` 누락 여부 확인. 터미널 `npm run serve` 로 웹 화면이 정상인지 먼저 확인 |
| 아이콘이 예전 모양 | `npm run assets` → `npx cap sync` → 앱 삭제 후 재설치 |
| 스플래시가 잠깐 보이고 사라짐 | 정상입니다(`capacitor.config.json`의 `launchShowDuration: 1200` → 1.2초) |
| 상태표시줄 글자가 배경과 겹쳐 안 보임 | 라이트/다크 모드 전환 시 `www/index.html` 마지막 스크립트가 `StatusBar`/`SystemBars` 스타일을 자동으로 바꿉니다. 실기기에서 정상인지 확인 |
| google 지도 버튼이 앱 안에서 열리거나 아무 일도 안 함 | Capacitor는 로컬이 아닌 주소를 기본으로 시스템 브라우저로 보내고, `www/index.html` 에 `window.open` 폴백도 넣어 두었습니다. 실기기에서 확인 |
| npm install 중 install scripts 차단 경고 | `npx cap doctor` 확인 후 `npm install-scripts approve <패키지>` → `npm rebuild` |
| Android 릴리스 빌드에서만 오류 | Capacitor 9는 릴리스에서 R8 난독화가 기본입니다. 에뮬레이터/실기기에서 릴리스 빌드를 꼭 한 번 테스트하세요 |

---

## 7. (선택) 아이콘·스플래시 다시 만들기

원본 PNG는 `assets/` 에 있습니다. 디자인을 바꾸고 싶을 때만:

```bash
# Python 3 + pillow + playwright(Chromium) 필요
python3 scripts/make_assets.py --font /경로/DoHyeon-Regular.ttf
python3 scripts/verify_page.py      # 화면·기능 자동 점검 + verification/ 스크린샷 갱신
```

- `scripts/make_assets.py` 는 `www/korea-map.js` 의 실제 시도 경계로 한반도 실루엣을 그려 아이콘(`assets/icon.png`, 1024×1024 RGB·알파 없음),
  스플래시(`assets/splash.png`, `splash-dark.png`, 2732×2732), `assets/capacitor/` 입력 파일들, PWA 아이콘(`www/icons/*`)을 만듭니다.
- 제목 글꼴 **Do Hyeon** 은 무료 공개 글꼴(OFL)이며 <https://github.com/google/fonts/tree/main/ofl/dohyeon> 에서 받습니다. (아이콘·스플래시는 이미지로만 쓰고 글꼴 파일은 앱에 넣지 않습니다)
- `scripts/verify_page.py` 는 로컬 HTTP 서버로 `www/` 를 띄워 헤드리스 Chromium으로 47개 항목을 자동 점검하고 `verification/report.json` 과 스크린샷을 남깁니다.

---

## 8. 폴더 구조

```
bangbanggokgok-app/
├─ capacitor.config.json     앱 ID·이름·webDir·SplashScreen/StatusBar/SystemBars 설정
├─ package.json              Capacitor 9 의존성과 sync·build·assets 스크립트
├─ BUILD_GUIDE.md            이 문서
├─ RELEASE_CHECKLIST.md      출시 전 확인 목록 (이름·라이선스·스토어 준비·서버 확장)
├─ assets/
│  ├─ icon.png               1024×1024 RGB(알파 없음) — App Store 아이콘 원본
│  ├─ splash.png             2732×2732 스플래시(밝은 테마)
│  ├─ splash-dark.png        2732×2732 스플래시(다크 테마)
│  └─ capacitor/             ← npm run assets(@capacitor/assets)가 읽는 폴더
│     ├─ icon-only.png       (= icon.png)
│     ├─ icon-foreground.png Android 적응형 아이콘 전경(투명 배경)
│     ├─ icon-background.png Android 적응형 아이콘 배경
│     ├─ splash.png          (= assets/splash.png)
│     └─ splash-dark.png     (= assets/splash-dark.png)
├─ www/                      앱 본체 (오프라인 동작, 외부 서버 없음)
│  ├─ index.html             지도·유저 랭킹·내 기록 + ⓘ 앱 정보 모달
│  ├─ spots.js               한국관광공사 TourAPI(KorService2) 관광지 12,820곳
│  ├─ korea-map.js           KOSTAT 기반 시도 경계 (원본 그대로)
│  ├─ leaderboard-adapter.js 유저 랭킹 서버 연동 어댑터(기본은 로컬·미연결)
│  ├─ manifest.json          PWA 설정
│  ├─ privacy.html           개인정보처리방침 초안
│  └─ icons/                 icon-192 · icon-512 · icon-maskable-512 · apple-touch-icon(180)
├─ data/                     TourAPI 정제 데이터·수집 보고서
├─ scripts/
│  ├─ fetch_tourapi.py       TourAPI KorService2 전체 수집
│  ├─ build_www_data.py      data → www/spots.js 빌드
│  ├─ make_assets.py         아이콘·스플래시 생성기
│  └─ verify_page.py         헤드리스 Chrome 검증 스크립트
├─ LEADERBOARD_GUIDE.md      유저 간 순위 서버(Supabase·Firebase) 연동 가이드
└─ verification/             검증 보고서(report.json)와 스크린샷
```

---

## 9. 이 앱의 동작 메모 (왜 이렇게 되어 있는지)

- **저장**: 관광지별 `localStorage` 키 `v_<번호> = "1"` — 미니앱의 기존 기록 방식·키를 **100% 그대로** 유지했습니다.
  (미니앱에서 쓰던 기록을 나중에 옮기고 싶으면 같은 키 값을 옮기면 됩니다.)
- **화면**: 흰색 대한민국 지도 · 노란 점(안 가본 곳) · 파란 점(가본 곳) · 광역단체 드릴다운/칸 UI/자동 집계 복귀 — 원본 그대로.
- **바뀐 것**: `<title>`·상단 제목 → **방방곡곡**, 앱 정보(ⓘ) 버튼과 안내 모달(앱 소개·데이터 출처·개인정보처리방침), 하단 앱 정보 카드,
  PWA 매니페스트·아이콘, 개인정보처리방침 페이지, 외부 링크를 시스템 브라우저로 여는 처리, 상태표시줄 테마 자동 전환.
- **권한 없음**: 위치·카메라·연락처 등을 요청하지 않습니다. (안드로이드/iOS 모두)
- **오프라인**: 모든 데이터가 `www/` 안에 들어 있어 인터넷 없이 동작합니다. (관광지 상세의 사진은 한국관광공사 이미지 서버에서 불러오며, Google 지도 버튼만 인터넷이 필요합니다)
