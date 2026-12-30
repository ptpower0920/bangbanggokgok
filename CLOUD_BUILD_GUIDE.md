# 방방곡곡 — 맥 없이 클라우드로 빌드·업로드하기 (초보자용)

> 이 설명서는 **맥북(Xcode) 없이** 인터넷(GitHub · Codemagic)만으로
> **방방곡곡** 앱을 빌드해서 **안드로이드 폰에 바로 설치해 보고**, 나중에 **App Store(아이폰)·Google Play에 정식으로 올리는** 방법을
> 순서대로 알려 줍니다. 컴퓨터를 잘 모르셔도 따라 할 수 있게 한 단계씩 적었습니다.
>
> - 내 컴퓨터(Xcode · Android Studio)로 직접 빌드하는 방법은 [`BUILD_GUIDE.md`](BUILD_GUIDE.md) 를 보세요.
> - 출시 전에 확인할 것(이름·라이선스·스토어 문구)은 [`RELEASE_CHECKLIST.md`](RELEASE_CHECKLIST.md) 에 있습니다.

---

## 0. 어떤 파일이 새로 들어 있나요?

| 파일 | 하는 일 | 언제 쓰나요 |
|---|---|---|
| `.github/workflows/build-android.yml` | GitHub가 리눅스 컴퓨터에서 **안드로이드 빌드**를 대신 해 줍니다. | **가장 먼저** (설정 없이 바로 가능) |
| `.github/workflows/build-ios.yml` | GitHub가 맥 컴퓨터에서 **아이폰 빌드**를 대신 해 줍니다. | iOS 검증 → 나중에 App Store 업로드 |
| `codemagic.yaml` | GitHub 대신 **Codemagic**이라는 서비스로 빌드하는 **대안 설정**입니다. | 맥 없이 iOS 정식 업로드를 제일 쉽게 하려면 |
| `scripts/ci_android_signing.py` | 서명된 Android AAB를 만들 때 필요한 서명 설정을 자동으로 넣어 줍니다. (워크플로가 자동 호출) | 안 건드려도 됩니다 |

> ⚠️ **`.github` 는 점(.)으로 시작하는 숨김 폴더**입니다. 윈도우 탐색기·맥 Finder에서는 기본으로 안 보입니다.
> 파일을 옮길 때 빠뜨리기 쉬우니, **GitHub Desktop(무료 앱)으로 올리는 것을 강력히 권장**합니다. (1단계 참고)

### 한눈에 보는 전체 순서

1. **1단계** GitHub에 비공개 저장소를 만들고 이 폴더를 올린다. *(준비, 약 15분)*
2. **2단계** 비밀값(Secrets) 없이 **Android 빌드**를 먼저 돌려 폰에 시험 설치하고, **iOS 검증 빌드**도 한 번 돌려 본다. *(무료, 10분)*
3. **3단계** Apple Developer($99/년)·Google Play Console($25/1회) 가입 후 **정식 업로드** 설정을 넣고 버튼 한 번으로 올린다. *(유료, 준비에 1~2시간)*
4. **4단계** 무료 한도와 주의사항을 확인한다.
5. **5단계** `BUILD_GUIDE.md` 로 돌아간다.

---

## 1단계. GitHub 가입 → 비공개 저장소 → 폴더 올리기

GitHub는 프로그램 소스 코드를 넣어 두는 무료 클라우드 창고입니다. 이 창고에 코드를 올리면 GitHub가 빌드 컴퓨터를 빌려줍니다.

### 1-1. 가입하고 저장소 만들기

1. <https://github.com> 에서 **Sign up** → 이메일·비밀번호로 가입합니다. (무료)
2. 오른쪽 위 **+** → **New repository**
3. 아래처럼 입력합니다.
   - **Repository name**: `bangbanggokgok-app` (아무 이름이나 괜찮습니다)
   - **Visibility**: **Private** 선택 ✅ (코드는 나만 봅니다)
   - **Add a README file**: 체크 안 함
4. **Create repository** 클릭.

### 1-2. 압축 풀기

