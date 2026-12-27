"""Kullanıcı kalibrasyonuna eklenen oturumluk hareket ölçümleri."""
import ctypes
import math
from pathlib import Path
import win32api
import win32gui
import win32process
from ..app_storage import profile_get


def cursor_target(x, y, sensitivity, center=.65):
    """Sağ elin rahat erişim alanını ekranın tamamına eşler."""
    span = .4 / (sensitivity / 100)
    return (min(1,max(0,.5+(x-center)/span)),
            min(1,max(0,.5+(y-.45)/span)))


def foreground_exe():
    hwnd = win32gui.GetForegroundWindow()
    if not hwnd:
        return ''
    try:
        pid = win32process.GetWindowThreadProcessId(hwnd)[1]
        handle = win32api.OpenProcess(0x1000, False, pid)
        try:
            size = ctypes.c_ulong(32768)
            path = ctypes.create_unicode_buffer(size.value)
            if ctypes.windll.kernel32.QueryFullProcessImageNameW(
                    ctypes.c_void_p(int(handle)), 0, path, ctypes.byref(size)):
                return str(Path(path.value)).casefold()
        finally:
            handle.Close()
    except win32api.error:
        pass
    return ''


class MotionProfile:
    def __init__(self):
        self.apps = profile_get('applications', {})
        self.fatigue = False
        self.adaptive = True
        self.app = ''
        self.next_poll = 0.
        self.learned = {}
        self.reset()

    def reset(self):
        self.previous = None
        self.speed = 0.

    def target(self, points, side, sensitivity, now):
        if self.apps and now >= self.next_poll:
            self.next_poll = now+.4
            app = foreground_exe()
            if self.app != app:
                self.reset()
                self.app = app
        config = self.apps.get(self.app) or self.apps.get(Path(self.app).name, {})
        sensitivity = max(100,min(400,config.get('sensitivity',sensitivity)))
        fatigue = config.get('fatigue',self.fatigue)
        center = .35 if side=='Left' else .65
        if not self.adaptive and not fatigue:
            return cursor_target(points[8].x,points[8].y,sensitivity,center)
        gain = sensitivity/100
        width = max(.035, math.hypot(points[5].x-points[17].x,points[5].y-points[17].y))
        x,y = points[8].x,points[8].y
        scale, pace, tremor = self.learned.get(side,(width,.65,.001))
        if self.previous is not None and .001 < now-self.previous[2] < .25:
            dt = now-self.previous[2]
            delta = math.hypot(x-self.previous[0],y-self.previous[1])
            velocity = min(3.,delta/dt)
            if velocity < .1:
                tremor += .04*(min(.004,delta)-tremor)
            elif velocity < 2.:
                pace += .015*(velocity-pace)
            self.speed += min(1.,dt*9)*(velocity-self.speed)
            if delta < max(.0008,1.35*tremor):
                x,y = self.previous[:2]
        else:
            self.speed = 0.
        self.previous = x,y,now
        scale += .045*(width-scale)
        self.learned[side] = scale,pace,tremor
        gain *= min(1.3,max(.8,.115/scale))
        gain *= 1 + .45*min(1., self.speed/max(.32,pace*1.6))
        if fatigue:
            gain *= 1.22
        return tuple(min(1.,max(0.,.5+v*gain/.4)) for v in (x-center,y-(.51 if fatigue else .45)))
