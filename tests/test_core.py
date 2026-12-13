import os
import subprocess
import unittest
from threading import Event
from unittest.mock import patch

from support import ROOT, Sandbox

import common
import host
import session
from common import Profile, installed_apps, log_file, settings_file
from session import LaunchError, launch


class Profiles(Sandbox):
    def test_input_validation(self):
        for value in ["com.demo.app;id", "foo --bar", "$(date)", "../file", "a.b\n", "bad", "-f"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                Profile(package=value)
        for size in ["0x0", "100x100", "1200;id", "9999x9999", "1280x800@60", "480x800\n"]:
            with self.subTest(size=size), self.assertRaises(ValueError):
                Profile(resolution=size)
        with self.assertRaises(ValueError):
            Profile(backend="drm")
        Profile(package="org.test.App_42", resolution="1440x900")

    def test_config_roundtrip_corruption_and_odd_xdg(self):
        os.environ["XDG_CONFIG_HOME"] = str(self.home / "config with spaces")
        chosen = Profile("x11", "1920x1200", "org.example.game")
        chosen.save()
        self.assertEqual(Profile.load(), chosen)
        self.assertEqual(settings_file().stat().st_mode & 0o777, 0o600)
        for content in ["garbage", "[]", '{"resolution": null}', '{"package": "x; id"}', '{"bad":1}']:
            settings_file().write_text(content)
            self.assertEqual(Profile.load(), Profile())
        os.environ["XDG_CONFIG_HOME"] = "relative"
        self.assertTrue(settings_file().is_absolute())

    def test_app_entries_are_data_only(self):
        apps = self.home / ".local/share/applications"
        apps.mkdir(parents=True)
        for package, extra in [
            ("org.foo", "Name[ko]=앱 100%\nExec=touch /tmp/never-run"),
            ("org.hidden", "NoDisplay=true"),
            ("org.missing", "Hidden=true"),
            ("org.bad;", ""),
            ("org.weird", "NoDisplay=maybe"),
        ]:
            (apps / f"waydroid.{package}.desktop").write_text("[Desktop Entry]\nName=Demo\n" + extra)
        (apps / "waydroid.com.broken.desktop").write_bytes(b"\xff")
        (apps / "waydroid.org.link.desktop").symlink_to(apps / "waydroid.org.foo.desktop")
        with patch.object(common, "LANGUAGE", "ko"):
            self.assertEqual(installed_apps(), {"org.foo": "앱 100%"})

    def test_wayland_desktop_and_gamescope_order(self):
        self.assertEqual(host.available_backends("auto"), ["x11"])
        os.environ["WAYLAND_DISPLAY"] = "wayland-3"
        self.assertEqual(host.available_backends("auto"), ["wayland", "x11"])
        os.environ["XDG_CURRENT_DESKTOP"] = "gamescope"
        self.assertEqual(host.available_backends("auto"), ["x11", "wayland"])
        os.environ["WAYLAND_DISPLAY"] = "stale"
        self.assertEqual(host.available_backends("native"), [])
        os.environ["GAMESCOPE_WAYLAND_DISPLAY"] = "gamescope-1"
        del os.environ["DISPLAY"]
        self.assertEqual(host.available_backends("auto"), ["wayland"])
        self.assertEqual(host.available_backends("x11"), [])
        self.assertEqual(host.screen_size(), "auto")

    def test_cli_rejects_shell_input_before_spawning(self):
        result = subprocess.run([ROOT / "waydroid-cage.sh", "com.example; touch nope"], capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(self.commands(), [])

    def test_cli_check_and_list(self):
        if os.getuid() == 0:
            self.skipTest("Launcher requires a regular user")
        for flag in ("--check", "--list-apps", "--version", "--help"):
            subprocess.run([ROOT / "waydroid-gamemode", flag], capture_output=True, check=True, timeout=10)

    def test_gamescope_display_is_only_a_fallback(self):
        os.environ.update(XDG_CURRENT_DESKTOP="gamescope", STEAM_GAME_DISPLAY_0=":37", XAUTHORITY="/tmp/test")
        host.prepare_environment()
        self.assertEqual(os.environ["DISPLAY"], ":71")
        del os.environ["DISPLAY"]
        host.prepare_environment()
        self.assertEqual(os.environ["DISPLAY"], ":37")
        self.assertEqual(os.environ["XAUTHORITY"], "/tmp/test")
        del os.environ["DISPLAY"]
        os.environ["STEAM_GAME_DISPLAY_0"] = "invalid"
        host.prepare_environment()
        self.assertNotIn("DISPLAY", os.environ)

    def test_gui_platform_order_and_overrides(self):
        os.environ.update(GAMESCOPE_WAYLAND_DISPLAY="gamescope-1", WAYLAND_DISPLAY="stale")
        self.assertTrue(host.prepare_gui_environment())
        self.assertEqual(os.environ["QT_QPA_PLATFORM"], "offscreen")
        del os.environ["QT_QPA_PLATFORM"]
        self.assertTrue(host.prepare_gui_environment())
        self.assertEqual(os.environ["WAYLAND_DISPLAY"], "gamescope-1")
        self.assertEqual(os.environ.pop("QT_QPA_PLATFORM"), "xcb;wayland")
        del os.environ["GAMESCOPE_WAYLAND_DISPLAY"]
        os.environ["WAYLAND_DISPLAY"] = "wayland-3"
        self.assertTrue(host.prepare_gui_environment())
        self.assertEqual(os.environ.pop("QT_QPA_PLATFORM"), "wayland;xcb")
        del os.environ["DISPLAY"], os.environ["WAYLAND_DISPLAY"]
        self.assertFalse(host.prepare_gui_environment())


class Sessions(Sandbox):
    def setUp(self):
        super().setUp()
        self.stop = Event()
        self.phases = []
        self.patch(patch.object(common, "LANGUAGE", "en"))

    def report(self, phase):
        self.phases.append(phase)
        if phase == "running":
            self.stop.set()

    def test_full_launch_x11_detects_actual_output_and_preserves_display(self):
        launch(Profile(), self.stop, self.report)
        self.assertEqual(self.phases, ["checking", "display", "booting", "running"])
        cmds = self.commands()
        self.assertIn(["waydroid", "show-full-ui", "wayland-42", ":71", None], cmds)
        self.assertIn(
            ["wlr-randr", "--output", "WL-9", "--custom-mode", "1280x800", "wayland-42", ":71", None], cmds
        )
        self.assertTrue(all(c[0] not in ("sudo", "systemctl") for c in cmds))
        self.assertEqual(log_file().stat().st_mode & 0o777, 0o600)
        self.assertIn("Finished", log_file().read_text())

    def test_app_and_cage_fallback(self):
        os.environ.update(WAYLAND_DISPLAY="wayland-3", FAIL_BACKEND="wayland", NO_JSON="yes")
        launch(Profile(package="org.example.game", resolution="1600x900"), self.stop, self.report)
        cmds = self.commands()
        self.assertEqual([c[-1] for c in cmds if c[0] == "cage"], ["wayland", "x11"])
        self.assertIn(["waydroid", "app", "launch", "org.example.game", "wayland-42", ":71", None], cmds)
        self.assertIn(
            ["wlr-randr", "--output", "X11-7", "--custom-mode", "1600x900", "wayland-42", ":71", None], cmds
        )
        self.assertFalse(any("show-full-ui" in c for c in cmds))

    def test_native_never_resizes_host(self):
        os.environ["WAYLAND_DISPLAY"] = "wayland-3"
        launch(Profile("native", "1920x1080"), self.stop, self.report)
        self.assertTrue(all(c[0] == "waydroid" for c in self.commands()))
        self.assertIn(["waydroid", "show-full-ui", "wayland-3", ":71", None], self.commands())

    def test_existing_or_unknown_session_is_never_taken_over(self):
        for state in ["Session:\tRUNNING", "Waydroid is not initialized", "unknown"]:
            os.environ["STATUS"] = state
            with self.assertRaises(LaunchError):
                launch(Profile(), self.stop, self.report)
        self.assertTrue(all(c[:2] == ["waydroid", "status"] for c in self.commands()))

    def test_two_launches_do_not_replace_log(self):
        with session.locked_log() as log:
            print("in use", file=log)
            with self.assertRaisesRegex(LaunchError, "already running"):
                launch(Profile(), self.stop, self.report)
        self.assertEqual(log_file().read_text(), "in use\n")

    def test_boot_timeout_requires_exact_one_and_cleans_up(self):
        os.environ["BOOT"] = "[00:00:01] not ready\n0"
        with patch.object(session, "BOOT_TIMEOUT", 0.2), self.assertRaisesRegex(LaunchError, "timed out"):
            launch(Profile(), self.stop, self.report)
        self.assertNotIn("running", self.phases)
        with session.locked_log():
            pass

    def test_display_timeout_and_host_socket_protection(self):
        for values in [
            dict(HANG="1"),
            dict(NESTED="wayland-3", WAYLAND_DISPLAY="wayland-3"),
            dict(NESTED="wayland-3"),  # An unrelated, unadvertised display.
        ]:
            with (
                patch.dict(os.environ, values),
                patch.object(session, "CAGE_TIMEOUT", 0.3),
                self.assertRaises(LaunchError),
            ):
                launch(Profile("x11"), self.stop, self.report)
        self.assertFalse(any(c[0] == "wlr-randr" for c in self.commands()))

    def test_early_exit_even_when_waydroid_returns_zero(self):
        os.environ.update(EARLY="0", BOOT="0")
        with self.assertRaisesRegex(LaunchError, "exited early"):
            launch(Profile(), self.stop, self.report)

    def test_optional_display_tool_failure(self):
        os.environ["RESIZE_FAIL"] = "1"
        launch(Profile(), self.stop, self.report)
        self.assertIn("Keeping its default mode", log_file().read_text())

    def test_cancel_before_boot(self):
        def cancel(phase):
            if phase == "booting":
                self.stop.set()

        launch(Profile(), self.stop, cancel)
        self.assertFalse(any("show-full-ui" in c for c in self.commands()))


if __name__ == "__main__":
    unittest.main()