- `downloads/bangbanggokgok-capacitor.zip` 을 받아 **압축을 풉니다.**
- 압축을 풀면 **`bangbanggokgok-app`** 폴더가 나오고, 그 안에 `package.json`, `www`, `assets`, `codemagic.yaml`, **`.github`(숨김)**, `CLOUD_BUILD_GUIDE.md` … 가 들어 있습니다.
- **중요**: 저장소의 맨 위(루트)에 이 **안쪽 내용물**이 바로 와야 합니다.
  (즉 `bangbanggokgok-app` 폴더를 통째로 넣어서 `저장소/bangbanggokgok-app/package.json` 이 되면 ❌ → `저장소/package.json` 이 되게 ✅)

### 1-3. 올리는 방법 (고르기)

#### 방법 A — GitHub Desktop (추천 · 숨김 폴더까지 안전하게 올라감)

1. <https://desktop.github.com> 에서 **GitHub Desktop** 을 내려받아 설치하고, 1-1에서 만든 계정으로 로그인합니다.
2. **File → Clone repository** → 방금 만든 `bangbanggokgok-app` 저장소를 고르고, 내 컴퓨터의 빈 폴더(예: `문서\GitHub\bangbanggokgok-app`)에 복제합니다.
3. 파일 탐색기(윈도우) 또는 Finder(맥)로 그 복제된 폴더를 열고, **압축 푼 `bangbanggokgok-app` 폴더의 안쪽 내용물을 모두 복사·붙여넣기** 합니다.
   - 맥 Finder에서 숨김 파일 보기: 폴더에서 **⌘ + Shift + .(마침표)**
   - 윈도우 탐색기: **보기 → 숨긴 항목** 체크
4. GitHub Desktop으로 돌아오면 왼쪽에 변경된 파일 목록이 뜹니다.
   - 맨 아래 **Summary** 에 `방방곡곡 클라우드 빌드 설정 추가` 라고 적고 → **Commit to main** → **Push origin** 클릭.
5. 브라우저에서 저장소 페이지를 새로고침해서 맨 위에 **`.github` 폴더**와 **`codemagic.yaml`** 이 보이면 성공입니다.

#### 방법 B — 웹사이트에서 직접 올리기 (간단하지만 숨김 폴더 주의)

1. 저장소 페이지 → **Add file → Upload files**
2. 압축 푼 `bangbanggokgok-app` 폴더를 열고 **안쪽 내용물을 전부 선택**해서 업로드 영역에 끌어다 놓습니다.
3. ⚠️ 이 방법은 **`.github` 숨김 폴더가 빠질 수 있습니다.** 올린 뒤 저장소 맨 위에 `.github` 폴더가 안 보이면
   **Add file → Create new file** 로 파일 이름 칸에 `.github/workflows/build-android.yml` 이라고 입력하고(슬래시를 치면 폴더가 만들어짐),
   같은 이름의 파일을 이 프로젝트에서 열어 내용을 그대로 복사·붙여넣은 뒤 **Commit changes** 를 누르면 됩니다.
   `build-ios.yml` 도 같은 방법으로 하나 더 만듭니다.
4. 맨 아래 **Commit changes** 클릭.

> ✅ 확인: 저장소 위쪽 **Actions** 탭을 누르면 왼쪽에 **"Android 빌드 (클라우드)"**, **"iOS 빌드 (클라우드)"** 두 개가 보여야 합니다.
> 안 보이면 `.github/workflows/` 안의 파일이 저장소 루트에 제대로 올라갔는지 다시 확인하세요.

---

## 2단계. 가장 쉬운 순서 — 돈 안 들이고 먼저 빌드해 보기

이 단계는 **Apple·Google 유료 가입도, 비밀값(Secrets) 등록도 필요 없습니다.** 버튼 한 번이면 끝납니다.

### 2-1. Android 빌드 → 안드로이드 폰에 바로 설치 (APK)

1. GitHub 저장소 → **Actions** 탭 → 왼쪽 목록에서 **Android 빌드 (클라우드)** 클릭.
2. 오른쪽 **Run workflow** 버튼 → 초록색 **Run workflow** 다시 클릭.
3. 몇 초 뒤 목록에 노란 점(진행 중)이 생깁니다. 클릭하면 진행 상황을 볼 수 있습니다. **처음엔 7~12분 정도** 걸립니다.
   - 초록 체크 ✅ 가 되면 성공입니다.
