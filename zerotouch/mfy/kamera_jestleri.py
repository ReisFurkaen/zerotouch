from .control_modes import PinchMotion, TimedHysteresis
import time
"""Ek jestlerin zaman ve yön durumu. İşletim sistemi eylemi içermez."""
class ExtraGestures:
    def __init__(self):
        self.left_start = None
        self.left_done = False
        self.motion = None
        self.axis = None
        self.last_tab = 0
        self.motion_seen = 0
        self.wheel_remainder = 0

    def left(self, fist, now):
        if fist is None:
            self.left_start = None
            return None
        if fist:
            if self.left_start is None:
                self.left_start, self.left_done = now, False
            if now-self.left_start >= .6 and not self.left_done:
                self.left_done = True
                return 'wheel'
        elif self.left_start is not None:
            duration = now-self.left_start
            self.left_start = None
            if not self.left_done and .15 <= duration <= .45:
                return 'show'
        return None

    def swipe(self, point, now):
        if point is None:
            # Kaybolan kare boyunca hareket üretme; yeniden görünüşte sıçrama yapma.
            self.motion = None
            if now-self.motion_seen > .25:
                self.axis = None
                self.wheel_remainder = 0
            return None
        if now-self.motion_seen > .3:
            self.motion = self.axis = None
            self.wheel_remainder = 0
        self.motion_seen = now
        if self.motion is None:
            self.motion = point
            return None
        dx, dy = point[0]-self.motion[0], point[1]-self.motion[1]
        if self.axis is None:
            if abs(dy) >= .018 and abs(dy) > abs(dx)*1.2:
                self.axis = 'y'
            elif abs(dx) >= .06 and abs(dx) > abs(dy)*1.6:
                self.axis = 'x'
        # Poz bırakılana kadar yön kilitli: kaydırma sekme değiştirmeye dönüşmez.
        if self.axis == 'x' and abs(dx) > .08 and now-self.last_tab > .5:
            self.last_tab, self.motion = now, point
            return ('tab', 1 if dx > 0 else -1)
        if self.axis == 'y':
            self.motion = point
            self.wheel_remainder += dy*3000
            notches = int(self.wheel_remainder/120)
            if notches:
                delta = notches*120
                self.wheel_remainder -= delta
                return ('scroll',delta)
        return None


class SelectionButton:
    """Sol kıskaç tek tık üretir; sağ seçim pozu ayrı tutulur."""
    def __init__(self):
        self.reset()

    def reset(self):
        self.armed = False
        self.pinching = False
        self.block_right = False
        self.gate = TimedHysteresis()

    def update(self, allowed, ratio, close_limit, right_pose, open_limit=None, now=None):
        clicked = False
        if not right_pose:
            self.block_right = False
        if ratio is None:
            self.armed = self.pinching = False
            self.gate = TimedHysteresis()
        else:
            state = self.gate.update(ratio, close_limit,
                                     open_limit if open_limit is not None else close_limit+.06,
                                     time.monotonic() if now is None else now)
            if state is False:
                self.pinching = False
                self.armed = True
            elif state is True and self.armed:
                self.pinching = True
                self.armed = False
                clicked = bool(allowed)
                self.block_right = clicked
        if self.pinching:
            self.block_right = True
        return right_pose and not self.block_right, clicked


class WindowPinch:
    """Kısa çift kıskacı, hareket ettirilen veya tutulan kıskaçtan ayırır."""
    def __init__(self):
        self.reset()

    def reset(self):
        self.closed = False
        self.armed = False
        self.started = 0
        self.origin = None
        self.dragging = False
        self.first_release = None
        self.window = None
        self.motion = PinchMotion(); self.scale = None
        self.gate = TimedHysteresis()

    HOLD = .35

    def update(self, ratio, close_limit, open_limit, center, now, window, both=False, scale=None):
        if self.first_release is not None and now-self.first_release > .65:
            self.first_release = None
        state = self.gate.update(ratio, close_limit, open_limit, now)
        if state is False:
            self.armed = True
            if self.closed:
                quick = now-self.started <= self.HOLD and not self.dragging and not both
                self.closed = self.dragging = False
                if quick and self.first_release is not None and self.window == window:
                    self.first_release = None
                    return 'toggle'
                self.first_release = now if quick else None
            return None
        if state is True and self.armed:
            self.closed, self.armed = True, False
            self.started, self.origin = now, center
            self.motion = PinchMotion(); self.scale = scale
            if self.window != window:
                self.first_release = None
            self.window = window
        if self.closed:
            distance = ((center[0]-self.origin[0])**2+(center[1]-self.origin[1])**2)**.5
            if both or self.motion.moved(distance,now,self.scale) or now-self.started >= self.HOLD:
                self.dragging = True
                self.first_release = None
            return 'drag' if self.dragging else 'pending'
        return None


class GesturePriority:
    """Durdurma jestini kilitler; eller açılmadan alt jestlere dönmez."""
    def __init__(self):
        self.stop_latched = False
        self.selection_since = None

    def update(self, right, left, selection, now):
        closing = lambda fingers: fingers is not None and not fingers[0] and sum(fingers) <= 1
        if closing(right) and closing(left):
            self.stop_latched = True
        if self.stop_latched and right and left and all(right) and all(left):
            self.stop_latched = False
        if not selection or self.stop_latched:
            self.selection_since = None
        elif self.selection_since is None:
            self.selection_since = now
        selected = self.selection_since is not None and now-self.selection_since >= .12
        return self.stop_latched, selected


def two_finger_pose(fingers, gap, profile):
    """Başparmak konumundan bağımsız kaydırma pozu."""
    return bool(fingers and fingers[:2] == [True,True] and not any(fingers[2:])
                and gap <= profile.get('two_finger_gap',.95))


class TwoFingerPose:
    """Confirm proximity; release immediately when the finger pose is lost."""
    def __init__(self):
        self.gate = TimedHysteresis(.05, .05)

    def update(self, fingers, gap, profile, now):
        if not (fingers and fingers[:2] == [True, True] and not any(fingers[2:])):
            self.gate = TimedHysteresis(.05, .05)
            return False
        close = profile.get('two_finger_gap', .95)
        return self.gate.update(gap, close, close+max(.10, close*.15), now) is True


class ClickGesture:
    """Bükülme ve yeniden açılmayı ayrı karelerde takip eder."""
    def __init__(self):
        self.reset()
        self.last_click = 0

    def reset(self):
        self.candidate = None
        self.started = 0

    def update(self, fingers, thumb, now):
        thumb_bent = not thumb and fingers[0] and sum(fingers[1:]) >= 2
        bent = 'right' if thumb_bent else None
        if self.candidate:
            opened = thumb
            duration = now-self.started
            if duration > 1.5 or sum(fingers[1:]) < 2:
                self.reset()
            elif opened:
                result = self.candidate if duration >= .08 and now-self.last_click > .4 else None
                self.reset()
                if result:
                    self.last_click = now
                return result
        elif bent:
            self.candidate = bent
            self.started = now
        return None
