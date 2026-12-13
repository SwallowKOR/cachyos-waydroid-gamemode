import os
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

from support import ROOT, Sandbox

import common
from common import Profile

try:
    from PyQt6.QtCore import QPoint, Qt
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QApplication, QScroller
except ImportError:
    QApplication = None
else:
    import controller
    import gui


@unittest.skipUnless(QApplication, "PyQt6 is optional for CLI tests")
class Gui(Sandbox):
    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        super().setUp()
        self.patch(patch.object(common, "LANGUAGE", "ko"))
        self.patch(patch.object(controller, "list_devices", return_value=[], create=True))
        self.window = gui.Window(Profile())
        self.window.show()
        self.wait_until(lambda: self.window.worker is None)

    def tearDown(self):
        self.window.close()
        self.wait_until(lambda: self.window.worker is None)
        self.app.removeEventFilter(self.window)
        self.window.deleteLater()
        self.app.processEvents()

    def wait_until(self, predicate, timeout=5):
        deadline = time.monotonic() + timeout
        while not predicate() and time.monotonic() < deadline:
            QTest.qWait(30)
        self.assertTrue(predicate())

    def key(self, key):
        QTest.keyClick(self.window.focusWidget(), key)
        self.app.processEvents()

    def test_full_window_keyboard_navigation_and_saved_choice(self):
        window = self.window
        self.assertIn("실행 준비", window.status.text())
        self.assertTrue(window.start.hasFocus())
        self.key(Qt.Key.Key_Down)
        self.assertTrue(window.target.hasFocus())
        self.key(Qt.Key.Key_Right)
        self.assertTrue(window.resolution.hasFocus())
        self.key(Qt.Key.Key_Return)
        self.assertTrue(window.options.hasFocus())
        self.key(Qt.Key.Key_Down)
        self.key(Qt.Key.Key_Return)
        self.assertEqual(window.pages.currentWidget(), window.main)
        self.assertEqual(Profile.load().resolution, "1280x720")
        self.key(Qt.Key.Key_Up)
        self.assertTrue(window.start.hasFocus())
        self.key(Qt.Key.Key_Up)
        self.key(Qt.Key.Key_Return)
        self.assertEqual(window.pages.currentWidget(), window.health)
        window.copy.click()
        self.assertIn("[OK]", self.app.clipboard().text())
        self.key(Qt.Key.Key_Escape)
        self.assertEqual(window.pages.currentWidget(), window.main)

    def test_gamepad_codes(self):
        if not controller.InputDevice:
            self.skipTest("python-evdev missing")
        from evdev import InputEvent, ecodes

        for code, value, expected in [
            (ecodes.BTN_SOUTH, 1, Qt.Key.Key_Return),
            (ecodes.BTN_EAST, 1, Qt.Key.Key_Escape),
            (ecodes.BTN_SOUTH, 0, None),
        ]:
            self.assertEqual(
                controller.Controller.translate(InputEvent(0, 0, ecodes.EV_KEY, code, value)), expected
            )
        self.assertEqual(
            controller.Controller.translate(InputEvent(0, 0, ecodes.EV_ABS, ecodes.ABS_HAT0X, -1)),
            Qt.Key.Key_Left,
        )

    def test_steam_input_mirrors_do_not_navigate_twice(self):
        if not controller.InputDevice:
            self.skipTest("python-evdev missing")
        from evdev import InputEvent, ecodes

        class Pad:
            def read(self):
                yield InputEvent(0, 0, ecodes.EV_ABS, ecodes.ABS_HAT0Y, 1)

            def close(self):
                pass

        window = self.window
        pads = window.controller
        pads.timer.stop()
        pads.pads = {"physical": Pad(), "steam": Pad()}
        with patch.object(controller, "monotonic", return_value=10.0):
            pads.poll()
            self.assertTrue(window.target.hasFocus())
            self.key(Qt.Key.Key_Down)  # A matching Steam Input keyboard binding.
            self.assertTrue(window.target.hasFocus())
            pads.poll()  # A second tap from the same device should still work.
            self.assertTrue(window.resolution.hasFocus())
        with patch.object(controller, "monotonic", return_value=10.2):
            self.key(Qt.Key.Key_Down)
            self.assertTrue(window.backend.hasFocus())

    def test_drag_app_list_then_tap_one_item(self):
        window = self.window
        window.apps = {f"org.test.game{i}": f"Test game {i}" for i in range(40)}
        window.target.click()
        self.app.processEvents()
        items = window.options
        view = items.viewport()
        start = view.rect().center() + QPoint(0, 90)
        QTest.mousePress(view, Qt.MouseButton.LeftButton, pos=start)
        for i in range(1, 9):
            QTest.mouseMove(view, start - QPoint(0, 20 * i))
            QTest.qWait(30)
        QTest.mouseRelease(view, Qt.MouseButton.LeftButton, pos=start - QPoint(0, 160))
        QTest.qWait(80)
        self.assertEqual(window.pages.currentWidget(), window.picker)
        self.assertEqual(window.profile.package, "")
        self.assertGreater(items.verticalScrollBar().value(), 0)
        QScroller.scroller(view).stop()
        item = items.itemAt(view.rect().center())
        package = item.data(Qt.ItemDataRole.UserRole)
        QTest.mouseClick(view, Qt.MouseButton.LeftButton, pos=items.visualItemRect(item).center())
        self.wait_until(lambda: window.pages.currentWidget() == window.main)
        self.assertEqual(Profile.load().package, package)

    def test_game_mode_hides_on_ready_and_returns_after_stop(self):
        window = self.window
        os.environ["XDG_CURRENT_DESKTOP"] = "gamescope"
        window.start.click()
        self.wait_until(lambda: not window.isVisible())
        window.worker.stop.set()
        self.wait_until(lambda: window.worker is None)
        self.assertTrue(window.isVisible())
        self.assertEqual(window.problem, "")

    def test_sigterm_while_hidden_exits_the_qt_event_loop(self):
        os.environ["XDG_CURRENT_DESKTOP"] = "gamescope"
        result = subprocess.run(
            [sys.executable, ROOT / "tests/gui_shutdown.py"],
            capture_output=True,
            timeout=9,
            check=True,
            text=True,
        )
        self.assertEqual(result.stdout.splitlines(), ["hidden", "stopped"])

    def test_a_failed_launch_shows_details_and_can_recover(self):
        window = self.window
        os.environ["STATUS"] = "Waydroid is not initialized"
        window.start.click()
        self.wait_until(lambda: window.worker is None)
        self.assertEqual(window.pages.currentWidget(), window.health)
        self.assertIn("sudo waydroid init", window.output.toPlainText())
        del os.environ["STATUS"]
        window.again.click()
        self.wait_until(lambda: window.worker is None)
        window.back.click()
        self.assertIn("실행하기", window.start.text())

    def test_layout_and_app_selection(self):
        window = self.window
        entries = self.home / ".local/share/applications"
        entries.mkdir(parents=True)
        (entries / "waydroid.org.test.app.desktop").write_text("[Desktop Entry]\nName=Game Alpha\n")
        window.refresh_labels()
        window.target.click()
        self.key(Qt.Key.Key_Down)
        self.key(Qt.Key.Key_Return)
        self.assertEqual(window.profile.package, "org.test.app")
        self.assertEqual(window.title.text(), "Game Alpha")
        for width, height in [
            (640, 400),
            (800, 480),
            (800, 1100),
            (720, 1280),
            (1280, 720),
            (1280, 800),
            (1920, 1080),
        ]:
            window.resize(width, height)
            self.app.processEvents()
            self.assertEqual(window.size().width(), width)
            self.assertGreaterEqual(window.start.height(), 40)
            self.assertTrue(window.banner.rect().contains(window.start.geometry()))
            self.assertTrue(window.main.rect().contains(window.backend.geometry()))
            self.assertFalse(window.banner.geometry().intersects(window.backend.geometry()))