4. 실행 화면 맨 아래 **Artifacts** 칸에서 **`android-debug-apk`** 를 클릭해 내려받습니다. (zip 파일로 받아지고, 압축을 풀면 `app-debug.apk`)
5. 안드로이드 폰에 옮겨 설치합니다.
   - 폰 설정 → 휴대전화 정보 → **빌드번호 7번 탭** → 개발자 옵션 → **USB 디버깅** 켜기 → USB로 컴퓨터에 연결해 파일 복사 후 폰의 파일 앱에서 `app-debug.apk` 를 눌러 설치
   - 또는 APK 파일을 카카오톡·드라이브 등으로 폰에 보내서 눌러도 됩니다.
   - "출처를 알 수 없는 앱 설치 허용"을 물으면 허용해 주세요. (인터넷에서 받은 APK라서 뜨는 안내입니다)
6. 폰에서 **방방곡곡** 앱을 열어 지도·관광지 점 표시가 잘 되는지 확인합니다.

> 💡 이 디버그 APK는 **시험용**입니다. Google Play에 올릴 수 없고, 나중에 서명된 정식 버전(AAB)을 만들게 됩니다. (3단계)

### 2-2. iOS 검증 빌드 (서명 없는 시뮬레이터 빌드)

아이폰에 설치하는 파일은 아니고, **"아이폰용 코드가 오류 없이 빌드되는지"** 를 확인하는 과정입니다. (Apple 유료 가입 전에도 가능)

1. **Actions** 탭 → 왼쪽에서 **iOS 빌드 (클라우드)** 클릭 → **Run workflow** → 초록색 **Run workflow**.
2. macOS 컴퓨터에서 빌드하므로 **10~20분** 정도 걸리고, 사람이 몰리면 시작까지 조금 기다릴 수 있습니다.
3. 초록 체크 ✅ 가 되면 실행 화면 아래 **Artifacts → `ios-simulator-verify`** 에 zip 파일이 생깁니다.
   - 이 zip 안의 `App.app` 은 **Mac의 Xcode 시뮬레이터용**이라 아이폰에 직접 설치는 안 됩니다.
   - 지금은 "빌드 성공 ✅" 확인만 하면 됩니다.

> 💰 **주의(무료 한도)**: GitHub Actions에서 **iOS(맥) 1분은 리눅스 1분보다 약 10배 비쌉니다.** 무료 한도가 작으니 iOS 빌드는 꼭 필요할 때만 돌리세요. (4단계 참고)

---

## 3단계. App Store 정식 업로드 (돈이 드는 단계)

준비물이 두 가지입니다.

- **Apple Developer Program** 가입 — **연 $99** (대략 연 13~15만 원, 환율에 따라 다름) · <https://developer.apple.com/programs/>
- **Google Play Console** 개발자 계정 — **1회 $25** · <https://play.google.com/console/signup>

> 맥이 없어도 **인증서(.p12)·프로비저닝 프로파일**을 만들 수는 있지만,
> **Codemagic**을 쓰면 그 준비를 훨씬 쉽게 도와줍니다. 아래에서 **A(제일 쉬움: Codemagic)** 와 **B(GitHub Actions)** 를 설명합니다.
> 둘 중 **하나만** 하면 됩니다. Android는 어느 쪽이든 **GitHub Actions**가 편합니다.

---

### 3-A. Codemagic으로 iOS 정식 업로드 (맥 없이 제일 쉬운 길)

Codemagic은 맥 없이도 iOS 앱을 빌드·서명·업로드해 주는 클라우드 서비스입니다. 무료(개인) 계정으로 **Mac mini M2 월 250분**까지 쓸 수 있습니다. (4단계 참고)

#### ① Apple Developer Program 가입

