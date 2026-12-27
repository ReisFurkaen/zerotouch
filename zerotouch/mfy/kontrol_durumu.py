"""Kontrol izni ve yalnızca ZeroTouch'ın bastığı girişlerin sahipliği."""
import logging
import threading
import time
from .control_modes import ModeStability, VisibilityActivation


class ControlState:
    def __init__(self):
        self.mode = ModeStability()
        self.paused = self.active = self.ready = False
        self.since = self.last = None
        self.signature = None
        self.resume = None
        self.message = 'Beklemede'

    def freeze(self, reason):
        self.resume = None
        self.ready = False
        self.since = None
        self.message = reason

    def pause(self):
        self.paused = True
        self.active = False
        self.freeze('Duraklatıldı')

    def enable(self):
        self.paused = False
        self.active = False
        self.freeze('Avucunuzu açın')

    def update(self, hands, neutral, now, reason):
        signature = frozenset(hands)
        stable = self.mode.update(signature, now)
        if self.last is not None and now-self.last > .32:
            self.active = False
            self.freeze('Takip kayıp')
        self.last = now
        # Kesintide girdileri hemen bırak. Yalnız aynı eller hızla geri dönerse
        # etkin oturumun kısa, açık avuçla doğrulama süresini kullan.
        resume = self.resume
        if not hands and self.ready:
            resume = (self.signature, now)
        if signature != self.signature:
            self.signature = signature
            self.freeze('El değişimi')
        if self.paused and (hands or reason == 'Kilitli'):
            self.freeze('Duraklatıldı • Etkinleştir’e basın')
            return False
        if not hands:
            self.active = False
            self.freeze(reason if reason != 'Kilitli' else 'Kilitli • El bekleniyor')
            if reason in ('Kilitli','El bekleniyor') and resume and now-resume[1] <= .20:
                self.resume = resume
            return False
        if not stable:
            self.freeze('El takibi dengeleniyor')
            return False
        if resume and signature == resume[0] and now-resume[1] <= .20 and neutral:
            self.active = True
        if not self.ready:
            if not neutral:
                self.freeze('Kilitli • Avucunuzu açın')
                return False
            if self.since is None:
                self.since = now
            delay = .25 if self.active else 1.
            if now-self.since < delay:
                self.message = f'Kilitli • Avuç açık {int(100*(now-self.since)/delay)}%'
                return False
            self.active = self.ready = True
        self.message = 'Kilitli • Kontrol aktif'
        return True


class ClassicControl(ControlState):
    """Eski etkinleştirme ve el değiştirme kuralları."""
    def __init__(self):
        super().__init__()
        self.last_visible = None
        self.activation = VisibilityActivation()
        self.progress = 0.

    def pause(self):
        super().pause()
        self.activation.pause()

    def enable(self):
        super().enable()
        self.last_visible = None
        self.activation.manual()
        self.active = True

    def update(self, hands, hand_open, now, reason):
        signature = frozenset(hands)
        stable = self.mode.update(signature,now)
        if self.last_visible is not None and now-self.last_visible >= .75:
            self.active = False
            self.freeze('Takip kayıp')
            self.activation.since.clear()
            self.last_visible = None
        if hands:
            self.last_visible = now
        if self.signature != signature:
            self.signature = signature
            self.freeze('El takibi dengeleniyor')
        if not hands:
            self.activation.update({},now)
            self.paused = False
            self.progress = 0.
            self.freeze('El kayıp' if self.active else 'El bekleniyor')
            return False
        if self.active and not stable:
            self.freeze('El takibi dengeleniyor')
            return False
        if not self.active:
            self.active,self.progress = self.activation.update(hands,now)
            if self.activation.blocked:
                self.freeze('Duraklatıldı • Ellerinizi çıkarıp tekrar gösterin')
            elif self.active:
                self.freeze('Kontrol aktif • Elinizi açın')
            else:
                prompt = 'Herhangi bir elinizi gösterin'
                self.freeze(f'{prompt} • {self.progress:.1f}/1 sn')
            return False
        if not self.ready:
            self.ready = bool(hand_open)
            self.message = 'Kontrol aktif • Hazır' if self.ready else 'Kontrol aktif • Elinizi açın'
            return False
        self.message = 'Kontrol aktif'
        return True


class InputGuard:
    def __init__(self, worker, api=None):
        if api is None:
            import win32api as api
        self.api = api
        self.worker = worker
        self.lock = threading.RLock()
        self.keys = []
        self.buttons = set()
        self.deadline = 0.
        self.expired = False

    def allow(self, stamp):
        with self.lock:
            if self.deadline and time.monotonic() >= self.deadline:
                self.expired = True
            if self.expired or self.worker.emergency_event.is_set() or self.worker.isInterruptionRequested():
                return False
            self.deadline = stamp+.32
            return self.valid()

    def valid(self):
        return (time.monotonic() < self.deadline and not self.worker.emergency_event.is_set()
                and not self.worker.isInterruptionRequested())

    def can_send(self):
        return (self.valid() and not self.worker.preview
                and not getattr(self.worker, 'tutorial_active', False))

    def perform(self, operation, *args):
        with self.lock:
            if self.can_send():
                operation(*args)

    def watchdog(self):
        with self.lock:
            if self.deadline and not self.valid():
                self.expired = True
                self.stop()

    def stop(self):
        with self.lock:
            self.deadline = 0.
            self.worker.keyboard_sample = self.worker.wheel_sample = None
            if self.worker._cursor:
                try:
                    self.worker._cursor.freeze()
                except Exception:
                    logging.exception('İmleç dondurulamadı')
            for up in tuple(self.buttons):
                try:
                    self.mouse(up)
                except Exception:
                    logging.exception('Fare düğmesi bırakılamadı')
            self._release_keys()

    def mouse(self, event, x=0, y=0, data=0, extra=0):
        with self.lock:
            if event in (4,16):
                if event not in self.buttons:
                    return
            elif not self.can_send():
                return
            if event in (2,8):
                self.buttons.add(event*2)
            self.api.mouse_event(event,x,y,data,extra)
            self.buttons.discard(event)

    def click(self, right=False):
        with self.lock:
            down,up = (8,16) if right else (2,4)
            if up in self.buttons:
                return
            try:
                self.mouse(down)
            finally:
                self.mouse(up)

    def chord(self, keys):
        with self.lock:
            try:
                for key in keys:
                    if not self.can_send():
                        return
                    if self.api.GetAsyncKeyState(key) & 0x8000:
                        continue
                    self.keys.append(key)
                    self.api.keybd_event(key,0,0,0)
            finally:
                self._release_keys()

    def _release_keys(self):
        for key in reversed(self.keys.copy()):
            try:
                self.api.keybd_event(key,0,2,0)
                self.keys.remove(key)
            except Exception:
                logging.exception('Tuş bırakılamadı')
