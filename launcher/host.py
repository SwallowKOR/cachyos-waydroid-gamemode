"""Read-only host probes. No privileged launch commands or display changes."""

from __future__ import annotations

import os
import platform
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from common import Profile, tr, valid_size


def probe(*args: str, timeout: float = 5, env: dict | None = None) -> str:
    result = subprocess.run(
        args,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        timeout=timeout,
        check=True,
    )
    return result.stdout.strip()


def runtime() -> Path:
    return Path(os.getenv("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")


def gamescope() -> bool:
    desktops = ("XDG_CURRENT_DESKTOP", "XDG_SESSION_DESKTOP", "DESKTOP_SESSION")
    return bool(os.getenv("GAMESCOPE_WAYLAND_DISPLAY")) or any(
        "gamescope" in os.getenv(key, "").lower() for key in desktops
    )


def prepare_environment():
    # Gamescope exports the game X server separately. Never guess ":0"
    # or substitute it for an explicit per-game display and Xauthority.
    fallback = os.getenv("STEAM_GAME_DISPLAY_0", "")
    if gamescope() and not os.getenv("DISPLAY") and re.fullmatch(r":\d+(?:\.\d+)?", fallback):
        os.environ["DISPLAY"] = fallback
    if not os.getenv("XDG_RUNTIME_DIR") and runtime().is_dir():
        os.environ["XDG_RUNTIME_DIR"] = str(runtime())


def wayland_display() -> str:
    for key in ("WAYLAND_DISPLAY", "GAMESCOPE_WAYLAND_DISPLAY"):
        name = os.getenv(key)
        if name and (runtime() / name).is_socket():
            return name
    return ""


def available_backends(requested: str) -> list[str]:
    candidates = []
    if wayland_display():
        candidates.append("wayland")
    if os.getenv("DISPLAY"):
        candidates.append("x11")
    if requested == "auto":
        return candidates[::-1] if gamescope() else candidates
    if requested == "native":
        return ["native"] if "wayland" in candidates else []
    return [requested] if requested in candidates else []


def prepare_gui_environment() -> bool:
    if display := wayland_display():
        os.environ["WAYLAND_DISPLAY"] = display
    if not os.getenv("QT_QPA_PLATFORM"):
        # Qt tries this list in order. A stale DISPLAY must not make the
        # launcher abort before the user can choose a working backend.
        choices = available_backends("auto")
        if not choices:
            return False
        os.environ["QT_QPA_PLATFORM"] = ";".join("xcb" if b == "x11" else b for b in choices)
    return True


def screen_size() -> str:
    if os.getenv("DISPLAY") and shutil.which("xdpyinfo"):
        try:
            text = probe("xdpyinfo", env={**os.environ, "LC_ALL": "C"}, timeout=3)
            match = re.search(r"dimensions:\s+(\d+x\d+)\s", text)
            if match and valid_size(match[1]):
                return match[1]
        except (OSError, subprocess.SubprocessError):
            pass
    return "auto"


@dataclass(frozen=True)
class Check:
    name: str
    detail: str
    level: str = "ok"


def session_check() -> Check:
    if not shutil.which("waydroid"):
        return Check(
            "Waydroid",
            tr("Missing. Run install.sh.", "설치되지 않았습니다. install.sh를 실행하세요."),
            "error",
        )
    try:
        status = probe("waydroid", "status", timeout=8)
    except (OSError, subprocess.SubprocessError):
        return Check(
            "Waydroid",
            tr(
                "Could not run waydroid status. Check D-Bus and the container service.",
                "waydroid status 실패. D-Bus와 컨테이너 서비스를 확인하세요.",
            ),
            "error",
        )
    if "not initialized" in status.lower():
        return Check(
            "Waydroid",
            tr(
                "Initialize in Desktop Mode with sudo waydroid init.",
                "데스크톱 모드에서 sudo waydroid init을 실행하세요.",
            ),
            "error",
        )
    if re.search(r"^Session:\s+RUNNING\b", status, re.M):
        return Check(
            "Waydroid",
            tr(
                "Another session is active. Save your work and run waydroid session stop first.",
                "다른 세션이 실행 중입니다. 작업을 저장한 뒤 waydroid session stop을 실행하세요.",
            ),
            "error",
        )
    if not re.search(r"^Session:\s+STOPPED\b", status, re.M):
        return Check(
            "Waydroid",
            tr(
                "Cannot confirm session state. Check waydroid status.",
                "세션 상태를 확인할 수 없습니다. waydroid status를 확인하세요.",
            ),
            "error",
        )
    return Check("Waydroid", tr("Initialized · no active session", "초기화 완료 · 대기 중"))


def kernel_check() -> Check:
    """Binder can be built in, already loaded or an on-demand kernel module."""
    release = platform.release()
    try:
        if re.search(r"\bbinder\s*$", Path("/proc/filesystems").read_text(), re.MULTILINE):
            return Check("Linux", f"{release} · BinderFS")
        if (
            Path("/sys/module/binder_linux").is_dir()
            or shutil.which("modinfo")
            and probe("modinfo", "-F", "filename", "binder_linux", timeout=2)
        ):
            return Check("Linux", f"{release} · binder_linux")
    except (OSError, subprocess.SubprocessError):
        pass
    return Check(
        "Linux",
        f"{release} · "
        + tr(
            "Binder support unconfirmed. Check the kernel if Android fails to start.",
            "Binder 지원 미확인. Android가 시작되지 않으면 커널 지원을 확인하세요.",
        ),
        "warn",
    )


def checks(profile: Profile, *, detailed: bool = True) -> list[Check]:
    rows = []
    if os.geteuid() == 0:
        rows.append(
            Check(
                "User",
                tr("Run as your normal user, without sudo.", "sudo를 빼고 일반 사용자로 실행하세요."),
                "error",
            )
        )
    if not runtime().is_dir():
        rows.append(
            Check(
                "XDG_RUNTIME_DIR",
                tr("Log in to a graphical session.", "그래픽 세션에서 로그인하세요."),
                "error",
            )
        )
    rows.append(session_check())
    choices = available_backends(profile.backend)
    if choices:
        rows.append(
            Check(
                tr("Display", "디스플레이"),
                ("Gamescope · " if gamescope() else "")
                + " → ".join(
                    {"x11": "X11 / XWayland", "wayland": "Wayland", "native": "Wayland (native)"}[b]
                    for b in choices
                ),
            )
        )
    else:
        rows.append(
            Check(
                tr("Display", "디스플레이"),
                tr(
                    "Display unavailable. Choose Auto and check DISPLAY / WAYLAND_DISPLAY.",
                    "사용할 화면이 없습니다. 자동 모드와 DISPLAY / WAYLAND_DISPLAY를 확인하세요.",
                ),
                "error",
            )
        )
    if profile.backend != "native":
        cage = shutil.which("cage")
        rows.append(
            Check(
                "Cage",
                cage or tr("Missing. Run install.sh.", "설치되지 않았습니다. install.sh를 실행하세요."),
                "ok" if cage else "error",
            )
        )
        if detailed:
            for tool in ["wlr-randr"] + (["xdpyinfo"] if os.getenv("DISPLAY") else []):
                location = shutil.which(tool)
                rows.append(
                    Check(
                        tool,
                        location
                        or tr(
                            "Optional · display size detection is limited",
                            "선택 사항 · 해상도 자동 조절이 제한됩니다",
                        ),
                        "ok" if location else "warn",
                    )
                )
    if detailed and shutil.which("systemctl") and shutil.which("waydroid"):
        try:
            probe("systemctl", "is-active", "waydroid-container.service", timeout=3)
            rows.append(Check(tr("Container service", "컨테이너 서비스"), tr("Active", "활성화됨")))
        except (OSError, subprocess.SubprocessError):
            rows.append(
                Check(
                    tr("Container service", "컨테이너 서비스"),
                    tr(
                        "If activation fails, run sudo systemctl start waydroid-container in Desktop Mode.",
                        "자동 시작 실패 시 데스크톱 모드에서 sudo systemctl start waydroid-container를 실행하세요.",
                    ),
                    "warn",
                )
            )
    if detailed:
        rows.append(kernel_check())
    return rows
