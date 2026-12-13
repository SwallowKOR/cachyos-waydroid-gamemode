import os
import pty
import shutil
import subprocess
import unittest
from pathlib import Path

from support import ROOT, Sandbox


@unittest.skipIf(os.getuid() == 0, "Installer is per user")
class Installer(Sandbox):
    def setUp(self):
        super().setUp()
        (self.bin / "steamos-add-to-steam").symlink_to(self.stub)
        self.bin_link = self.home / ".local/bin/waydroid-gamemode"
        data = self.home / "My data"
        os.environ["XDG_DATA_HOME"] = str(data)
        self.installed = data / "waydroid-gamemode"
        self.entry = data / "applications/waydroid-gamemode.desktop"
        self.ko_link = self.bin_link.with_name("waydroid-gamemode-ko")
        self.ko_entry = self.entry.with_name("waydroid-gamemode-ko.desktop")

    def install(self, *args, ok=True):
        return subprocess.run(
            ["bash", ROOT / "install.sh", *args],
            check=ok,
            capture_output=True,
            text=True,
            timeout=20,
            stdin=subprocess.DEVNULL,
        )

    def test_offline_user_install_update_and_removal(self):
        self.install("--no-deps")
        self.assertTrue(self.bin_link.is_symlink())
        self.assertTrue(os.access(self.bin_link, os.X_OK))
        self.assertIn(f'Exec="{self.bin_link}"', self.entry.read_text())
        if shutil.which("desktop-file-validate"):
            subprocess.run(["desktop-file-validate", self.entry], check=True)
        self.install("--no-deps")
        self.assertIn("waydroid-gamemode", subprocess.check_output([self.bin_link, "--version"], text=True))
        data = self.installed / "keep me"
        data.write_text("custom")
        self.install("--uninstall")
        self.install("--uninstall")
        self.assertFalse(self.bin_link.is_symlink())
        self.assertFalse(self.entry.exists())
        self.assertEqual(data.read_text(), "custom")
        self.assertFalse((self.installed / "launcher/main.py").exists())
        self.assertEqual(self.commands(), [])

    def test_no_overwrite_or_uninstall_of_unmanaged_files(self):
        self.bin_link.parent.mkdir(parents=True)
        self.bin_link.write_text("someone else's file")
        self.assertNotEqual(self.install("--no-deps", ok=False).returncode, 0)
        self.install("--uninstall")
        self.assertEqual(self.bin_link.read_text(), "someone else's file")
        self.assertEqual(self.commands(), [])

    def test_language_shortcuts_are_independent_of_desktop_locale(self):
        os.environ["LANGUAGE"] = "ko_KR:ko"
        self.assertIn("Installed Waydroid Game Mode", self.install("--no-deps").stdout)
        self.assertEqual(self.entry.read_text().splitlines()[2], "Name=Waydroid Game Mode")
        self.assertFalse(self.ko_entry.exists())
        self.assertIn(
            "open Android home directly", subprocess.check_output([self.bin_link, "--help"], text=True)
        )
        english = self.entry.read_bytes()

        os.environ["LANGUAGE"] = "en_US"
        self.assertIn("한국어", self.install("--lang", "ko", "--no-deps").stdout)
        self.assertIn("Name=Waydroid Game Mode (한국어)", self.ko_entry.read_text())
        self.assertIn(f'Exec="{self.ko_link}"', self.ko_entry.read_text())
        self.assertIn("Android 홈 바로 실행", subprocess.check_output([self.ko_link, "--help"], text=True))
        self.assertEqual(self.entry.read_bytes(), english)
        if shutil.which("desktop-file-validate"):
            subprocess.run(["desktop-file-validate", self.entry, self.ko_entry], check=True)

        apps = self.entry.parent / "waydroid.org.demo.game.desktop"
        apps.write_text("[Desktop Entry]\nName=Game\nName[ko]=게임\n")
        for path, flags, label in (
            (self.bin_link, [], "Game"),
            (self.ko_link, [], "게임"),
            (self.bin_link, ["--lang", "ko"], "게임"),
            (self.ko_link, ["--lang", "en"], "Game"),
        ):
            output = subprocess.check_output([path, *flags, "--list-apps"], text=True)
            self.assertEqual(output, f"org.demo.game\t{label}\n")
        self.install("--uninstall")
        for path in (self.bin_link, self.ko_link, self.entry, self.ko_entry, self.installed):
            self.assertFalse(os.path.lexists(path))
        self.assertTrue(apps.exists())

    def test_invalid_language_rejected_before_install(self):
        for args in (["--lang"], ["--lang", "invalid"], ["--lang", "ko", "--no-deps", "--uninstall"]):
            self.assertNotEqual(self.install(*args, ok=False).returncode, 0)
        self.assertFalse(self.installed.exists())
        self.assertEqual(self.commands(), [])

    def test_literal_percent_is_not_a_desktop_field_code(self):
        os.environ["HOME"] = str(self.home / "한글 100%u")
        self.install("--no-deps")
        expected = self.home / "한글 100%%u/.local/bin/waydroid-gamemode"
        self.assertIn(f'Exec=/usr/bin/env "{expected}"', self.entry.read_text())
        if shutil.which("desktop-file-validate"):
            subprocess.run(["desktop-file-validate", self.entry], check=True)

    def test_only_missing_dependencies_are_installed(self):
        os.environ["MISSING_PACKAGES"] = "python-pyqt6 waydroid cage"
        self.install()
        sudo = [c[:-3] for c in self.commands() if c[0] == "sudo"]
        # An existing Waydroid executable can come from another package.
        self.assertEqual(sudo, [["sudo", "pacman", "-S", "--needed", "python-pyqt6", "cage"]])

    def test_waydroid_added_for_a_new_user(self):
        (self.bin / "waydroid").unlink()
        if shutil.which("waydroid"):
            self.skipTest("A real Waydroid is on PATH")
        os.environ["MISSING_PACKAGES"] = "waydroid"
        self.install()
        sudo = [c[:-3] for c in self.commands() if c[0] == "sudo"]
        self.assertEqual(sudo, [["sudo", "pacman", "-S", "--needed", "waydroid"]])

    def interactive_install(self, answers, *args):
        master, slave = pty.openpty()
        try:
            os.write(master, answers)
            return subprocess.run(
                ["bash", ROOT / "install.sh", *args], check=True, capture_output=True, timeout=15, stdin=slave
            )
        finally:
            os.close(master)
            os.close(slave)

    def test_image_install_requires_an_explicit_choice_and_a_new_install(self):
        initialized = Path("/var/lib/waydroid/waydroid.cfg").is_file()
        for choice, extra in [(b"\n", None), (b"x\n", None), (b"y\n", []), (b"G\n", ["-s", "GAPPS"])]:
            with self.subTest(choice=choice):
                self.calls.write_text("")
                self.interactive_install(choice + b"n\n")
                sudo = [c[:-3] for c in self.commands() if c[0] == "sudo"]
                expected = [] if initialized or extra is None else [["sudo", "waydroid", "init", *extra]]
                self.assertEqual(sudo, expected)

    def test_opt_in_steam_import_uses_the_generated_shortcut(self):
        for answer, count in [(b"n", 0), (b"y", 1)]:
            # Android initialization is never offered on a configured machine.
            answers = b"" if Path("/var/lib/waydroid/waydroid.cfg").is_file() else b"n\n"
            self.interactive_install(answers + answer + b"\n")
            imports = [c[:-3] for c in self.commands() if c[0] == "steamos-add-to-steam"]
            self.assertEqual(imports, [["steamos-add-to-steam", str(self.entry)]] * count)
            self.assertFalse(any(c[0] == "sudo" for c in self.commands()))

    def test_korean_steam_import_selects_only_korean_shortcut(self):
        answers = b"" if Path("/var/lib/waydroid/waydroid.cfg").is_file() else b"n\n"
        self.interactive_install(answers + b"y\n", "--lang", "ko")
        imports = [c[:-3] for c in self.commands() if c[0] == "steamos-add-to-steam"]
        self.assertEqual(imports, [["steamos-add-to-steam", str(self.ko_entry)]])
        self.assertFalse(self.entry.exists())
        self.assertFalse(any(c[0] == "sudo" for c in self.commands()))

    def test_korean_single_file_installer(self):
        bundle = self.home / "한국어판 설치.sh"
        subprocess.run(
            ["bash", ROOT / "tools/build-installer.sh", "--lang", "ko", bundle],
            cwd=self.home,
            check=True,
            capture_output=True,
        )
        result = subprocess.run(
            ["bash", bundle, "--no-deps"], cwd=self.home, text=True, check=True, capture_output=True
        )
        self.assertIn("한국어", result.stdout)
        self.assertTrue(os.access(self.ko_link, os.X_OK))
        self.assertTrue(self.ko_entry.exists())
        self.assertFalse(self.entry.exists())
        self.assertEqual(self.commands(), [])

    def test_portable_installer_from_any_working_directory(self):
        bundle = self.home / "Installer file.sh"
        subprocess.run(
            ["bash", ROOT / "tools/build-installer.sh", bundle],
            cwd=self.home,
            check=True,
            capture_output=True,
        )
        subprocess.run(["bash", bundle, "--no-deps"], cwd=self.home, check=True, capture_output=True)
        for path in (ROOT / "launcher").rglob("*"):
            if path.suffix in {".svg", ".py"}:
                self.assertEqual((self.installed / path.relative_to(ROOT)).read_bytes(), path.read_bytes())
        subprocess.run(
            ["bash", self.installed / "install.sh", "--uninstall"], check=True, capture_output=True
        )
        self.assertFalse(self.installed.exists())
        self.assertEqual(self.commands(), [])
