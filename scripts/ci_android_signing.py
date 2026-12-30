#!/usr/bin/env python3
"""방방곡곡 — 클라우드(GitHub Actions / Codemagic) 릴리스 빌드 도우미

`npx cap add android` 가 새로 만드는 android/app/build.gradle 에는
release 서명 설정이 없습니다. 그래서 ./gradlew bundleRelease 를 그대로 돌리면
서명되지 않은 AAB 가 나옵니다(Google Play 에 올릴 수 없음).

이 스크립트는 그 파일을 한 번 패치해서:
  1) signingConfigs.release 가 환경 변수의 keystore 정보를 읽게 하고
     (GitHub Actions: ANDROID_KEYSTORE_PATH / ANDROID_KEYSTORE_PASSWORD / ANDROID_KEY_ALIAS / ANDROID_KEY_PASSWORD
      Codemagic:      CM_KEYSTORE_PATH / CM_KEYSTORE_PASSWORD / CM_KEY_ALIAS / CM_KEY_PASSWORD)
  2) buildTypes.release 가 그 서명 설정을 쓰게 하고
  3) versionCode / versionName 을 VERSION_CODE / VERSION_NAME 환경 변수에서 읽게 합니다.

여러 번 실행해도 안전합니다(이미 패치되어 있으면 그대로 둡니다).

사용법:
  python3 scripts/ci_android_signing.py                        # android/app/build.gradle 자동 찾기
  python3 scripts/ci_android_signing.py path/to/build.gradle   # 파일 지정
"""

import re
import sys
from pathlib import Path

MARKER = "// [ci-android-signing]"
ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    gradle_path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "android" / "app" / "build.gradle"

    if not gradle_path.exists():
        print(f"[ci-android-signing] 파일이 없습니다: {gradle_path}", file=sys.stderr)
        print("  먼저 `npx cap add android` 로 android 폴더를 만들어 주세요.", file=sys.stderr)
        return 1

    src = gradle_path.read_text(encoding="utf-8")
    original = src

    if MARKER in original:
        print(f"[ci-android-signing] 이미 패치되어 있습니다: {gradle_path}")
        return 0

    # 1) buildTypes > release 블록에 signingConfig signingConfigs.release 추가
    new_src, n = re.subn(
        r"(buildTypes\s*\{\s*release\s*\{)",
        rf"\1\n            signingConfig signingConfigs.release {MARKER}",
        src,
        count=1,
    )
    if n == 0:
        print("[ci-android-signing] buildTypes { release { ... } } 블록을 찾지 못했습니다.", file=sys.stderr)
        return 1
    src = new_src

    # 2) signingConfigs 블록을 buildTypes 바로 앞에 추가 (이미 있으면 건드리지 않음)
    if not re.search(r"\bsigningConfigs\s*\{", original):
        signing_configs = "\n".join(
            [
                f"    {MARKER} 클라우드 빌드용 릴리스 서명 — keystore 정보는 환경 변수에서 읽음",
                "    signingConfigs {",
                "        release {",
                '            def ksPath = System.getenv("ANDROID_KEYSTORE_PATH") ?: System.getenv("CM_KEYSTORE_PATH")',
                "            if (ksPath) {",
                "                storeFile file(ksPath)",
                '                storePassword System.getenv("ANDROID_KEYSTORE_PASSWORD") ?: System.getenv("CM_KEYSTORE_PASSWORD")',
                '                keyAlias System.getenv("ANDROID_KEY_ALIAS") ?: System.getenv("CM_KEY_ALIAS")',
                '                keyPassword System.getenv("ANDROID_KEY_PASSWORD") ?: System.getenv("CM_KEY_PASSWORD")',
                "            }",
                "        }",
                "    }",
                "",
            ]
        )
        bt_idx = src.find("buildTypes")
        line_start = src.rfind("\n", 0, bt_idx) + 1
        src = src[:line_start] + signing_configs + src[line_start:]

    # 3) versionCode / versionName 을 환경 변수에서 읽게 함
    src = re.sub(
        r"versionCode\s+\d+",
        f'versionCode (System.getenv("VERSION_CODE") ?: "1").toInteger() {MARKER}',
        src,
        count=1,
    )
    src = re.sub(
        r'versionName\s+"[^"]*"',
        f'versionName (System.getenv("VERSION_NAME") ?: "1.0.0") {MARKER}',
        src,
        count=1,
    )

    gradle_path.write_text(src, encoding="utf-8")
    print(f"[ci-android-signing] 패치 완료: {gradle_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
