import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "launcher"))


class Sandbox(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="waydroid test ")
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.bin = self.home / "commands"
        self.bin.mkdir()
        self.calls = self.home / "calls.jsonl"
        self.calls.touch()
        # Copy the stub, not its executable bits (ZIP checkouts may lose them).
        self.stub = self.bin / "fake-command"
        self.stub.write_bytes((ROOT / "tests" / "fake_command.py").read_bytes())
        self.stub.chmod(0o700)
        for command in ("waydroid", "cage", "wlr-randr", "systemctl", "xdpyinfo", "sudo", "pacman"):
            (self.bin / command).symlink_to(self.stub)
        runtime = self.home / "run"
        runtime.mkdir(mode=0o700)
        (runtime / "wayland-3").touch()  # Existing socket simulated by is_socket below.
        env = {
            "HOME": str(self.home),
            "XDG_RUNTIME_DIR": str(runtime),
            "DISPLAY": ":71",
            "LANG": "C.UTF-8",
            "QT_QPA_PLATFORM": "offscreen",
            "CALLS": str(self.calls),
            "PATH": f"{self.bin}:{os.environ['PATH']}",
        }
        if "LD_LIBRARY_PATH" in os.environ:
            env["LD_LIBRARY_PATH"] = os.environ["LD_LIBRARY_PATH"]
        self.patch(patch.dict(os.environ, env, clear=True))
        self.patch(patch("os.geteuid", return_value=1000))
        # The subprocess tests don't need permission to bind real sockets.
        self.patch(
            patch.object(Path, "is_socket", lambda p: p.name in ("wayland-42", "wayland-3", "gamescope-1"))
        )

    def patch(self, p):
        self.addCleanup(p.stop)
        return p.start()

    def commands(self):
        return [json.loads(line) for line in self.calls.read_text().splitlines()]