1. <https://developer.apple.com/programs/> → **Enroll** → Apple ID로 로그인 → 개인/개인사업자 정보 입력 → 결제($99/년).
2. 심사(보통 1~2일, 개인은 하루 이내인 경우도 많음)가 끝나면 App Store Connect(<https://appstoreconnect.apple.com>)에 들어갈 수 있습니다.

#### ② App Store Connect에서 앱 자리 만들기

1. App Store Connect → **나의 앱** → **+** → **새 앱**.
2. 플랫폼 **iOS**, 이름 **방방곡곡**, 기본 언어 한국어, 번들 ID **`kr.danbi.bangbanggokgok`**, SKU(아무 값, 예: `bangbanggokgok-01`) 입력.
   - 번들 ID 목록에 `kr.danbi.bangbanggokgok` 이 없으면, 먼저 <https://developer.apple.com/account/resources/identifiers> 에서 **+** → App IDs → Bundle ID(Explicit) `kr.danbi.bangbanggokgok` 를 등록합니다.
3. 앱 정보(카테고리 여행, 무료, 개인정보처리방침 URL, 스크린샷 등)는 첫 업로드 후에 천천히 채워도 됩니다. (`RELEASE_CHECKLIST.md` 참고)

#### ③ App Store Connect API 키 만들기

1. App Store Connect → **사용자 및 액세스(Users and Access)** → **통합(Integrations)** → **App Store Connect API**.
2. 왼쪽 **팀 키(Team Keys)** 옆 **+** → 이름(예: `Codemagic CI`) → 액세스 권한 **App Manager** → **생성**.
3. **키 ID**(10자리)와 위쪽의 **발급자 ID(Issuer ID, UUID 형식)** 를 메모합니다.
4. **API 키 다운로드** — `AuthKey_XXXXXXXXXX.p8` 파일이 **딱 한 번만** 받아집니다. 안전한 곳(비밀번호가 걸린 폴더)에 잘 보관하세요. **저장소에는 절대 올리지 마세요.**

#### ④ Codemagic 시작하기

1. <https://codemagic.io> → **Sign up** → **GitHub로 가입** → GitHub 계정 연결을 허용합니다.
2. **Add application** → **GitHub** → 1단계에서 만든 `bangbanggokgok-app` 저장소 선택 → **Finish: Add application**.
   - 저장소 루트에 `codemagic.yaml` 이 있어서 Codemagic이 이 파일을 자동으로 읽습니다.
3. 위쪽 **Code signing identities** 탭 → **iOS certificates** → **Generate certificate** 로 배포 인증서(Apple Distribution)를 만들거나(**Certificate type: Apple Distribution**, 위 API 키 선택),
   이미 만든 인증서가 있으면 **Fetch certificate** 로 가져옵니다. 인증서의 **Reference name** 을 기억합니다.
4. 같은 화면 **iOS provisioning profiles** → **Fetch profiles** → `kr.danbi.bangbanggokgok` 용 **App Store** 프로파일 선택 → 참조 이름(Reference name) 입력 → 추가.
5. 왼쪽 **Teams / Personal Account → Integrations → Developer Portal** → **App Store Connect API key name** 을 정확히 **`Bangbanggokgok_ASC`** 로 입력하고, Issuer ID·Key ID·`.p8` 파일을 넣어 **Save**.
   (`codemagic.yaml` 의 `ios-release` 가 이 이름을 찾습니다. 이름이 다르면 `codemagic.yaml` 의 같은 이름을 바꾸면 됩니다.)
6. **Applications → 방방곡곡 저장소 → Start new build** → Branch `main` → **Specify build configuration** 팝업에서 워크플로 선택:
   - **"iOS 검증 빌드 (서명 없음 · 설정 없이 바로 실행)"** → 설정 없이도 가능
   - **"iOS 정식 업로드 (App Store Connect · 서명 설정 필요)"** → 위 ③~⑤ 준비 후에 성공
7. 빌드가 끝나면 페이지 아래 **Artifacts** 에서 `*.ipa` 를 내려받을 수 있고, **ios-release** 는 같은 빌드에서 App Store Connect로 **자동 업로드**까지 합니다.
   - App Store Connect → **TestFlight** 탭에 몇 분~한 시간 뒤 빌드가 나타납니다.
   - 참고: 첫 번째 빌드는 TestFlight에 나타나기까지 시간이 조금 더 걸릴 수 있습니다.

> 💡 **처음 한 번은 꼭 직접 확인**: App Store Connect에 앱 자리(②)가 없으면 업로드가 실패합니다.
> `codemagic.yaml` 의 `ios-release` 는 `bundle_identifier: kr.danbi.bangbanggokgok` 를 씁니다. `capacitor.config.json` 의 `appId` 를 바꿨다면 여기도 같이 바꿔 주세요.

---

### 3-B. GitHub Actions로 iOS 정식 업로드 (Secrets 7개 등록)

이미 2단계에서 GitHub Actions를 써 봤다면 이쪽이 익숙할 수 있습니다. 준비물은 **배포 인증서(.p12)** 와 **App Store 프로비저닝 프로파일(.mobileprovision)** 입니다.
(맥이 없다면 3-A의 Codemagic에서 인증서를 만드는 기능을 쓰거나, 아래 파일들을 만들어 달라고 도와주는 분께 부탁하는 것이 가장 빠릅니다.)

#### ① 준비할 파일·값

| 준비물 | 어디서 얻나요 |
|---|---|
| **Apple Team ID** (10자리) | <https://developer.apple.com/account> → Membership details → **Team ID** |
| **App Store Connect API 키** (Key ID · Issuer ID · `.p8` 파일) | 3-A ③ 과 동일 (Users and Access → Integrations → App Store Connect API → +, App Manager) |
| **배포 인증서** `Apple Distribution` 을 내보낸 **`.p12` 파일** + 비밀번호 | 맥: 키체인 접근 → 인증서 우클릭 → 내보내기(.p12). 맥이 없으면: Apple Developer → Certificates → + → Apple Distribution → 인증서 요청(CSR) 필요 → 생성 후 다운로드(.cer) → p12로 변환. **가장 쉬운 길은 Codemagic에서 인증서를 만드는 것**(3-A ④-3) |
| **App Store 프로비저닝 프로파일** `.mobileprovision` | <https://developer.apple.com/account/resources/profiles> → + → **App Store Connect** → App ID `kr.danbi.bangbanggokgok` 선택 → 위 배포 인증서 선택 → 이름 정하고 Download |

#### ② GitHub Secrets 에 등록하기

GitHub 저장소 → **Settings** → 왼쪽 **Secrets and variables → Actions** → **New repository secret** 로 아래 7개(+선택 1개)를 하나씩 추가합니다.
(이름은 **대소문자·밑줄까지 똑같이** 적어야 합니다.)

| Secret 이름 | 넣을 값 |
|---|---|
| `APP_STORE_CONNECT_API_KEY_ID` | API 키의 **Key ID** (10자리, 예: `ABCDE12345`) |
| `APP_STORE_CONNECT_ISSUER_ID` | App Store Connect 의 **Issuer ID** (UUID 형식) |
| `APP_STORE_CONNECT_PRIVATE_KEY` | `AuthKey_XXXXXXXXXX.p8` 파일을 메모장/텍스트 편집기로 열어 **`-----BEGIN PRIVATE KEY-----` 부터 끝까지 그대로** 붙여넣기 |
| `IOS_CERTIFICATE_P12_BASE64` | `.p12` 파일을 base64 문자열로 바꾼 값 (아래 참고) |
| `IOS_CERTIFICATE_PASSWORD` | `.p12` 내보내기 할 때 정한 비밀번호 |
| `IOS_PROVISIONING_PROFILE_BASE64` | `.mobileprovision` 파일을 base64 문자열로 바꾼 값 (아래 참고) |
| `APPLE_TEAM_ID` | Apple Team ID (10자리) |
| *(선택)* `APP_STORE_APPLE_ID` | App Store Connect → 앱 정보의 **숫자 Apple ID** (예: `1234567890`). 있으면 Apple 최신 업로드 명령(`--upload-package`)을 쓰고, 없으면 구형 명령으로 자동 대체합니다. |

**base64 로 바꾸는 방법 (파일을 그대로 붙이지 말고 문자로 바꿔서 넣습니다)**

- **맥(터미널)**:
  ```bash
  base64 -i 인증서.p12 | pbcopy      # 결과가 클립보드에 복사됨 → GitHub Secret 칸에 붙여넣기
  base64 -i 프로파일.mobileprovision | pbcopy
  ```
- **윈도우(PowerShell)**:
  ```powershell
  [Convert]::ToBase64String([IO.File]::ReadAllBytes("C:\경로\인증서.p12")) | Set-Clipboard
  [Convert]::ToBase64String([IO.File]::ReadAllBytes("C:\경로\프로파일.mobileprovision")) | Set-Clipboard
  ```
- **온라인 도구는 쓰지 마세요** (인증서가 유출될 수 있음). 명령어를 못 쓰면 도와줄 수 있는 분께 부탁하세요.

> 🔒 이런 파일(인증서·프로파일·키·비밀번호)은 **절대 GitHub 저장소에 파일로 올리지 마세요.** Secrets 에만 넣습니다.
> GitHub Secrets 는 등록한 뒤에는 값을 다시 볼 수 없고, 로그에도 가려집니다.

#### ③ 실행 → 자동 서명 → 자동 업로드

1. **Actions** 탭 → 왼쪽 **iOS 빌드 (클라우드)** → **Run workflow** → (기본값 `upload_to_app_store` 체크 유지) → **Run workflow**.
2. Secrets 7개가 모두 있으면 워크플로가 자동으로:
   1) 배포 인증서·프로파일을 설치 → 2) 서명된 아카이브를 만들고 → 3) **IPA** 를 내보내 **Artifact(`ios-signed-ipa`)** 로 올리고 → 4) **App Store Connect로 업로드**합니다.
   - 💡 2단계에서 이미 '서명 없음' 모드로 빌드가 성공하는지 확인한 뒤에 Secrets 를 넣는 것이 안전합니다.
