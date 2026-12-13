"""Command-line and GUI entry point. CLI use does not require PyQt6."""

import argparse
import os
import signal
import sys
from threading import Event

import common
from common import BACKENDS, NAME, VERSION, Profile, installed_apps, log_file, phase_label, tr
from host import checks, gamescope, prepare_environment, wayland_display
from session import LaunchError, launch


def main():
    parser = argparse.ArgumentParser(
        prog=NAME, description="Launch Waydroid in Steam Game Mode. Opens the GUI by default."
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("package", nargs="?", help="launch an Android app by package ID")
    modes.add_argument("--launch", action="store_true", help="launch the full Android UI without the menu")
    modes.add_argument("--gui", action="store_true", help="open the graphical launcher")
    modes.add_argument("--check", action="store_true", help="check dependencies, display and session status")
    modes.add_argument("--list-apps", action="store_true", help="list apps exported by Waydroid")
    parser.add_argument("--backend", choices=BACKENDS, help="Cage backend, or native for direct Wayland")
    parser.add_argument("--resolution", metavar="WIDTHxHEIGHT", help="Cage output size or auto")
    parser.add_argument("--lang", choices=("en", "ko"), help="launcher language (default: system)")
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    args = parser.parse_args()
    if args.lang:
        common.LANGUAGE = args.lang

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
        print(f"Log: {log_file()}")
        return int(any(row.level == "error" for row in rows))

    if direct:
        stop = Event()
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(sig, lambda *_: stop.set())
        try:
            launch(profile, stop, lambda phase: print(phase_label(phase), flush=True))
        except LaunchError as exc:
            print(f"{exc}\nLog: {log_file()}", file=sys.stderr)
            return 1
        return 0

    if display := wayland_display():
        os.environ["WAYLAND_DISPLAY"] = display
    if os.getenv("DISPLAY") and (gamescope() or not display):
        os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
    if not (os.getenv("DISPLAY") or wayland_display() or os.getenv("QT_QPA_PLATFORM")):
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
