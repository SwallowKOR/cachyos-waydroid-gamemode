"""Optional Linux gamepad navigation. Never grab devices or require root."""

from time import monotonic

from PyQt6.QtCore import QEvent, Qt, QTimer
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import QApplication

try:
    from evdev import InputDevice, ecodes, list_devices
except ImportError:
    InputDevice = None


class Controller:
    def __init__(self, window):
        self.window = window
        self.pads = {}
        self.source = None
        self.recent = {}
        self.next_scan = 0
        self.timer = QTimer(window)
        if InputDevice:
            self.timer.timeout.connect(self.poll)
            self.timer.start(35)

    def detect(self):
        self.next_scan = monotonic() + 3
        for path in list_devices():
            if path in self.pads:
                continue
            try:
                device = InputDevice(path)
                if ecodes.BTN_GAMEPAD in device.capabilities().get(ecodes.EV_KEY, []):
                    self.pads[path] = device
                else:
                    device.close()
            except OSError:
                continue

    @staticmethod
    def translate(event):
        key = Qt.Key
        if event.type == ecodes.EV_KEY and event.value == 1:
            return {
                ecodes.BTN_SOUTH: key.Key_Return,
                ecodes.BTN_EAST: key.Key_Escape,
                ecodes.BTN_DPAD_UP: key.Key_Up,
                ecodes.BTN_DPAD_DOWN: key.Key_Down,
                ecodes.BTN_DPAD_LEFT: key.Key_Left,
                ecodes.BTN_DPAD_RIGHT: key.Key_Right,
            }.get(event.code)
        if event.type == ecodes.EV_ABS and event.value:
            if event.code == ecodes.ABS_HAT0X:
                return key.Key_Right if event.value > 0 else key.Key_Left
            if event.code == ecodes.ABS_HAT0Y:
                return key.Key_Down if event.value > 0 else key.Key_Up
        return None

    def duplicate(self, key):
        """Ignore mirrored Steam Input events, preserving taps from the same source."""
        if not self.pads:
            return False
        if key == Qt.Key.Key_Enter:
            key = Qt.Key.Key_Return
        now = monotonic()
        previous = self.recent.get(key)
        if previous and previous[0] != self.source and now - previous[1] < 0.08:
            return True
        self.recent[key] = (self.source, now)
        return False

    def poll(self):
        if not self.window.isActiveWindow() or not self.window.isVisible():
            for pad in self.pads.values():
                pad.close()
            self.pads.clear()
            self.recent.clear()
            return
        if monotonic() >= self.next_scan:
            self.detect()
        for path, pad in list(self.pads.items()):
            try:
                for event in pad.read():
                    key = self.translate(event)
                    target = QApplication.focusWidget()
                    if key and target:
                        self.source = (path, event.type, event.code)
                        try:
                            for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
                                QApplication.sendEvent(
                                    target, QKeyEvent(kind, key, Qt.KeyboardModifier.NoModifier)
                                )
                        finally:
                            self.source = None
            except BlockingIOError:
                pass
            except OSError:
                self.pads.pop(path).close()
