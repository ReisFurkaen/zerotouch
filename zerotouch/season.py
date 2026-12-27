"""Doomsday preview. No camera access, network calls or persistent video buffers."""
import logging
import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPen

from .i18n import tr
from .mfy.prayer import PrayerGesture
from .mfy.season_face import FaceTracker
from .season_art import draw_mask


class Season:
    def __init__(self,notify):
        self.notify = notify
        self.gesture = PrayerGesture()
        self.active = False
        self.started = None
        self.tracker = None
        self.reserved = False
        self.fault = False
        self.face_missing = False
        self.illumination = .9
        self.appeared = None
        self.last_seen = None

    def close(self):
        if self.tracker is not None:
            self.tracker.close()
            self.tracker = None
        self.appeared = None
        self.last_seen = None

    def interrupt(self):
        self.gesture.reset()
        self.reserved = False
        self.close()

    def switch(self,active):
        if active == self.active:
            return
        self.active = active
        self.started = time.monotonic()
        self.fault = self.face_missing = False
        self.appeared = None
        if not active:
            self.close()
        self.notify(active)

    def consume(self,hands,stamp,aspect):
        self.reserved,toggle = self.gesture.update(hands,stamp,aspect)
        if toggle:
            self.switch(not self.active)
        return self.reserved

    def message(self):
        if self.gesture.latched:
            return tr('Doomsday açık' if self.active else 'Doomsday kapalı')+' · '+tr('Ellerini ayır')
        if not self.gesture.progress:
            return tr('Avuçlarını birleştir')
        return 'DOOMSDAY  ·  '+str(round(100*self.gesture.progress))+'%'

    def paint(self,image,bgr,hands,now):
        if self.fault:
            return
        try:
            self._paint(image,bgr,hands,now)
        except Exception:
            logging.exception('Doomsday önizlemesi kapatıldı')
            self.fault = True
            self.close()

    def _paint(self,image,bgr,hands,now):
        w,h = image.width(),image.height()
        head = None
        age = now-self.started if self.started is not None else 10.
        if self.active:
            if self.tracker is None:
                self.tracker = FaceTracker()
            head = self.tracker.sample(bgr,now)
            self.face_missing = head is None and age>1. and (
                self.last_seen is None or now-self.last_seen>.45)
        with QPainter(image) as painter:
            if self.active:
                if head is not None:
                    if self.appeared is None:
                        self.appeared = now
                    elapsed = now-self.appeared
                    self.last_seen = now
                    exposure = float(bgr[::16,::16,1].mean())
                    target = min(1.,.67+.0025*exposure)
                    self.illumination += .12*(target-self.illumination)
                    fade = min(1.,max(0.,elapsed/.32))
                    painter.setOpacity(fade*fade*(3.-2.*fade))
                    draw_mask(painter,head,bgr,hands,self.illumination)
                    painter.setOpacity(1.)
                elif self.face_missing:
                    self.appeared = None
                    self.last_seen = None
                    text = tr('Yüz modeli yüklenemedi' if self.tracker.failed else 'Yüzünü kameraya göster')
                    painter.setPen(QColor(238,243,239))
                    box = painter.fontMetrics().boundingRect(text).adjusted(-10,-5,10,5)
                    box.moveCenter(image.rect().center())
                    box.moveBottom(h-13)
                    painter.fillRect(box,QColor(9,15,13,155))
                    painter.drawText(box,Qt.AlignCenter,text)

            if self.reserved and not self.gesture.latched and self.gesture.progress>0.:
                # Keep feedback below the scene, away from the face and hands.
                x,y = w//2-44,h-15
                painter.setPen(QPen(QColor(0,0,0,95),3,Qt.SolidLine,Qt.RoundCap))
                painter.drawLine(x,y,x+88,y)
                painter.setPen(QPen(QColor(201,216,201,220),2,Qt.SolidLine,Qt.RoundCap))
                painter.drawLine(x,y,x+round(88*self.gesture.progress),y)
