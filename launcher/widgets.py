"""Qt controls and vector artwork for the handheld layout."""

from pathlib import Path

from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import (
    QGridLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QWidget,
)

ART = Path(__file__).with_name("art")
MINT = "#64efcb"
DARK = "#102638"

PATHS = {
    "play": '<path d="M6 3.8a1 1 0 0 1 1.5-.85l13 8.2a1 1 0 0 1 0 1.7l-13 8.2A1 1 0 0 1 6 20.2Z" fill="COLOR" stroke="none"/>',
    "stop": '<rect x="5" y="5" width="14" height="14" rx="2" fill="COLOR" stroke="none"/>',
    "back": '<path d="M21 12H3m8-8-8 8 8 8"/>',
    "pulse": '<path d="M2 12h5l3-9 4 18 3-9h5"/>',
    "apps": '<path d="M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z"/>',
    "monitor": '<rect x="2" y="4" width="20" height="14" rx="2"/><path d="M12 18v3m-4 0h8"/>',
    "layers": '<path d="m2 7 10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5"/>',
    "next": '<path d="m9 6 6 6-6 6"/>',
    "move": '<path d="M2 12h20M12 2v20m-6-6-4-4 4-4m12 8 4-4-4-4M8 6l4-4 4 4M8 18l4 4 4-4"/>',
    "refresh": '<path d="M21 11a9 9 0 1 0-2 7M21 4v7h-7"/>',
    "copy": '<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M16 5V3H3v13h2"/>',
    "check": '<path d="m4 13 5 5L20 6"/>',
}


def pixmap(name: str, size: int = 22, color: str = MINT) -> QPixmap:
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"
        stroke="COLOR" stroke-width="2" fill="none" stroke-linecap="round"
        stroke-linejoin="round">{PATHS[name]}</svg>""".replace("COLOR", color)
    image = QPixmap(size * 2, size * 2)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    image.setDevicePixelRatio(2)
    return image


def button(text: str, icon: str, callback, *, primary=False):
    control = QPushButton(text)
    control.setObjectName("primary" if primary else "secondary")
    control.setCursor(Qt.CursorShape.PointingHandCursor)
    control.setIcon(QIcon(pixmap(icon, color=DARK if primary else MINT)))
    control.setIconSize(QSize(20, 20))
    control.clicked.connect(callback)
    return control


def label(text="", name="") -> QLabel:
    control = QLabel(text)
    control.setTextFormat(Qt.TextFormat.PlainText)
    control.setObjectName(name)
    return control


class ElidedLabel(QLabel):
    def __init__(self, name):
        super().__init__()
        self.setObjectName(name)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

    def paintEvent(self, event):
        text = self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, self.width())
        QPainter(self).drawText(self.rect(), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text)


class Banner(QWidget):
    def __init__(self):
        super().__init__()
        self.scene = QSvgRenderer(str(ART / "horizon.svg"))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        shape = QPainterPath()
        shape.addRoundedRect(area, 20, 20)
        painter.setClipPath(shape)
        # Protect the left half for text. On portrait panels extend the sky
        # above the art, and on ultra-wide screens crop only the left margin.
        w, h = self.width(), self.height()
        width = min(max(w, h * 2.6), w * 1.1, h * 3.65)
        height = min(h, width / 2.6)
        height = max(height, width / 3)
        y = h - height if height < h else (h - height) / 2
        painter.fillPath(shape, QColor("#192c44"))
        frame = QRectF(w - width, y, width, height)
        painter.save()
        painter.setClipRect(frame, Qt.ClipOperation.IntersectClip)
        self.scene.render(painter, frame)
        painter.restore()
        if y > 0:
            shade = QLinearGradient(0, y, 0, y + height * 0.35)
            shade.setColorAt(0, QColor("#192c44"))
            shade.setColorAt(1, QColor(25, 44, 68, 0))
            painter.fillRect(QRectF(0, y, w, height * 0.36), shade)
        painter.setPen(QPen(QColor(255, 255, 255, 30), 2))
        painter.drawPath(shape)


class Setting(QPushButton):
    def __init__(self, icon, title, callback):
        super().__init__()
        self.setObjectName("setting")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.title = title
        self.clicked.connect(callback)
        layout = QGridLayout(self)
        layout.setContentsMargins(18, 12, 13, 12)
        layout.setHorizontalSpacing(9)
        layout.setVerticalSpacing(8)
        badge = label()
        badge.setPixmap(pixmap(icon, 19))
        self.value = ElidedLabel("value")
        arrow = label()
        arrow.setPixmap(pixmap("next", 19, "#93aabe"))
        layout.addWidget(badge, 0, 0, Qt.AlignmentFlag.AlignBottom)
        layout.addWidget(label(title, "caption"), 0, 1, Qt.AlignmentFlag.AlignBottom)
        layout.addWidget(self.value, 1, 0, 1, 2, Qt.AlignmentFlag.AlignTop)
        layout.addWidget(arrow, 0, 2, 2, 1)
        layout.setColumnStretch(1, 1)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)

    def set_value(self, value):
        self.value.setText(value)
        self.setAccessibleName(f"{self.title} {value}")
        self.setToolTip(value)


STYLE = """
QWidget#window { background: #0d1622; }
QWidget { color: #f4f8fd; font-size: 16px; }
QLabel { background: transparent; }
QLabel#brand { font-size: 24px; font-weight: 750; }
QLabel#edition { color: #60e4c5; font-size: 12px; letter-spacing: 1px;
  font-weight: bold; background: #143339; border-radius: 6px; padding: 5px 9px; }
QLabel#title { font-size: 40px; font-weight: 750; }
QLabel#section { font-size: 19px; font-weight: 700; }
QLabel#value { font-size: 18px; font-weight: 600; }
QLabel#caption { color: #b6c7d7; font-size: 15px; font-weight: 500; }
QLabel#muted { color: #92a8bf; font-size: 14px; }
QLabel#key { font-weight: bold; color: #d5e0eb; border: 1px solid #567088;
 border-radius: 10px; min-width: 20px; min-height: 20px; font-size: 13px; }
