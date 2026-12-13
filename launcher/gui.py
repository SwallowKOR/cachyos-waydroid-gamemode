"""Single-window launcher. Keep Steam focus in one window, including selectors."""

from __future__ import annotations

import re
import signal
import sys
from dataclasses import replace
from threading import Event

from PyQt6.QtCore import QEvent, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QIcon
from PyQt6.QtWidgets import (
    QApplication,
    QBoxLayout,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QScroller,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from common import (
    RESOLUTIONS,
    VERSION,
    app_name,
    command_name,
    installed_apps,
    log_file,
    phase_label,
    tr,
    valid_size,
)
from controller import Controller
from host import available_backends, checks, gamescope
from session import LaunchError, launch
from widgets import ART, DARK, STYLE, Banner, ElidedLabel, Setting, button, label, pixmap


class Worker(QThread):
    phase = pyqtSignal(str)

    def __init__(self, profile, *, start=False, size="auto"):
        super().__init__()
        self.profile = profile
        self.start_session = start
        self.size = size
        self.stop = Event()
        self.error = ""
        self.rows = []

    def run(self):
        try:
            if self.start_session:
                launch(self.profile, self.stop, self.phase.emit, preferred_size=self.size)
            else:
                self.rows = checks(self.profile)
        except (OSError, LaunchError) as exc:
            self.error = str(exc)


class Window(QWidget):
    def __init__(self, profile):
        super().__init__()
        self.profile = profile
        self.worker = None
        self.exiting = False
        self.problem = ""
        self.report = ""
        self.setObjectName("window")
        self.setWindowTitle(app_name())
        self.setWindowIcon(QIcon(str(ART / "icon.svg")))
        self.setMinimumSize(580, 400)

        self.root = QVBoxLayout(self)
        self.make_header()
        self.pages = QStackedWidget()
        self.root.addWidget(self.pages, 1)
        self.make_home()
        self.make_subpages()
        self.make_footer()
        self.controller = Controller(self)
        self.refresh_labels()
        self.resize(976, 610)
        self.home()
        QApplication.instance().installEventFilter(self)
        self.check_system()

    def make_header(self):
        header = QHBoxLayout()
        self.logo = label()
        header.addWidget(self.logo)
        header.addWidget(label("Waydroid", "brand"))
        header.addSpacing(4)
        header.addWidget(label("GAME MODE", "edition"), alignment=Qt.AlignmentFlag.AlignVCenter)
        header.addStretch()
        self.details = button(tr(" System check", " 시스템 점검"), "pulse", self.diagnostics)
        self.back = button(tr(" Back", " 뒤로"), "back", self.home)
        header.addWidget(self.details)
        header.addWidget(self.back)
        self.root.addLayout(header)

    def make_home(self):
        self.main = QWidget()
        layout = QVBoxLayout(self.main)
        layout.setContentsMargins(0, 0, 0, 0)
        self.banner = Banner()
        self.hero = QVBoxLayout(self.banner)
        self.status = label("", "status")
        self.title = ElidedLabel("title")
        self.subtitle = ElidedLabel("description")
        self.start = button(tr(" Launch", " 실행하기"), "play", self.action, primary=True)
        self.hero.addStretch(2)
        self.hero.addWidget(self.status)
        self.hero.addSpacing(5)
        self.hero.addWidget(self.title)
        self.hero.addWidget(self.subtitle)
        self.hero.addStretch(1)
        self.hero.addWidget(self.start, alignment=Qt.AlignmentFlag.AlignLeft)
        self.hero.addStretch(2)
        layout.addWidget(self.banner, 3)
        heading = QHBoxLayout()
        heading.addWidget(label(tr("Launch settings", "실행 설정"), "section"))
        heading.addStretch()
        self.saved = label(tr("Saved automatically", "자동 저장"), "muted")
        heading.addWidget(self.saved)
        layout.addLayout(heading)
        self.cards = QHBoxLayout()
        self.target = Setting("apps", tr("Launch target", "실행 대상"), lambda: self.choose("package"))
        self.resolution = Setting("monitor", tr("Resolution", "해상도"), lambda: self.choose("resolution"))
        self.backend = Setting("layers", tr("Display mode", "화면 모드"), lambda: self.choose("backend"))
        self.settings = [self.target, self.resolution, self.backend]
        for card in self.settings:
            self.cards.addWidget(card, 1)
        layout.addLayout(self.cards, 1)
        self.pages.addWidget(self.main)

    def make_subpages(self):
        self.picker = QWidget()
        pick = QVBoxLayout(self.picker)
        pick.setContentsMargins(0, 0, 0, 0)
        self.picker_title = label("", "section")
        pick.addWidget(self.picker_title)
        self.options = QListWidget()
        self.options.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.options.itemClicked.connect(self.select_item)
        self.options.itemActivated.connect(self.select_item)
        pick.addWidget(self.options, 1)
        self.pages.addWidget(self.picker)

        self.health = QWidget()
        page = QVBoxLayout(self.health)
        page.setContentsMargins(0, 0, 0, 0)
        page.addWidget(label(tr("System check", "시스템 점검"), "section"))
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setAccessibleName(tr("Report and log", "점검 결과 및 로그"))
        page.addWidget(self.output, 1)
        tools = QHBoxLayout()
        self.again = button(tr(" Check again", " 다시 점검"), "refresh", self.check_system)
        self.copy = button(tr(" Copy report", " 결과 복사"), "copy", self.copy_report)
        tools.addWidget(self.again)
        tools.addWidget(self.copy)
        tools.addStretch()
        page.addLayout(tools)
        self.pages.addWidget(self.health)
        # Steam and Qt can map a touchscreen tap to a left-button press.
        # Let the scroller hold that press until a tap and a swipe differ.
        for view in (self.options, self.output):
            QScroller.grabGesture(view.viewport(), QScroller.ScrollerGestureType.LeftMouseButtonGesture)

    def make_footer(self):
        footer = QHBoxLayout()
        self.environment = label("", "muted")
        footer.addWidget(self.environment)
        footer.addStretch()
        for symbol, caption in [
            ("move", tr("Move", "이동")),
            ("A", tr("Select", "선택")),
            ("B", tr("Back", "뒤로")),
        ]:
            key = label(symbol, "key")
            key.setAlignment(Qt.AlignmentFlag.AlignCenter)
            if symbol == "move":
                key.setObjectName("")
                key.setPixmap(pixmap("move", 19, "#bbccdd"))
            footer.addSpacing(10)
            footer.addWidget(key)
            footer.addWidget(label(caption, "muted"))
        self.root.addLayout(footer)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.portrait = self.width() < self.height() * 1.15
        self.cards.setDirection(
            QBoxLayout.Direction.TopToBottom if self.portrait else QBoxLayout.Direction.LeftToRight
        )
        self.main.layout().setStretch(2, 3 if self.portrait else 1)
        scale = max(0.74, min(1.5, self.width() / (800 if self.portrait else 976), self.height() / 610))
        margin = int(32 * scale)
        gap = int(15 * scale)
        if self.height() < 500:
            gap = 6
            margin = 14
        self.root.setContentsMargins(margin, gap, margin, gap)
        self.root.setSpacing(gap)
        self.main.layout().setSpacing(gap)
        self.hero.setContentsMargins(margin, gap, int(self.width() * 0.47), gap)
        self.hero.setSpacing(2)
        self.logo.setPixmap(self.windowIcon().pixmap(int(46 * scale)))
        for card in self.settings:
            card.layout().setContentsMargins(gap, gap // 2, gap, gap // 2)
            card.layout().setVerticalSpacing(max(3, gap // 2))
        self.setStyleSheet(re.sub(r"(\d+)px", lambda m: f"{max(1, round(int(m[1]) * scale))}px", STYLE))

    def screen_size(self):
        screen = self.screen()
        size = screen.size() * screen.devicePixelRatio()
        value = f"{size.width()}x{size.height()}"
        return value if valid_size(value) else "auto"

    def refresh_labels(self):
        home = tr("Android home", "Android 홈")
        self.apps = installed_apps()
        app = self.apps.get(self.profile.package, self.profile.package) or home
        self.title.setText(app)
        self.subtitle.setText(
            self.profile.package or tr("Open the full Waydroid interface", "Waydroid 전체 화면으로 실행")
        )
        self.target.set_value(app)
        auto = tr("Auto", "자동")
        backends = {"x11": "X11", "wayland": "Wayland", "native": "Wayland Direct"}
        available = available_backends(self.profile.backend)
        active = backends[available[0]] if available else ""
        self.environment.setText(
            "  ·  ".join(filter(None, ["Gamescope" if gamescope() else "Desktop", active]))
        )
        self.backend.set_value(backends.get(self.profile.backend, f"{auto} · {active}" if active else auto))
        self.resolution.setEnabled(self.profile.backend != "native")
        resolution = self.profile.resolution
        if self.profile.backend == "native":
            resolution = tr("System default", "시스템 기본값")
        elif resolution == "auto":
            resolution = f"{auto} · {self.screen_size()}"
        self.resolution.set_value(resolution.replace("x", " × "))

    def home(self):
        previous = self.pages.currentWidget()
        self.pages.setCurrentWidget(self.main)
        self.details.show()
        self.back.hide()
        target = self.selected_card if previous == self.picker else self.start
        target.setFocus()

    def open_page(self, page):
        self.pages.setCurrentWidget(page)
        self.details.hide()
        self.back.show()

    def choose(self, field):
        self.field = field
        if field == "package":
            self.selected_card = self.target
            options = {"": tr("Android home · full UI", "Android 홈 · 전체 화면")}
            options.update({k: f"{name}   ·   {k}" for k, name in self.apps.items()})
            if self.profile.package:
                options.setdefault(self.profile.package, self.profile.package)
        elif field == "resolution":
            self.selected_card = self.resolution
            options = {r: r.replace("x", " × ") for r in RESOLUTIONS}
            options["auto"] = tr("Auto · match screen", "자동 · 화면 크기에 맞춤")
            options.setdefault(self.profile.resolution, self.profile.resolution)
        else:
            self.selected_card = self.backend
            options = {
                "auto": tr("Auto · recommended", "자동 · 권장"),
                "x11": "Cage · X11 / XWayland",
                "wayland": "Cage · Wayland",
                "native": tr("Wayland Direct · without Cage", "Wayland Direct · Cage 없이 실행"),
            }
        title = self.selected_card.title
        if field == "package" and len(options) == 1:
            title += tr(
                "  ·  Start Android once to discover apps", "  ·  Android를 한 번 실행하면 앱이 표시됩니다"
            )
        self.picker_title.setText(title)
        self.options.clear()
        for key, text in options.items():
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, key)
            self.options.addItem(item)
            if key == getattr(self.profile, field):
                item.setIcon(QIcon(pixmap("check")))
                self.options.setCurrentItem(item)
        self.open_page(self.picker)
        self.options.setFocus()

    def select_item(self, item):
        if self.pages.currentWidget() != self.picker:
            return
        value = item.data(Qt.ItemDataRole.UserRole)
        self.profile = replace(self.profile, **{self.field: value})
        try:
            self.profile.save()
        except OSError:
            self.saved.setText(tr("Could not save settings", "설정을 저장할 수 없습니다"))
        self.refresh_labels()
        self.home()
        if self.field == "backend":
            self.check_system()

    def diagnostics(self):
        self.open_page(self.health)
        self.show_report()
        self.again.setFocus()

    def show_report(self):
        self.copy.setText(tr(" Copy report", " 결과 복사"))
        parts = [f"Waydroid Game Mode  {VERSION}"]
        if self.problem:
            parts.append(self.problem)
        parts.append(self.report)
        path = log_file()
        try:
            with path.open("rb") as stream:
                stream.seek(max(0, path.stat().st_size - 8192))
                parts.append(f"{path}\n{stream.read().decode(errors='replace')}")
        except OSError:
            pass
        self.output.setPlainText("\n\n".join(parts))

    def copy_report(self):
        QApplication.clipboard().setText(self.output.toPlainText())
        self.copy.setText(tr(" Copied", " 복사 완료"))

    def set_status(self, message, *, warning=False):
        self.status.setText(f"●  {message}")
        self.status.setProperty("warning", warning)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def check_system(self):
        if self.worker:
            return
        self.set_status(phase_label("checking"))
        self.report = phase_label("checking")
        self.show_report()
        self.run_worker(Worker(self.profile))

    def run_worker(self, job):
        self.worker = job
        self.again.setEnabled(False)
        self.start.setEnabled(job.start_session)
        for card in self.settings:
            card.setEnabled(False)
        self.worker.phase.connect(self.update_phase)
        self.worker.finished.connect(self.finished)
        self.worker.start()

    def action(self):
        if self.worker:
            if self.worker.start_session:
                self.worker.stop.set()
                self.set_status(phase_label("stopping"))
                self.start.setEnabled(False)
            return
        if self.problem:
            self.diagnostics()
            return
        self.details.setEnabled(False)
        self.start.setText(tr(" Stop", " 중지"))
        self.start.setIcon(QIcon(pixmap("stop", color=DARK)))
        self.run_worker(Worker(self.profile, start=True, size=self.screen_size()))

    def update_phase(self, phase):
        if self.worker and not self.worker.stop.is_set():
            self.set_status(phase_label(phase))
            if phase == "running" and gamescope():
                self.hide()

    def finished(self):
        job = self.worker
        self.worker = None
        if self.exiting:
            # A hidden window does not emit lastWindowClosed. Explicitly
            # finish the event loop after the worker reaps both children.
            self.close()
            QApplication.quit()
            return
        self.problem = job.error
        if not job.start_session:
            self.report = "\n\n".join(
                f"[{row.level.upper()}]  {row.name}   ·   {row.detail}" for row in job.rows
            )
            if not self.problem:
                self.problem = next((row.detail for row in job.rows if row.level == "error"), "")
        self.show_report()
        self.details.setEnabled(True)
        self.start.setEnabled(True)
        self.again.setEnabled(True)
        for card in self.settings:
            card.setEnabled(True)
        self.refresh_labels()
        self.start.setIcon(QIcon(pixmap("pulse" if self.problem else "play", color=DARK)))
        self.start.setText(
            tr(" View details", " 점검 결과 보기") if self.problem else tr(" Launch", " 실행하기")
        )
        if self.problem:
            self.set_status(tr("Setup required", "설정 확인 필요"), warning=True)
        else:
            self.set_status(tr("Ready to launch", "실행 준비 완료"))
        if job.start_session:
            self.show()
            if QApplication.platformName() == "xcb":
                self.raise_()
                self.activateWindow()
            if self.problem:
                self.diagnostics()
        if self.pages.currentWidget() == self.main:
            self.start.setFocus()
        elif self.pages.currentWidget() == self.health:
            self.again.setFocus()

    def closeEvent(self, event):
        if self.worker:
            self.exiting = True
            self.worker.stop.set()
            event.ignore()
        else:
            event.accept()

    def eventFilter(self, target, event):
        if event.type() != QEvent.Type.KeyPress or not self.isActiveWindow():
            return False
        key = event.key()
        keys = Qt.Key
        actions = (keys.Key_Enter, keys.Key_Return, keys.Key_Escape)
        directions = (keys.Key_Up, keys.Key_Left, keys.Key_Down, keys.Key_Right)
        if key in actions and event.isAutoRepeat():
            return True
        if key in actions + directions and self.controller.duplicate(key):
            return True
        page = self.pages.currentWidget()
        if key == keys.Key_Escape:
            if page != self.main:
                self.home()
            elif self.worker and self.worker.start_session:
                self.action()
            else:
                self.close()
            return True
        if isinstance(target, QPushButton) and key in (keys.Key_Enter, keys.Key_Return):
            target.click()
            return True
        if key not in directions:
            return False
        if target in (self.options, self.output) and key in (keys.Key_Up, keys.Key_Down):
            return False
        if page == self.main:
            items = [self.details, self.start, *self.settings]
        elif page == self.health:
            items = [self.back, self.output, self.again, self.copy]
        else:
            items = [self.back, self.options]
        items = [item for item in items if item.isEnabled()]
        if not items:
            return False
        step = -1 if key in (keys.Key_Up, keys.Key_Left) else 1
        if page == self.main and target in self.settings and not self.portrait and key == keys.Key_Up:
            self.start.setFocus()
        else:
            index = items.index(target) if target in items else 0
            items[(index + step) % len(items)].setFocus()
        return True


def run(profile):
    app = QApplication([sys.argv[0]])
    app.setApplicationName(app_name())
    app.setDesktopFileName(command_name())
    font = QFont()
    font.setFamilies(["Inter", "Noto Sans", "Noto Sans CJK KR", "DejaVu Sans"])
    app.setFont(font)
    window = Window(profile)
    # Keep Python signal handling responsive even when the launcher is hidden
    # and there are no input events. Never call into Qt from a signal handler.
    shutdown = Event()
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, lambda *_: shutdown.set())
    signals = QTimer(app)
    signals.timeout.connect(lambda: window.close() if shutdown.is_set() and not window.exiting else None)
    signals.start(150)
    if gamescope():
        window.showFullScreen()
    else:
        screen = app.primaryScreen().availableGeometry()
        window.resize(min(window.width(), screen.width()), min(window.height(), screen.height()))
        window.show()
    return app.exec()
