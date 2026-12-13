# 설치 환경과 테스트

[English](testing.md) · [한국어 설치 안내](../README.ko.md)

## CachyOS 패키지

설치 프로그램이 필요한 패키지를 확인하게 하려면 `bash install.sh --lang ko`를 실행하세요. 최신 Arch 기반 시스템에서 패키지를 직접 설치하는 경우 아래 명령을 사용할 수 있습니다. 이미 다른 패키지로 Waydroid를 설치했다면 기존 설치를 유지하세요.

```sh
sudo pacman -S --needed waydroid cage wlr-randr xorg-xdpyinfo xorg-xwayland \
    python python-pyqt6 qt6-svg qt6-wayland python-evdev
bash install.sh --lang ko --no-deps
```

Python 3.10 이상이 필요합니다. 터미널 명령은 Qt 없이 실행할 수 있습니다. GUI에는 PyQt6, Qt SVG, 현재 세션에 맞는 Qt 플랫폼 플러그인이 필요합니다. 게임패드용 evdev는 선택 사항입니다. 런처를 관리자 권한으로 실행하거나 입력 장치의 권한을 바꿀 필요는 없습니다.

Waydroid에는 Android Binder를 지원하는 커널이 필요합니다. Android 초기화는 데스크톱 모드에서 진행하세요. Arch 기본 패키지는 D-Bus를 통해 `waydroid-container.service`를 시작할 수 있습니다. 자동 시작이 비활성화된 배포판에서는 서비스를 따로 시작하세요. 런처는 시스템 서비스의 자동 시작 설정을 변경하지 않습니다.

## 자동 테스트

프로젝트 폴더에서 일반 사용자로 실행하세요. 테스트는 임시 홈 디렉터리와 모의 패키지 명령, 모의 Android 세션을 사용합니다. Qt 테스트는 화면을 띄우지 않고 실행되며 PyQt6이 없으면 건너뜁니다.

```sh
python3 -m unittest discover -s tests -v
shellcheck install.sh waydroid-cage.sh waydroid-gamemode waydroid-gamemode-ko tools/*.sh tests/*.sh
desktop-file-validate Install.desktop Install-ko.desktop
ruff check launcher tests
ruff format --check launcher tests
```

화면 호환성을 더 확인하려면 Cage, Xwayland, Xvfb, `xvfb-run`, `xauth`, `wlr-randr`, `xdpyinfo`를 설치하고 `bash tests/cage-smoke.sh`를 실행하세요. 별도 X 서버와 가상 Wayland 환경에서 Cage 출력 해상도와 기존 스크립트의 두 실행 방식을 확인합니다. Waydroid 명령만 모의로 실행하므로 Android 이미지는 필요하지 않습니다.

## 단일 설치 파일 만들기

| 언어 | 빌드 명령 | 생성되는 파일 |
| --- | --- | --- |
| 영어 | `bash tools/build-installer.sh` | `waydroid-gamemode-installer.sh` |
| 한국어 | `bash tools/build-installer.sh --lang ko` | `waydroid-gamemode-installer-ko.sh` |

두 명령 모두 SHA-256 해시를 출력합니다. 설치 파일에는 공용 런처 코드, 그림, 설치 프로그램과 라이선스가 들어 있으며 언어에 맞는 바로가기를 추가합니다. 설치할 때 Git은 필요하지 않습니다. 누락된 패키지와 Android 이미지를 받으려면 인터넷이 필요합니다.

## 핸드헬드 실기기 점검

1. Steam과 같은 사용자 계정으로 데스크톱 모드에서 공백이 있는 경로에 ZIP을 푸세요. `Install.desktop`과 `Install-ko.desktop`이 시스템 언어와 관계없이 각각 영어와 한국어로 실행되는지 확인하세요. 기존 이미지가 있으면 다운로드 단계가 생략되어야 합니다. 일반 Waydroid 세션에서 Android가 시작되는지 확인한 뒤 작업을 저장하고 종료하세요.
2. **시스템 점검**에서 화면과 컨테이너 상태를 확인하고 **Android 홈**을 실행하세요. 화면 회전, 터치 위치, 소리, Wi-Fi, 키보드 입력을 확인하고 런처에서 개별 앱도 실행해 보세요.
3. 게임 모드에서 Proton을 끄고 방향 패드와 A, B 버튼을 확인하세요. 기본 해상도와 1280 × 720에서 각각 테스트하세요. 절전 모드에서 복귀한 뒤 다시 확인하고, 가능하면 독이나 외부 모니터도 연결해 보세요.
4. 부팅 도중과 부팅 완료 후에 각각 Steam 메뉴에서 게임을 종료하세요. `waydroid status`가 세션 종료를 표시하고 재실행이 가능한지 확인하세요. 다른 Cage 프로세스와 시스템 화면 설정은 유지되어야 합니다.
5. 별도의 Waydroid 세션을 열고 런처가 기존 세션을 그대로 유지하면서 충돌을 안내하는지 확인하세요. 런처를 제거한 뒤 Android 데이터도 그대로인지 확인하세요.

문제를 제보할 때는 기기 모델, 커널, 화면 모드, 패키지 버전과 문제가 발생한 단계를 알려 주세요. 점검 결과와 로그에 개인 정보가 있는지 먼저 확인하세요.
