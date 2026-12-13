"""Small shared types, preferences and Waydroid desktop entry discovery."""

from __future__ import annotations

import configparser
import json
import os
import re
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

NAME = "waydroid-gamemode"
VERSION = "2.0.0"
BACKENDS = ("auto", "x11", "wayland", "native")
RESOLUTIONS = ("auto", "1280x720", "1280x800", "1600x900", "1920x1080", "1920x1200", "2560x1440", "2560x1600")
PACKAGE = re.compile(r"[a-zA-Z][a-zA-Z0-9_]*(?:\.[a-zA-Z][a-zA-Z0-9_]*)+")
# The main shortcut stays in English even when Steam changes the locale.
# The Korean shortcut passes --lang ko to the same launcher.
LANGUAGE = "en"


def tr(english: str, korean: str) -> str:
    return korean if LANGUAGE == "ko" else english


def app_name() -> str:
    return tr("Waydroid Game Mode", "Waydroid Game Mode (한국어)")


def command_name() -> str:
    return tr(NAME, f"{NAME}-ko")


def xdg(key: str, default: str) -> Path:
    value = Path(os.getenv(f"XDG_{key}_HOME", ""))
    return value if value.is_absolute() else Path.home() / default


def settings_file() -> Path:
    return xdg("CONFIG", ".config") / NAME / "settings.json"


def log_file() -> Path:
    return xdg("STATE", ".local/state") / NAME / "launcher.log"


def valid_size(size: str) -> bool:
    if size == "auto":
        return True
    if not re.fullmatch(r"[0-9]{3,4}x[0-9]{3,4}", size):
        return False
    return all(320 <= int(n) <= 8192 for n in size.split("x"))


@dataclass(frozen=True)
class Profile:
    backend: str = "auto"
    resolution: str = "auto"
    package: str = ""

    def __post_init__(self):
        if not all(isinstance(v, str) for v in (self.backend, self.resolution, self.package)):
            raise ValueError(tr("Invalid settings", "설정이 잘못되었습니다"))
        if self.backend not in BACKENDS or not valid_size(self.resolution):
            raise ValueError(tr("Invalid display settings", "화면 모드나 해상도가 잘못되었습니다"))
        if self.package and not PACKAGE.fullmatch(self.package):
            raise ValueError(
                tr(
                    "Expected an Android package ID such as com.android.settings",
                    "com.android.settings와 같은 Android 패키지 ID를 입력하세요",
                )
            )

    @classmethod
    def load(cls) -> Profile:
        try:
            return cls(**json.loads(settings_file().read_text(encoding="utf-8")))
        except (TypeError, ValueError, OSError):
            return cls()

    def save(self):
        target = settings_file()
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target.parent, mode="w", delete=False) as f:
            json.dump(asdict(self), f)
        Path(f.name).replace(target)


def installed_apps() -> dict[str, str]:
    """Read labels only. Never execute or shell-expand .desktop contents."""
    folder = xdg("DATA", ".local/share") / "applications"
    apps = {}
    for entry in folder.glob("waydroid.*.desktop"):
        package = entry.stem.removeprefix("waydroid.")
        if not PACKAGE.fullmatch(package) or entry.is_symlink() or not entry.is_file():
            continue
        parser = configparser.ConfigParser(interpolation=None, strict=False)
        try:
            parser.read(entry, encoding="utf-8")
            data = parser["Desktop Entry"]
            if data.getboolean("Hidden", False) or data.getboolean("NoDisplay", False):
                continue
            name = data.get(f"Name[{LANGUAGE}]") or data.get("Name") or package
            apps[package] = " ".join(name.split())[:80] or package
        except (KeyError, configparser.Error, ValueError, OSError):
            continue
    return dict(sorted(apps.items(), key=lambda pair: pair[1].casefold()))


def phase_label(phase: str) -> str:
    return {
        "checking": tr("Checking system…", "시스템 확인 중…"),
        "display": tr("Preparing display…", "화면 준비 중…"),
        "booting": tr("Starting Android…", "Android 부팅 중…"),
        "running": tr("Android is running", "Android 실행 중"),
        "stopping": tr("Stopping…", "종료 중…"),
    }[phase]
