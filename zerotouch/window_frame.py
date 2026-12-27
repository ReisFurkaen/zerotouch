"""ZeroTouch caption controls with Windows non-client movement and resizing."""
import ctypes
from ctypes import wintypes

import win32api
import win32con as win
import win32gui
from .theme import tone
from PySide6.QtCore import QEvent, QPoint, QRectF, Qt
from PySide6.QtGui import QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QFrame, QHBoxLayout, QToolButton

from .i18n import tr


class CaptionButton(QToolButton):
    def __init__(self, kind, title, action):
        super().__init__()
        self.kind = kind
        self.native_hover = False
        self.setFixedSize(40, 34)
        self.setFocusPolicy(Qt.NoFocus)
        self.set_title(title)
        self.clicked.connect(action)

    def set_title(self, title):
        self.setToolTip(tr(title))
        self.setAccessibleName(self.toolTip())

    def paintEvent(self, event):
        hover = self.underMouse() or self.native_hover
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            if hover or self.isDown():
                fill = tone(43 if self.kind == 'close' else 32)
                if self.isDown():
                    fill = fill.darker(125)
                p.setPen(Qt.NoPen)
                p.setBrush(fill)
                p.drawRoundedRect(QRectF(self.rect()), 9, 9)
            p.translate(self.width()/2, self.height()/2)
            p.setPen(QPen(tone(100 if hover else 89), 1.5, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            if self.kind == 'minimize':
                p.drawLine(-5, 0, 5, 0)
            elif self.kind == 'close':
                p.drawLine(-5, -5, 5, 5)
                p.drawLine(-5, 5, 5, -5)
            elif self.window().isMaximized():
                p.drawRoundedRect(QRectF(-5, -2, 8, 8), 1, 1)
                p.drawPolyline([QPoint(-2,-3), QPoint(-2,-5), QPoint(6,-5), QPoint(6,3), QPoint(4,3)])
            else:
                p.drawRoundedRect(QRectF(-5, -5, 10, 10), 1.4, 1.4)


class WindowFrame(QFrame):
    def __init__(self, owner, logo):
        super().__init__(owner)
        self.logo = logo
        self.setObjectName('caption')
        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(2)
        layout.addWidget(CaptionButton('minimize', 'Simge durumuna küçült', owner.showMinimized))
        self.zoom = CaptionButton('zoom', 'Büyüt', self.toggle_zoom)
        layout.addWidget(self.zoom)
        layout.addWidget(CaptionButton('close', 'Kapat', owner.close))
        owner.installEventFilter(self)

    def toggle_zoom(self):
        window = self.window()
        if window.isMaximized():
            window.showNormal()
        else:
            window.showMaximized()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.WindowStateChange:
            self.zoom.set_title('Geri yükle' if obj.isMaximized() else 'Büyüt')
            self.zoom.update()
        return False

    def install(self):
        # Keep the system menu, snap layouts and standard sizing styles. Only
        # the non-client painting is replaced, not the Windows command loop.
        hwnd = int(self.window().winId())
        style = win32gui.GetWindowLong(hwnd, win.GWL_STYLE)
        win32gui.SetWindowLong(hwnd, win.GWL_STYLE, (style & ~win.WS_POPUP) | win.WS_OVERLAPPEDWINDOW)
        win32gui.SetWindowPos(hwnd, 0, 0, 0, 0, 0, win.SWP_FRAMECHANGED | win.SWP_NOACTIVATE
                              | win.SWP_NOMOVE | win.SWP_NOSIZE | win.SWP_NOZORDER)
        margins = (ctypes.c_int * 4)(1, 1, 1, 1)
        ctypes.windll.dwmapi.DwmExtendFrameIntoClientArea(wintypes.HWND(hwnd), margins)

    def hit_test(self, msg):
        # lParam uses signed physical screen coordinates, including on monitors
        # to the left of the primary display. QWidget geometry uses logical units.
        screen = (ctypes.c_short(msg.lParam).value, ctypes.c_short(msg.lParam >> 16).value)
        x, y = win32gui.ScreenToClient(msg.hWnd, screen)
        window = self.window()
        ratio = window.devicePixelRatioF()
        pos = QPoint(int(x / ratio), int(y / ratio))
        if not window.isMaximized() and not window.isFullScreen():
            left, right = pos.x() < 7, pos.x() >= window.width()-7
            if pos.y() < 7:
                return win.HTTOPLEFT if left else win.HTTOPRIGHT if right else win.HTTOP
            if pos.y() >= window.height()-7:
                return win.HTBOTTOMLEFT if left else win.HTBOTTOMRIGHT if right else win.HTBOTTOM
            if left or right:
                return win.HTLEFT if left else win.HTRIGHT
        if pos.y() > self.geometry().bottom() + 6:
            return win.HTCLIENT
        target = window.childAt(pos)
        if target is self.logo:
            return win.HTSYSMENU
        if target is self.zoom:
            return win.HTMAXBUTTON
        return win.HTCLIENT if isinstance(target, QAbstractButton) else win.HTCAPTION

    def handle_message(self, message):
        msg = wintypes.MSG.from_address(int(message))
        if msg.message == win.WM_NCCALCSIZE and msg.wParam:
            # The first RECT in NCCALCSIZE_PARAMS is the proposed client area.
            if ctypes.windll.user32.IsZoomed(wintypes.HWND(msg.hWnd)) and not self.window().isFullScreen():
                rect = wintypes.RECT.from_address(msg.lParam)
                center = ((rect.left + rect.right)//2, (rect.top + rect.bottom)//2)
                monitor = win32api.MonitorFromPoint(center, win.MONITOR_DEFAULTTONEAREST)
                left, top, right, bottom = win32api.GetMonitorInfo(monitor)['Work']
                rect.left, rect.top = max(rect.left, left), max(rect.top, top)
                rect.right, rect.bottom = min(rect.right, right), min(rect.bottom, bottom)
            return 0
        if msg.message == win.WM_NCHITTEST:
            return self.hit_test(msg)
        if msg.message in (win.WM_NCMOUSEMOVE, win.WM_MOUSEMOVE, 0x02A2):  # WM_NCMOUSELEAVE
            hover = msg.message == win.WM_NCMOUSEMOVE and msg.wParam == win.HTMAXBUTTON
            if self.zoom.native_hover != hover:
                self.zoom.native_hover = hover
                self.zoom.update()
        if msg.message == win.WM_NCLBUTTONDOWN and msg.wParam == win.HTMAXBUTTON:
            # Windows owns hover for Snap. Dispatch the press to Qt so that
            # dragging off the button before release cancels the click.
            x, y = win32gui.ScreenToClient(msg.hWnd, win32gui.GetCursorPos())
            win32gui.SendMessage(msg.hWnd, win.WM_LBUTTONDOWN, win.MK_LBUTTON, win32api.MAKELONG(x, y))
            return 0
        return None
