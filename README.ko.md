# Waydroid Game Mode 한국어판

[English](README.md) · **한국어** · [테스트 방법과 패키지 목록](docs/testing.ko.md) · [MIT 라이선스](LICENSE)

**CachyOS Handheld**의 Steam 게임 모드에서 Android 홈이나 원하는 앱을 열 수 있습니다. 방향 패드, 터치, 키보드로 실행 대상과 해상도, 화면 모드를 바꾸면 다음 실행에도 설정이 유지됩니다.

![1280 × 800 해상도의 한국어 Waydroid Game Mode 런처](docs/launcher-ko.png)

## 데스크톱 모드에서 설치하기

[설치 ZIP 다운로드](https://github.com/SwallowKOR/cachyos-waydroid-gamemode/archive/refs/heads/main.zip) 후 압축을 풀고 **Waydroid Game Mode 한국어판 설치**(`Install-ko.desktop`)를 여세요. 시스템 언어와 관계없이 설치 과정과 런처 메뉴가 한국어로 표시됩니다.

설치 아이콘이 열리지 않으면 압축을 푼 폴더에서 터미널을 열고 `bash install.sh --lang ko`를 실행하세요. **한국어 단일 설치 파일**을 받았다면 다운로드한 폴더에서 `bash waydroid-gamemode-installer-ko.sh`를 실행하면 됩니다. 어느 방법이든 일반 사용자로 한 번만 실행하세요.

같은 ZIP 안의 `Install.desktop`은 영문판입니다. 두 버전을 설치하면 바로가기가 각각 만들어지고, 런처 설정과 Android 앱 및 저장 데이터는 공유됩니다. Android 자체의 언어 설정은 유지됩니다.

1. 필요한 패키지를 설치한 뒤 Waydroid를 처음 쓰는 경우 Android 이미지를 고르세요. **y**는 기본 이미지(Vanilla), **g**는 Google 앱 포함 이미지(GAPPS), **Enter**는 건너뛰기입니다. GAPPS는 [기기 인증](https://docs.waydro.id/faq/google-play-certification)이 필요할 수 있습니다. 기존 Waydroid 설정은 유지됩니다.
2. Steam에 등록할지 물어보면 **y**를 입력하세요. 기존에 등록한 경우 중복으로 추가할 필요가 없습니다.
3. Steam 라이브러리에 **Waydroid Game Mode (한국어)**가 있는지 확인하세요. 자동 등록 도구가 없거나 추가되지 않았다면 **게임 → 비 Steam 게임을 내 라이브러리에 추가**에서 선택하세요. 직접 찾을 때는 `~/.local/bin/waydroid-gamemode-ko`를 지정합니다. **Proton 호환성 강제 사용은 꺼 두세요.**
4. 게임 모드로 돌아가 처음에는 **Android 홈**을 실행하세요. Android 잠금이 풀린 뒤 Waydroid가 앱 바로가기를 만들면 다음 실행부터 설치한 앱을 고를 수 있습니다.

관리자 권한은 빠진 패키지를 설치하거나 처음에 Android 이미지를 받을 때만 사용합니다. Waydroid 호환 커널과 그래픽 드라이버, D-Bus를 사용할 수 있는 그래픽 세션이 필요합니다. [Waydroid 공식 설치 가이드](https://docs.waydro.id/usage/install-on-desktops)

## 조작하기

| 동작 | 게임패드 | 키보드 |
| --- | --- | --- |
| 이동, 목록 탐색 | 방향 패드 | 방향키 |
| 선택 | A / 아래쪽 버튼 | Enter |
| 뒤로, 런처 닫기 | B / 오른쪽 버튼 | Esc |

터치로 항목을 눌러도 됩니다. 패드가 인식되지 않으면 Steam Input에서 위 키를 매핑하세요. 런처 조작과 Android 게임의 패드 지원은 별개입니다. 게임 모드에서 세션을 끝낼 때는 Steam 메뉴에서 **게임 종료**를 선택하세요.

## 화면 모드 고르기

| 모드 | 사용 방법 |
| --- | --- |
| 자동 | Gamescope에서는 X11/XWayland, Wayland 데스크톱에서는 Wayland로 Cage를 먼저 실행합니다. 화면 생성이 실패하면 사용 가능한 다른 방식을 시도합니다. |
| Cage · X11 / XWayland | 게임 모드에서 검은 화면이 보이면 먼저 시도하세요. |
| Cage · Wayland | 현재 Wayland 화면 안에서 Cage를 실행합니다. |
| Wayland Direct | Cage 없이 기존 Wayland 화면을 사용합니다. 해상도는 시스템 설정을 따릅니다. |

해상도는 Cage 안의 가상 출력에만 적용합니다. 적용할 수 없으면 기본 크기를 유지합니다. 호스트 모니터 설정이나 `kernel.pid_max`를 바꾸지 않으며, 기존에 열린 Waydroid 세션을 강제로 종료하지 않습니다.

## Steam 실행 옵션과 터미널

한국어판은 Steam 실행 옵션을 비워 둬도 한국어 메뉴가 열립니다. Android 홈으로 바로 들어가려면 `--launch`, 특정 앱만 열려면 해당 패키지 ID를 넣으세요. 기존 영문판 바로가기를 그대로 쓸 때는 실행 옵션에 `--lang ko`를 추가하면 한국어로 열 수 있습니다.

```bash
~/.local/bin/waydroid-gamemode-ko --check
~/.local/bin/waydroid-gamemode-ko --list-apps
~/.local/bin/waydroid-gamemode-ko --launch --backend x11 --resolution 1280x800
~/.local/bin/waydroid-gamemode-ko com.android.settings
```

직접 실행할 때도 별도 옵션이 없으면 저장한 화면 모드와 해상도를 사용합니다. 새 프로젝트의 `waydroid-cage.sh [패키지 ID]`는 이전처럼 메뉴 없이 실행합니다. 2025년에 바탕화면에 따로 받은 파일은 자동으로 바뀌지 않으니, 기존 Steam 바로가기의 대상을 새 런처로 바꿔 주세요.

## 문제가 있을 때

- **게임 모드에서 바로 꺼짐** — 바로가기 대상과 Proton 설정을 확인하고 **시스템 점검**을 여세요. [이슈 #1](https://github.com/SwallowKOR/cachyos-waydroid-gamemode/issues/1)에서 언급된 실행 중 `sudo` 호출을 없앴습니다.
- **다른 세션이 실행 중** — Android에서 작업을 저장한 뒤 기존 세션에서 `waydroid session stop`을 실행하세요.
- **초기화가 필요함** — 데스크톱 모드에서 `sudo waydroid init`을 한 번 실행하세요. 서비스 자동 시작에 실패하면 `sudo systemctl start waydroid-container.service`를 시도하세요.
- **부팅 시간 초과** — 90초가 지나면 기다림을 중단합니다. 데스크톱 모드의 `waydroid status`와 `waydroid log`를 확인하세요. 먼저 데스크톱에서 Android가 실행되는지 확인하세요. ARM 전용 게임, DRM, 안티치트 호환성은 앱마다 다릅니다.
- **앱 목록이 비어 있음** — Android를 먼저 실행하고 앱을 설치하세요. Waydroid가 내보낸 `waydroid.*.desktop` 중 표시 가능한 앱을 보여 줍니다. 패키지 ID로 직접 실행할 수도 있습니다.

최근 로그는 `~/.local/state/waydroid-gamemode/launcher.log`, 설정은 `~/.config/waydroid-gamemode/settings.json`에 있습니다. XDG 경로를 변경했다면 해당 경로를 사용합니다. 점검 결과를 공유하기 전 개인 경로와 앱 이름을 확인하세요.

## 업데이트와 제거

새 버전의 한국어판 설치 프로그램을 다시 실행하면 업데이트됩니다. 기존 Steam 바로가기를 유지하세요. 패키지를 직접 설치했다면 `bash install.sh --lang ko --no-deps`로 런처 파일만 설치할 수 있습니다.

```bash
bash "${XDG_DATA_HOME:-$HOME/.local/share}/waydroid-gamemode/install.sh" --lang ko --uninstall
```

이 명령은 공용 런처와 영문판·한국어판의 데스크톱 바로가기를 함께 제거합니다. Steam 바로가기는 라이브러리에서 따로 제거하세요. Waydroid, Android 데이터, 시스템 패키지, 런처 설정과 로그는 유지됩니다.