QLabel#status { font-size: 15px; font-weight: 600; color: #75f2cc; }
QLabel#status[warning=true] { color: #ffd594; }
QLabel#description { font-size: 17px; color: #c1d3e5; }
QPushButton { font-weight: 600; border-radius: 12px; border: 2px solid transparent;
 background: #192738; padding: 10px 17px; min-height: 22px; }
QPushButton#secondary { font-size: 15px; }
QPushButton#setting { padding: 0; border: 2px solid #233548; border-radius: 15px; background: #162435; }
QPushButton#setting:disabled { background: #121d2a; border-color: #192434; }
QPushButton#setting:hover, QPushButton#secondary:hover { background: #23394d; }
QPushButton#setting:focus, QPushButton#secondary:focus { background: #1a3542; border: 2px solid #67edcc; }
QPushButton#primary { font-size: 18px; color: #0b2730; font-weight: 700; min-width: 134px;
 background: #64efcb; padding: 12px 21px; border: 3px solid transparent; }
QPushButton#primary:focus { border: 3px solid #e2fff5; }
QPushButton#primary:hover { background: #98ffe0; }
QPushButton#primary:pressed { background: #43c4ac; }
QPushButton#primary:disabled { background: #4b6e74; color: #c4e1df; }
QPushButton:pressed { background: #365368; }
QPushButton:disabled { color: #8ba3b9; }
QListWidget, QPlainTextEdit { border: 1px solid #2c4259; background: #131f30;
 selection-background-color: #245d5c; border-radius: 15px; padding: 8px; outline: 0; }
QPlainTextEdit { padding: 15px; font-size: 15px; color: #dbe7f2; }
QListWidget::item { padding: 13px 18px; border-radius: 10px; min-height: 28px; border: 2px solid transparent; }
QListWidget::item:hover { background: #223649; }
QListWidget::item:selected { background: #1f434c; border: 2px solid #61eeca; color: #f4ffff; }
QScrollBar:vertical { width: 10px; background: #122032; border-radius: 5px; }
QScrollBar::handle:vertical { min-height: 35px; background: #446077; border-radius: 5px; }
QScrollBar::sub-line:vertical, QScrollBar::add-line:vertical { height: 0; }
"""