3. 빌드 번호는 GitHub 실행 번호(`1, 2, 3 …`)를 자동으로 씁니다. 이미 올린 번호와 겹치지 않게 하려고 **매 실행마다 자동 증가**합니다.
4. 업로드 후 App Store Connect → **TestFlight** 에서 처리(Processing)가 끝나면 빌드를 볼 수 있습니다. (몇 분~한 시간)
5. 문제가 생기면 빨간 ❌ 단계를 펼쳐 로그의 마지막 오류 메시지를 확인하세요. 자주 있는 원인:
   - 프로비저닝 프로파일이 `kr.danbi.bangbanggokgok` 용 **App Store** 타입이 아님
   - `.p12` 비밀번호 또는 base64 값이 잘못됨
   - App Store Connect에 앱 자리(이름·번들 ID)가 아직 없음
   - API 키 권한이 부족함(App Manager 이상 권장)

---

### 3-C. Android 서명 AAB (Google Play 업로드용) — GitHub Actions

1. **Google Play Console** 개발자 계정 만들기 — 1회 $25 · <https://play.google.com/console/signup>
2. **업로드 키(keystore) 만들기** — Google Play에 올릴 때 앱의 "도장"이 되는 파일입니다. **분실하면 앱을 영원히 업데이트할 수 없으니** 비밀번호와 함께 꼭 백업하세요.
   - Android Studio가 있다면: **Build → Generate Signed App Bundle / APK → Android App Bundle → Create new** 로 만들고 `.jks` 파일을 저장.
   - 명령어(Java 필요: <https://adoptium.net> 에서 Java 21 설치)로 만들려면:
     ```bash
     keytool -genkeypair -v -keystore bangbanggokgok-upload.jks -keyalg RSA -keysize 2048 -validity 10000 -alias bangbanggokgok
     ```
     → 비밀번호를 두 번 입력하고 이름·회사·지역을 적으면 됩니다. 결과 파일: `bangbanggokgok-upload.jks`
3. GitHub 저장소 → **Settings → Secrets and variables → Actions → New repository secret** 로 4개 추가:

| Secret 이름 | 넣을 값 |
|---|---|
| `ANDROID_KEYSTORE_BASE64` | `.jks` 파일을 base64 로 바꾼 값 (위 맥/윈도우 명령에서 파일 이름만 바꾸면 됨) |
| `ANDROID_KEYSTORE_PASSWORD` | keystore 비밀번호 |
| `ANDROID_KEY_ALIAS` | 키 별칭 (위 예시로 만들었다면 `bangbanggokgok`) |
| `ANDROID_KEY_PASSWORD` | 키 비밀번호 (보통 keystore 비밀번호와 같게 함) |

4. **Actions → Android 빌드 (클라우드) → Run workflow**.
   - 디버그 APK(`android-debug-apk`)와 함께 **`android-release-aab`** 가 Artifacts에 생깁니다.
   - 버전 코드(`versionCode`)는 GitHub 실행 번호로 자동 증가합니다.
5. Google Play Console → 앱 만들기 → **내부 테스트(Internal testing)** 트랙에 `.aab` 업로드 → 테스터 초대 링크로 폰에 설치해 확인 → 준비되면 **프로덕션 → 심사 제출**.
   - 앱 콘텐츠(개인정보처리방침 URL, 데이터 안전 양식, 연령 등급 등)는 `BUILD_GUIDE.md` 5절과 `RELEASE_CHECKLIST.md` 를 참고하세요.
   - Google Play는 새 앱의 첫 업로드를 콘솔에서 직접 하는 것을 권장합니다. 첫 업로드 후에는 내부 테스트 트랙에 새 AAB를 계속 올릴 수 있습니다.

#### Codemagic으로 Android를 할 때 (대안)

`codemagic.yaml` 에 `android-debug` 와 `android-release` 워크플로도 들어 있습니다.

1. **Code signing identities → Android keystores → Add keystore** 로 `.jks` 를 올리고,
   **Reference name** 을 정확히 **`bangbanggokgok_keystore`** 로 입력합니다. (비밀번호·별칭도 함께 입력)
2. **Applications → Start new build → workflow** 에서 `Android 디버그 APK` 또는 `Android 서명 AAB` 선택.
3. Codemagic 무료 계정은 Linux 무료 시간이 아직 없어 Android도 Mac mini M2 무료 250분에서 차감됩니다. (초기 2027년에 Linux 무료 250분 추가 예정 — 4단계 참고) Android만 할 거라면 **GitHub Actions 쪽이 무료 한도에 훨씬 여유**합니다.

---

## 4단계. 무료 한도 · 요금 · 주의사항 (2026년 12월 말 기준)

> 요금과 무료 한도는 바뀔 수 있습니다. 아래 수치는 이 설명서를 만들 때 공식 문서에서 확인한 값이며,
> 결정하기 전에 각 서비스의 **요금제 페이지에서 최신 기준을 한 번 더 확인**하세요.

### GitHub Actions (GitHub Free · 비공개 저장소)

| 항목 | 2026-12 기준 |
|---|---|
| 무료 포함 사용량 | **월 $12 상당**의 compute 사용량 (모든 유료 러너가 이 금액에서 차감) |
| Linux 2-core 러너 | **$0.006/분** → $12 로 약 **2,000분** |
| macOS 3-core(M1) 러너 (`xcode-27`, `macos-latest` 등) | **$0.062/분** → $12 로 약 **193분** |
| Windows 러너 | $0.010/분 |
| 공개(public) 저장소 | 표준 러너 **무제한 무료** (단, 코드가 모두에게 공개됨) |
| Artifact 저장소 | 500MB (초과 시 $0.25/GB·월) · 캐시 10GB |
| 과금 방식 | 분 단위 **올림** 과금. 2026-12 기준 예전의 "macOS 10배 차감" 방식이 아니라 **달러 금액으로 한도에서 차감** |
| 한도 초과 시 | 결제 수단이 없으면 그 달의 남은 사용이 **차단**됨(요금이 자동 청구되지 않음) |

- 출처: GitHub Docs — *Actions runner pricing* (<https://docs.github.com/en/billing/reference/actions-runner-pricing>), *GitHub Actions billing* (<https://docs.github.com/en/billing/concepts/product-billing/github-actions>), *Product usage included with each plan* (<https://docs.github.com/en/billing/reference/product-usage-included>)
- 이 프로젝트의 워크플로는 **iOS(맥, 90분 타임아웃)·Android(리눅스, 60분 타임아웃)** 로 잡혀 있습니다. 실제로는 처음 빌드 기준 Android 약 7~12분, iOS 약 10~20분 정도로 예상합니다.
- macOS 러너는 사람이 몰리면 **시작이 늦어질 수 있다**고 GitHub이 안내합니다.
- **아끼는 법**: Android는 리눅스라 부담이 거의 없습니다. iOS 빌드는 필요할 때만 실행하고, 같은 실행을 취소·재실행하지 않도록 하세요(실패해도 사용한 분만큼 차감).

### Codemagic (개인 무료 플랜)

| 항목 | 2026-12 기준 |
|---|---|
| 무료 빌드 시간 | **Mac mini M2 월 250분** (2026-12-16 부터 500분 → 250분으로 줄어듦, 매월 1일 초기화) |
| Linux·Windows | 무료 시간 없음(유료 $0.045/분). **2027년 초에 Linux 무료 250분/월 추가 예정** |
| 동시 빌드 | 1개 · 빌드 1회 최대 **120분** |
| Artifact 보관 | 30일 |
| 유료(종량제) | Mac mini M2 $0.095/분 · M4 $0.114/분 · Linux/Windows $0.045/분 |
| 주의 | M2 머신 대기열이 길 수 있음(Codemagic이 직접 안내). Linux·M4·M4 Max 는 결제 수단을 등록한 유료 계정에서만 |

- 출처: Codemagic Pricing (<https://codemagic.io/pricing/>), Codemagic Docs — Pricing (<https://docs.codemagic.io/billing/pricing/>), Codemagic Blog — *Mac mini M2 queues and changes to the free plan* (2026-12-15, <https://blog.codemagic.io/m2-queue-and-free-plan-changes/>)
- 무료 250분에 iOS 빌드 한 번이 대개 15~25분 → 한 달에 **10번 안팎** 가능합니다.
- 요금·무료 한도는 언제든 바뀔 수 있으니 결제 전에 **요금제 페이지에서 최신 기준 확인** 필수.

### 꼭 지킬 주의사항

- 🔒 **인증서(.p12, .cer, .mobileprovision), API 키(.p8), keystore(.jks), 비밀번호**는 GitHub 저장소 파일로 **절대 올리지 마세요.** Secrets(또는 Codemagic의 암호화된 환경변수/Code signing identities)에만 넣습니다.
- 🗂 **`.github` 숨김 폴더**가 저장소 루트에 올라갔는지 확인하세요. 빠지면 Actions 탭에 워크플로가 나타나지 않습니다.
- 📁 저장소 루트에는 `package.json`, `capacitor.config.json`, `www/`, `codemagic.yaml`, `.github/` 가 **바로** 있어야 합니다. (`bangbanggokgok-app` 폴더가 한 겹 더 들어가면 안 됨)
- 🆔 `capacitor.config.json` 의 `appId`(`kr.danbi.bangbanggokgok`)를 바꾸면
  - GitHub iOS 워크플로는 자동으로 새 appId를 읽지만, **프로비저닝 프로파일과 App Store Connect 앱도 같은 번들 ID** 여야 합니다.
  - `codemagic.yaml` 의 `bundle_identifier` 도 같이 바꿔 주세요.
- 🔢 빌드 번호는 자동으로 올라갑니다(GitHub: 실행 번호, Codemagic: 빌드 번호). App Store Connect·TestFlight에 같은 번들 ID로 새 빌드를 올릴 때 **번호가 겹치면 거절**되니, 직접 수정하지 말고 그대로 두는 것이 좋습니다.
- 🧪 서명 설정을 넣은 뒤에도 **먼저 "서명 없는 검증 빌드"가 성공**하는지 확인하세요. 그래야 문제가 생겼을 때 서명 문제인지 코드 문제인지 구분할 수 있습니다.
- 🗑 인증서를 내려받은 뒤 PC의 다운로드 폴더에 방치하지 말고 비밀번호가 걸린 곳에 보관하세요.

### 어느 쪽을 쓸까요? (요약)

| 하고 싶은 일 | 추천 |
|---|---|
| 안드로이드 APK로 폰에서 먼저 써 보기 | **GitHub Actions** `Android 빌드` (무료, 설정 없음) |
| iOS 코드가 빌드되는지 확인 | **GitHub Actions** `iOS 빌드` 또는 **Codemagic** `ios-verify` |
| Google Play 업로드용 서명 AAB | **GitHub Actions** `Android 빌드` (+Secrets 4개) |
| App Store 업로드 (맥 없이 제일 쉽게) | **Codemagic** `ios-release` (+API 키·인증서 준비) |
| App Store 업로드 (이미 GitHub Actions에 익숙) | **GitHub Actions** `iOS 빌드` (+Secrets 7개) |

---

## 5단계. `BUILD_GUIDE.md` 로 돌아가기

컴퓨터(Xcode·Android Studio)로 직접 빌드하는 방법은 [`BUILD_GUIDE.md`](BUILD_GUIDE.md) 에 그대로 있습니다.
이 문서의 맨 처음 또는 `BUILD_GUIDE.md` 첫 부분에 있는 **"클라우드 빌드"** 안내 링크로 다시 돌아올 수 있습니다.

> 스토어 심사에 필요한 앱 설명·스크린샷·개인정보처리방침 문구는 [`RELEASE_CHECKLIST.md`](RELEASE_CHECKLIST.md) 를 참고하세요.
