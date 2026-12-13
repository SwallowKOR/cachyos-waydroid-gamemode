"""Command-line and GUI entry point. CLI use does not require PyQt6."""

import argparse
import signal
import sys
from threading import Event

import common
from common import BACKENDS, NAME, VERSION, Profile, command_name, installed_apps, log_file, phase_label, tr
from host import checks, prepare_environment, prepare_gui_environment
from session import LaunchError, launch


def main():
    # Resolve the language before argparse formats --help or error messages.
    language = argparse.ArgumentParser(prog=NAME, add_help=False, allow_abbrev=False)
    option = language.add_argument("--lang", choices=("en", "ko"), default="en")
    common.LANGUAGE = language.parse_known_args()[0].lang
    option.help = tr("launcher language (default: English)", "런처 언어 (en 영어, ko 한국어)")
    parser = argparse.ArgumentParser(
        prog=command_name(),
        parents=[language],
        add_help=False,
        allow_abbrev=False,
        description=tr(
            "Launch Waydroid in Steam Game Mode. Opens the GUI by default.",
            "Steam 게임 모드에서 Waydroid를 실행합니다. 기본으로 한국어 메뉴가 열립니다.",
        ),
    )
    parser.add_argument("-h", "--help", action="help", help=tr("show this help and exit", "도움말 보기"))
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "package", nargs="?", help=tr("launch an Android app by package ID", "패키지 ID로 앱 실행")
    )
    modes.add_argument(
        "--launch", action="store_true", help=tr("open Android home directly", "Android 홈 바로 실행")
    )
    modes.add_argument("--gui", action="store_true", help=tr("open the graphical launcher", "런처 메뉴 열기"))
    modes.add_argument(
        "--check",
        action="store_true",
        help=tr("check dependencies, display and session status", "패키지, 화면 및 세션 상태 점검"),
    )
    modes.add_argument(
        "--list-apps", action="store_true", help=tr("list apps exported by Waydroid", "Waydroid 앱 목록 보기")
    )
    parser.add_argument(
        "--backend",
        choices=BACKENDS,
        help=tr(
            "Cage backend, or native for direct Wayland", "Cage 화면 모드 또는 Wayland 직접 연결(native)"
        ),
    )
    parser.add_argument(
        "--resolution",
        metavar="WIDTHxHEIGHT",
        help=tr("Cage output size or auto", "Cage 출력 해상도 또는 auto"),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {VERSION}",
        help=tr("show the version and exit", "버전 보기"),
    )
    args = parser.parse_args()

    if args.list_apps:
        for package, label in installed_apps().items():
            print(f"{package}\t{label}")
        return 0

    prepare_environment()
    saved = Profile.load()
    direct = args.launch or args.package is not None
    try:
        profile = Profile(
            args.backend or saved.backend,
            args.resolution or saved.resolution,
            (args.package or "") if direct else saved.package,
        )
    except ValueError as exc:
        parser.error(str(exc))

    if args.check:
        rows = checks(profile)
        for row in rows:
            print(f"[{row.level.upper()}] {row.name}: {row.detail}")
        print(tr("Log", "로그"), log_file(), sep=": ")
        return int(any(row.level == "error" for row in rows))

    if direct:
        stop = Event()
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(sig, lambda *_: stop.set())
        try:
            launch(profile, stop, lambda phase: print(phase_label(phase), flush=True))
        except LaunchError as exc:
            print(exc, file=sys.stderr)
            print(tr("Log", "로그"), log_file(), sep=": ", file=sys.stderr)
            return 1
        return 0

    if not prepare_gui_environment():
        parser.error(
            tr(
                "No display available. Use --check to run diagnostics.",
                "화면이 없습니다. --check로 시스템을 점검하세요.",
            )
        )
    try:
        from gui import run
    except ImportError as exc:
        print(
            f"{exc}\n"
            + tr(
                "Run install.sh to install PyQt6, or use --launch for CLI mode.",
                "install.sh로 PyQt6를 설치하거나 --launch를 사용하세요.",
            ),
            file=sys.stderr,
        )
        return 1
    return run(profile)


if __name__ == "__main__":
    sys.exit(main())
