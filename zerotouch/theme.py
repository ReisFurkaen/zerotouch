"""One hue per theme. QSS @lightness/opacity uses 0–100 and Qt alpha 0–255."""
import re
from PySide6.QtGui import QColor
from .app_storage import Settings

THEMES = {
    'ocean': ('Okyanus', 204, 1.0),
    'mint': ('Nane', 166, .88),
    'iris': ('İris', 255, .96),
    'rose': ('Gül', 337, .90),
    'amber': ('Kehribar', 36, .99),
    'graphite': ('Grafit', 215, .09),
}
doomsday = False
DEFAULT = 'ocean'
preferences = Settings('ZeroTouch','Preferences')
current = preferences.value('theme', DEFAULT)
if current not in THEMES:
    current = DEFAULT


def tone(light, alpha=255, *, theme=None):
    if doomsday and theme is None:
        # Temporary event palette, independent of the user's saved theme.
        value = light*.74 if light<=40 else 29.6+(light-40)*1.1733
        saturation = 22 if light < 44 else 19 if light < 82 else 12
        return QColor.fromHsl(145,saturation*255//100,round(value*2.55),alpha)
    _, hue, intensity = THEMES[theme or current]
    saturation = 38 if light < 18 else 32 if light < 40 else 53 if light < 60 else 85 if light < 84 else 68
    return QColor.fromHsl(hue,round(saturation*2.55*intensity),round(light*255/100),alpha)


def bgr(light):
    return tone(light).getRgb()[:3][::-1]


def stylesheet(template):
    def replace(match):
        color = tone(int(match[1]))
        if match[2] is None:
            return color.name()
        return f'rgba({color.red()},{color.green()},{color.blue()},{match[2]})'
    return re.sub(r'@(\d+)(?:/(\d+))?',replace,template)


def select(key):
    global current
    if key not in THEMES:
        return
    preferences.setValue('theme', key)
    current = key


BASE = """
QWidget {color:@97;font-family:'Segoe UI';font-size:14px;selection-background-color:@31;selection-color:@100;}
QWidget:window {background:@11;}
QDialog:window {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 @18,stop:0.55 @14,stop:1 @19);}
QLabel {background:transparent;border:0;}
QLabel#brand {font-size:27px;font-weight:700;color:@99;}
QLabel#heading {font-size:21px;font-weight:600;color:@98;}
QLabel#muted {color:@79;font-size:13px;}
QLabel#status {color:@94;font-weight:600;}
QLabel#action {color:@75;font-weight:600;}
QLabel#eyebrow {color:@73;font-size:12px;font-weight:600;letter-spacing:2px;}
QFrame#card,QFrame#dock {
    background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 @41/95,stop:0.55 @22/145,stop:1 @27/135);
    border:1px solid @85/48;border-top-color:@92/86;
    border-left-color:@87/65;border-radius:20px;
}
QPushButton {
    background:qlineargradient(x1:0,y1:0,x2:0.35,y2:1,stop:0 @30,stop:1 @21);
    border:1px solid @31;border-top-color:@45;border-left-color:@38;
    border-bottom-color:@15;border-radius:12px;padding:10px 15px;min-height:18px;color:@97;
}
QPushButton:hover {background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 @37,stop:1 @27);border-color:@58;}
QPushButton:pressed {background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 @11,stop:1 @23);border-color:@14;border-bottom-color:@45;}
QPushButton:disabled {background:@12/125;color:@67;border-color:@75/38;}
QFrame#dock QPushButton {padding:12px 7px;font-weight:600;}
QFrame#caption {background:@8/110;border:1px solid @86/48;border-bottom-color:@86/72;border-radius:13px;}
QToolButton#headerAction {
    background:qlineargradient(x1:0,y1:0,x2:0.35,y2:1,stop:0 @28,stop:1 @21);
    border:1px solid @34;border-top-color:@45;border-bottom-color:@15;
    border-radius:12px;padding:9px 12px;color:@96;font-size:13px;font-weight:600;
}
QToolButton#headerAction:hover {background:@34;border-color:@64;}
QToolButton#headerAction:pressed {background:@16;border-bottom-color:@52;}
QToolButton#headerAction:focus {border-color:@80;}
QToolButton#headerAction:disabled {background:@19;color:@71;}
QPushButton#primary {
    background:qlineargradient(x1:0,y1:0,x2:1,y2:0.6,stop:0 @73,stop:1 @67);
    border:1px solid @69;border-top-color:@87;border-bottom-color:@48;
    color:@13;font-weight:600;
}
QPushButton#primary:hover {background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 @81,stop:1 @76);}
QPushButton#primary:pressed {background:@56;border-color:@47;border-bottom-color:@79;}
QPushButton#primary:disabled {background:@23;color:@66;border-color:@28;}
QPushButton#stop {background:@25;color:@93;border-color:@49;border-top-color:@63;}
QPushButton#stop:hover {background:@34;}
QPushButton#stop:pressed {background:@20;}
QPushButton#stop:disabled {background:@20;color:@64;border-color:@30;}
QPushButton:focus,QPushButton#primary:focus,QPushButton#stop:focus {border-color:@90;}
QLineEdit,QSpinBox,QDoubleSpinBox,QComboBox,QTextEdit,QPlainTextEdit {
    background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 @9,stop:0.18 @13,stop:1 @15);
    border:1px solid @25;border-top-color:@9;border-bottom-color:@38;
    border-radius:10px;padding:9px;color:@97;
}
QLineEdit:focus,QSpinBox:focus,QDoubleSpinBox:focus,QComboBox:focus,QTextEdit:focus,QPlainTextEdit:focus {border-color:@67;}
QSpinBox,QComboBox {min-height:24px;padding:9px 48px 9px 13px;}
QSpinBox QLineEdit {background:transparent;border:0;padding:0;}
QSpinBox:disabled,QSpinBox:disabled QLineEdit,QComboBox:disabled {color:@71;}
QComboBox {min-width:100px;}
QSpinBox::up-button,QSpinBox::down-button,QComboBox::drop-down {
    subcontrol-origin:padding;width:38px;border:0;border-left:1px solid @39;
    background:qlineargradient(x1:0,y1:0,x2:0.4,y2:1,stop:0 @29,stop:1 @22);
}
QSpinBox::up-button {subcontrol-position:top right;border-top-right-radius:9px;border-bottom:1px solid @16;}
QSpinBox::down-button {subcontrol-position:bottom right;border-bottom-right-radius:9px;}
QComboBox::drop-down {subcontrol-position:center right;border-top-right-radius:9px;border-bottom-right-radius:9px;}
QSpinBox::up-button:hover,QSpinBox::down-button:hover,QComboBox::drop-down:hover {background:@35;}
QSpinBox::up-button:pressed,QSpinBox::down-button:pressed,QComboBox::drop-down:on {background:@20;}
QSpinBox::up-button:disabled,QSpinBox::down-button:disabled,QSpinBox::up-button:off,QSpinBox::down-button:off,QComboBox::drop-down:disabled {background:@18;}
QSpinBox::up-arrow,QSpinBox::down-arrow,QComboBox::down-arrow {image:none;width:0;height:0;background:transparent;}
QComboBox QAbstractItemView {background:@16;color:@97;selection-background-color:@29;selection-color:@96;border:1px solid @39;padding:5px;outline:0;}
QComboBox QAbstractItemView::item {min-height:28px;padding:3px 8px;}
QCheckBox {spacing:10px;padding:7px 0;}
QCheckBox:disabled {color:@67;}
QCheckBox::indicator {width:19px;height:19px;border:1px solid @60;border-radius:6px;background:@13;}
QCheckBox::indicator:checked {background:qlineargradient(x1:0,y1:0,x2:0.5,y2:1,stop:0 @82,stop:1 @59);border-color:@71;}
QCheckBox::indicator:hover,QCheckBox::indicator:focus {border-color:@88;}
QCheckBox::indicator:disabled {background:@23;border-color:@41;}
QTabWidget::pane {border:0;background:transparent;}
QTabBar#navigation {background:@9/145;border:1px solid @82/42;border-radius:16px;}
QTabBar::tab {background:transparent;color:@80;padding:10px 13px;margin:4px;border:1px solid transparent;border-radius:12px;font-weight:600;}
QTabBar#navigation[compact="true"]::tab {padding:10px 6px;margin:4px 2px;font-size:13px;}
QTabBar::tab:hover {background:@75/23;color:@100;}
QTabBar::tab:selected {
    background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 @51/93,stop:1 @42/92);
    color:@88;border-color:@71/100;border-top-color:@85/150;
}
QScrollArea {border:0;background:transparent;}
QScrollBar:vertical {background:transparent;width:8px;margin:2px;}
QScrollBar:horizontal {background:transparent;height:8px;margin:2px;}
QScrollBar::handle {background:@43;border-radius:3px;min-height:28px;min-width:28px;}
QScrollBar::handle:hover {background:@63;}
QScrollBar::add-line,QScrollBar::sub-line {height:0;width:0;}
QScrollBar::add-page,QScrollBar::sub-page {background:transparent;}
QListWidget {background:@13/155;border:1px solid @83/60;border-radius:16px;padding:8px;outline:0;}
QListWidget::item {padding:13px 15px;margin:3px;border:1px solid transparent;border-radius:9px;}
QListWidget::item:hover {background:@73/26;}
QListWidget::item:selected {background:@26;border-color:@54;color:@100;}
QGroupBox {border:1px solid @25;border-radius:14px;margin-top:18px;padding:18px;}
QGroupBox::title {subcontrol-origin:margin;left:16px;padding:0 7px;color:@90;}
QProgressBar {background:@17;border:0;border-radius:5px;min-height:10px;text-align:center;color:white;}
QProgressBar::chunk {background:@60;border-radius:5px;}
QSlider::groove:horizontal {height:5px;background:@25;border-radius:2px;}
QSlider::sub-page:horizontal {background:@62;border-radius:2px;}
QSlider::handle:horizontal {width:16px;margin:-7px 0;background:@94;border:2px solid @52;border-radius:9px;}
QSlider::handle:horizontal:hover {background:@76;border-color:@88;}
QMenu {background:@15;border:1px solid @30;border-radius:10px;padding:7px;}
QMenu::item {padding:10px 24px;border-radius:6px;}
QMenu::item:selected {background:@31;}
QToolTip {background:@21;color:@100;border:1px solid @43;padding:8px;}

QLabel#zeroBubble {background:@14;color:@97;border:1px solid @33;border-top-color:@52;border-radius:14px;padding:14px;font-size:13px;}
QPushButton#swatch {min-height:26px;padding:9px 7px;font-size:13px;font-weight:600;border-radius:13px;}
QPushButton#swatch:checked {
    background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 @10,stop:1 @21);
    border:1px solid @73;border-top-color:@59;border-bottom-color:@86;color:@98;
}
QPushButton#swatch:focus {border:2px solid @96;padding:8px 6px;}
QFrame#card QPushButton#primary {padding:11px 16px;}
"""

EVENT_STYLE = """
QLabel#brand {font-size:20px;letter-spacing:2px;color:@90;font-weight:600;}
QFrame#dock {border:1px solid @52/88;border-top-color:@69/103;}
QTabBar#navigation {border:1px solid @50/72;background:@8/180;}
QPushButton#primary {background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 @86,stop:1 @72);color:@10;border-color:@78;}
QPushButton#primary:hover {background:@88;}
QPushButton#primary:pressed {background:@64;}
QPushButton#primary:disabled {background:@20;color:@55;}
"""
