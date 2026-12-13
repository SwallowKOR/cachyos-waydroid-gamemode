"""Supervise a private Cage display and a foreground Waydroid session."""

from __future__ import annotations

import fcntl
import json
import os
import re
import select
import shutil
import signal
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from threading import Event

from common import NAME, Profile, log_file, tr
from host import available_backends, checks, probe, runtime, screen_size, wayland_display

CAGE_TIMEOUT = 10
BOOT_TIMEOUT = 90


class LaunchError(Exception):
    pass


class Cancelled(Exception):
    pass


@contextmanager
def locked_log():
    path = log_file()
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    with (runtime() / f"{NAME}.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise LaunchError(
                tr("The launcher is already running.", "이미 실행 중인 런처가 있습니다.")
            ) from None
        with path.open("w", encoding="utf-8", buffering=1) as log:
            os.fchmod(log.fileno(), 0o600)
            yield log


def stop_child(child: subprocess.Popen):
    """Only signal the private group created by this launch."""
    if child.poll() is not None:
        return
    try:
        os.killpg(child.pid, signal.SIGTERM)
        try:
            child.wait(timeout=6)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    child.wait()


def cancelled(stop: Event):
    if stop.is_set():
        raise Cancelled


def cage_display(cage: subprocess.Popen, stop: Event, occupied: set[str]) -> str:
    deadline = time.monotonic() + CAGE_TIMEOUT
    # The only stdout expected here is from our primary client (display.py).
    while time.monotonic() < deadline and cage.poll() is None:
        cancelled(stop)
        if not select.select([cage.stdout], [], [], 0.15)[0]:
            continue
        line = os.read(cage.stdout.fileno(), 256).decode(errors="replace").strip()
        if not line:
            break
        if not re.fullmatch(r"wayland-\d+", line) or line in occupied:
            break
        path = runtime() / line
        if not path.is_symlink() and path.is_socket():
            return line
        break
    raise LaunchError(
        tr(
            "Cage could not create a display. Try another backend and check the log.",
            "Cage 화면을 만들지 못했습니다. 다른 화면 모드를 선택하고 로그를 확인하세요.",
        )
    )


def output_name(env: dict) -> str | None:
    try:
        outputs = json.loads(probe("wlr-randr", "--json", env=env, timeout=3))
        return next((o["name"] for o in outputs if o.get("enabled")), None)
    except (ValueError, KeyError, TypeError, AttributeError, subprocess.CalledProcessError):
        # Older versions have only the human-readable listing.
        text = probe("wlr-randr", env=env, timeout=3)
        match = re.search(r"^(\S+)\s", text, re.M)
        return match[1] if match else None


def resize_cage(env: dict, size: str, log):
    if size == "auto" or not shutil.which("wlr-randr"):
        print("Using Cage's default output size.", file=log)
        return
    try:
        name = output_name(env)
        if name:
            probe("wlr-randr", "--output", name, "--custom-mode", size, env=env, timeout=4)
            print(f"Cage output {name}: {size}", file=log)
            return
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"wlr-randr: {exc}", file=log)
    print("Could not resize Cage. Keeping its default mode.", file=log)


@contextmanager
def display(profile: Profile, stop: Event, log, size: str):
    env = dict(os.environ, XDG_RUNTIME_DIR=str(runtime()))
    env.pop("WAYLAND_SOCKET", None)
    if profile.backend == "native":
        yield dict(env, WAYLAND_DISPLAY=wayland_display()), None
        return

    for backend in available_backends(profile.backend):
        cancelled(stop)
        host = dict(env, WLR_BACKENDS=backend)
        if backend == "x11":
            host.pop("WAYLAND_DISPLAY", None)
        else:
            host["WAYLAND_DISPLAY"] = wayland_display()
        # Snapshot before spawn. A stale WAYLAND_DISPLAY can become valid
        # when Cage reuses that name. Never resize any pre-existing socket.
        occupied = {p.name for p in runtime().glob("wayland-*") if p.is_socket()}
        print(f"Starting Cage ({backend})", file=log)
        cage = subprocess.Popen(
            ["cage", "--", sys.executable, "-I", str(Path(__file__).with_name("display.py"))],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=log,
            start_new_session=True,
            env=host,
        )
        try:
            try:
                nested = cage_display(cage, stop, occupied)
            except LaunchError as exc:
                print(exc, file=log)
                continue
            guest = dict(env, WAYLAND_DISPLAY=nested)
            resize_cage(guest, size, log)
            yield guest, cage
            return
        finally:
            stop_child(cage)
            cage.stdout.close()
    raise LaunchError(
        tr(
            "Cage failed to start. Check the display mode and launcher log.",
            "Cage를 시작하지 못했습니다. 화면 모드와 실행 로그를 확인하세요.",
        )
    )


def android(profile: Profile, env: dict, cage, stop: Event, log, report):
    # Both commands start a foreground session when no session exists. Waydroid
    # itself queues the requested action until Android's user-unlocked callback.
    action = ["app", "launch", profile.package] if profile.package else ["show-full-ui"]
    print(f"waydroid {' '.join(action)} on {env['WAYLAND_DISPLAY']}", file=log)
    cancelled(stop)
    child = subprocess.Popen(
        ["waydroid", *action],
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    try:
        deadline = time.monotonic() + BOOT_TIMEOUT
        ready = False
        while not stop.is_set():
            if child.poll() is not None or (cage and cage.poll() is not None):
                if not ready or child.returncode not in (None, 0):
                    raise LaunchError(
                        tr(
                            "Waydroid exited early. Check the container service and launcher log.",
                            "Waydroid가 일찍 종료됐습니다. 컨테이너 서비스와 실행 로그를 확인하세요.",
                        )
                    )
                return
            if not ready:
                left = deadline - time.monotonic()
                if left <= 0:
                    raise LaunchError(
                        tr(
                            "Android boot timed out. Check waydroid log in Desktop Mode.",
                            "Android 부팅 시간이 초과됐습니다. 데스크톱 모드에서 waydroid log를 확인하세요.",
                        )
                    )
                try:
                    result = probe(
                        "waydroid", "prop", "get", "sys.boot_completed", env=env, timeout=min(3, left)
                    )
                    ready = "1" in result.splitlines() and child.poll() is None
                except subprocess.SubprocessError:
                    pass
                if ready:
                    report("running")
            stop.wait(0.3 if ready else 0.8)
    finally:
        stop_child(child)


def launch(profile: Profile, stop: Event, report, *, preferred_size: str = "auto"):
    try:
        with locked_log() as log:

            def progress(phase):
                print(phase, file=log)
                report(phase)

            try:
                progress("checking")
                for row in checks(profile, detailed=False):
                    print(f"{row.name}: {row.detail}", file=log)
                    if row.level == "error":
                        raise LaunchError(row.detail)
                cancelled(stop)
                progress("display")
                size = profile.resolution
                if size == "auto" and profile.backend != "native":
                    size = preferred_size if preferred_size != "auto" else screen_size()
                with display(profile, stop, log, size) as (env, cage):
                    progress("booting")
                    android(profile, env, cage, stop, log, progress)
            except (LaunchError, OSError) as exc:
                print(exc, file=log)
                raise
            finally:
                print("Finished", file=log)
    except Cancelled:
        pass
    except OSError as exc:
        raise LaunchError(str(exc)) from exc
