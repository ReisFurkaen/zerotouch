"""Branded, scrollable message dialogs with QMessageBox-compatible results."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QScrollArea,QWidget,QMessageBox as Native
from .i18n import tr
class MessageBox(QDialog):
    Yes=Native.Yes;No=Native.No;Ok=Native.Ok;Cancel=Native.Cancel;Close=Native.Close
    def __init__(self,parent=None):
        super().__init__(parent);self.setModal(True);self.resize(510,340);self.setMinimumWidth(340)
        layout=QVBoxLayout(self);layout.setContentsMargins(28,25,28,25);layout.setSpacing(18)
        brand=QLabel('ZERO TOUCH');brand.setObjectName('eyebrow');layout.addWidget(brand)
        self.heading=QLabel();self.heading.setObjectName('heading');self.heading.setWordWrap(True);self.heading.setTextFormat(Qt.PlainText);layout.addWidget(self.heading)
        area=QScrollArea();area.setWidgetResizable(True);area.setMinimumHeight(130);layout.addWidget(area,1)
        content=QWidget();body=QVBoxLayout(content);body.setContentsMargins(0,0,8,0);body.setSpacing(16);area.setWidget(content)
        self.message=QLabel();self.message.setWordWrap(True);self.message.setTextFormat(Qt.PlainText);self.message.setTextInteractionFlags(Qt.TextSelectableByMouse);body.addWidget(self.message)
        self.detail=QLabel();self.detail.setObjectName('muted');self.detail.setWordWrap(True);self.detail.setTextFormat(Qt.PlainText);body.addWidget(self.detail);body.addStretch()
        self.actions=QHBoxLayout();layout.addLayout(self.actions);self.cancel_result=self.Ok;self.setStandardButtons(self.Ok)
    def setWindowTitle(self,title):super().setWindowTitle(tr(title));self.heading.setText(tr(title))
    def setText(self,text):self.message.setText(tr(text))
    def setInformativeText(self,text):self.detail.setText(tr(text))
    def setTextFormat(self,fmt):pass  # All supplied messages remain plain text.
    def setStandardButtons(self,buttons):
        while self.actions.count():
            item=self.actions.takeAt(0)
            if item.widget():item.widget().deleteLater()
        self.actions.addStretch();self.cancel_result=self.No if buttons & self.No else self.Cancel if buttons & self.Cancel else self.Ok
        for flag,title in ((self.No,'Hayır'),(self.Cancel,'İptal'),(self.Close,'Kapat'),(self.Yes,'Evet'),(self.Ok,'Tamam')):
            if buttons & flag:
                button=QPushButton(tr(title));button.setAutoDefault(False)
                if flag in (self.Yes,self.Ok):button.setObjectName('primary')
                button.clicked.connect(lambda checked=False,value=flag:self.done(int(value)));self.actions.addWidget(button)
    def reject(self):self.done(int(self.cancel_result))
    @staticmethod
    def _show(parent,title,text,buttons):
        box=MessageBox(parent);box.setWindowTitle(title);box.setText(text);box.setStandardButtons(buttons);return box.exec()
    @staticmethod
    def warning(parent,title,text,*args):return MessageBox._show(parent,title,text,args[0] if args else MessageBox.Ok)
    @staticmethod
    def information(parent,title,text,*args):return MessageBox._show(parent,title,text,args[0] if args else MessageBox.Ok)
    @staticmethod
    def question(parent,title,text,*args):return MessageBox._show(parent,title,text,args[0] if args else MessageBox.Yes|MessageBox.No)
