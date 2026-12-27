"""Qt presentation adapters; internal Turkish control identifiers remain stable."""
from .theme import tone
from PySide6.QtWidgets import *
from PySide6 import QtWidgets as W
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPainter as Painter, QPainterPath, QPen
from .i18n import tr


def _draw_mark(painter, rect, points, color):
    if rect.isEmpty():
        return
    painter.save()
    painter.setRenderHint(Painter.Antialiasing)
    painter.translate(QRectF(rect).center())
    painter.setPen(QPen(tone(color), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    path = QPainterPath()
    path.moveTo(*points[0])
    for point in points[1:]:
        path.lineTo(*point)
    painter.drawPath(path)
    painter.restore()


_UP = ((-5, 2), (0, -2.5), (5, 2))
_DOWN = ((-5, -2), (0, 2.5), (5, -2))


class QSpinBox(W.QSpinBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        if self.buttonSymbols() != W.QAbstractSpinBox.ButtonSymbols.UpDownArrows:
            return
        option = W.QStyleOptionSpinBox()
        self.initStyleOption(option)
        steps = W.QAbstractSpinBox.StepEnabledFlag
        with Painter(self) as painter:
            for control, step, shape in (
                (W.QStyle.SC_SpinBoxUp, steps.StepUpEnabled, _UP),
                (W.QStyle.SC_SpinBoxDown, steps.StepDownEnabled, _DOWN),
            ):
                rect = self.style().subControlRect(W.QStyle.CC_SpinBox, option, control, self)
                active = self.isEnabled() and option.stepEnabled & step
                _draw_mark(painter, rect, shape, 81 if active else 61)


class TextMixin:
    def setText(self,text):super().setText(text if self.property('_no_translate') else tr(text))
    def setWindowTitle(self,text):super().setWindowTitle(tr(text))
    def setToolTip(self,text):super().setToolTip(tr(text))
class QLabel(TextMixin,W.QLabel):
    def __init__(self,*args,**kwargs):
        args=list(args)
        if args and isinstance(args[0],str):args[0]=tr(args[0])
        super().__init__(*args,**kwargs)
class QPushButton(TextMixin,W.QPushButton):
    def __init__(self,*args,**kwargs):
        args=list(args)
        if args and isinstance(args[0],str):args[0]=tr(args[0])
        super().__init__(*args,**kwargs)
class QCheckBox(TextMixin,W.QCheckBox):
    def __init__(self,*args,**kwargs):
        args=list(args)
        if args and isinstance(args[0],str):args[0]=tr(args[0])
        super().__init__(*args,**kwargs)
    def paintEvent(self,event):
        super().paintEvent(event)
        if not self.isChecked():
            return
        option=W.QStyleOptionButton()
        self.initStyleOption(option)
        rect=self.style().subElementRect(W.QStyle.SE_CheckBoxIndicator,option,self)
        with Painter(self) as painter:
            _draw_mark(painter,rect,((-5,0),(-1.5,3.5),(5,-4)),13 if self.isEnabled() else 83)
class QComboBox(W.QComboBox):
    def paintEvent(self,event):
        super().paintEvent(event)
        option=W.QStyleOptionComboBox()
        self.initStyleOption(option)
        rect=self.style().subControlRect(W.QStyle.CC_ComboBox,option,W.QStyle.SC_ComboBoxArrow,self)
        with Painter(self) as painter:
            _draw_mark(painter,rect,_DOWN,81 if self.isEnabled() else 61)
    def addItem(self,*args):
        args=list(args)
        for i,a in enumerate(args):
            if isinstance(a,str):args[i]=tr(a);break
        super().addItem(*args)
class QTabWidget(W.QTabWidget):
    def addTab(self,widget,*args):
        widget.setProperty('_source_tab',args[-1]);return super().addTab(widget,*args[:-1],tr(args[-1]))
    def tabText(self,index):
        widget=self.widget(index)
        return widget.property('_source_tab') if widget and widget.property('_source_tab') else super().tabText(index)
class QListWidget(W.QListWidget):
    def addItem(self,item):super().addItem(tr(item))
class QFormLayout(W.QFormLayout):
    def addRow(self,*args):
        args=list(args)
        if args and isinstance(args[0],str):args[0]=tr(args[0])
        super().addRow(*args)
from .modern_dialogs import MessageBox as QMessageBox
class QPainter(Painter):
    def drawText(self,*args):
        args=list(args)
        for i in range(len(args)-1,-1,-1):
            if isinstance(args[i],str):args[i]=tr(args[i]);break
        return super().drawText(*args)

class QDialogButtonBox(W.QDialogButtonBox):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        from .i18n import LANGUAGE
        labels={self.Save:('Kaydet','Save'),self.Cancel:('İptal','Cancel'),self.Ok:('Tamam','OK'),self.Close:('Kapat','Close')}
        for kind,names in labels.items():
            button=self.button(kind)
            if button:button.setText(names[LANGUAGE=='en'])
