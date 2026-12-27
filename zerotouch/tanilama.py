"""Yerel ölçümler ve kişisel veri içermeyen tanılama özeti."""
import ctypes as c
import logging
from logging.handlers import RotatingFileHandler
from collections import deque
import os
import platform
import sys
import threading
import time
from .app_storage import DATA_DIR, write_json
from .version import VERSION
from .mfy.kamera_akis import MODES


def configure_logging():
    handler = RotatingFileHandler(DATA_DIR/'zerotouch.log', maxBytes=2_000_000,
                                  backupCount=3, encoding='utf8')
    logging.basicConfig(handlers=[handler], level=logging.INFO, force=True,
                        format='%(asctime)s %(levelname)s %(name)s %(message)s')
    def report(kind, exc, trace):
        logging.error('Beklenmeyen hata',exc_info=(kind,exc,trace))
    sys.excepthook = report
    threading.excepthook = lambda args: report(args.exc_type,args.exc_value,args.exc_traceback)


def diagnostic_report(worker, update_error):
    from uuid import uuid4
    path = DATA_DIR/'reports'/(time.strftime('ZeroTouch-%Y%m%d-%H%M%S-')+uuid4().hex[:12]+'.json')
    write_json(path,dict(version=VERSION, windows=platform.version(), cores=os.cpu_count(),
                         running=bool(worker and worker.isRunning()),
                         camera=getattr(worker,'metrics',{}), update_error=update_error))
    return path


class GPU:
    """En yoğun Windows GPU motoru. Desteklenmeyen sürücülerde değer yok."""
    def __init__(self):
        self.pdh = c.WinDLL('pdh')
        self.query = c.c_void_p()
        self.counter = c.c_void_p()
        if self.pdh.PdhOpenQueryW(None,0,c.byref(self.query)):
            raise OSError('PDH')
        if self.pdh.PdhAddEnglishCounterW(self.query, r'\GPU Engine(*)\Utilization Percentage',
                                          0,c.byref(self.counter)):
            self.close()
            raise OSError('GPU Engine')

    def read(self):
        class Item(c.Structure):
            _fields_ = [('name',c.c_wchar_p),('status',c.c_ulong),('value',c.c_double)]
        if self.pdh.PdhCollectQueryData(self.query):
            return None
        size,count = c.c_ulong(),c.c_ulong()
        def collect(buffer):
            return self.pdh.PdhGetFormattedCounterArrayW(self.counter,0x200,
                c.byref(size),c.byref(count),buffer)
        collect(None)
        if not 0 < size.value < 16_000_000:
            return None
        data = c.create_string_buffer(size.value)
        if collect(data):
            return None
        items = c.cast(data,c.POINTER(Item))
        engines = {}
        for index in range(count.value):
            item = items[index]
            if item.status in (0,1) and item.name:
                engine = item.name.partition('_luid_')[-1]
                engines[engine] = engines.get(engine,0.)+item.value
        return min(100,round(max(engines.values()))) if engines else None

    def close(self):
        self.pdh.PdhCloseQuery(self.query)


class SystemLoad:
    def __init__(self):
        self.values = (None,None,None)
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.run,name='ZeroTouch-telemetry',daemon=True)
        self.thread.start()

    def run(self):
        try:
            gpu = GPU()
        except (OSError,AttributeError):
            gpu = None
        previous = None
        try:
            while not self.stop.is_set():
                idle,kernel,user = c.c_ulonglong(),c.c_ulonglong(),c.c_ulonglong()
                cpu = ram = None
                if c.windll.kernel32.GetSystemTimes(c.byref(idle),c.byref(kernel),c.byref(user)):
                    total = kernel.value+user.value
                    if previous and total>previous[0]:
                        cpu = max(0,min(100,round(100*(1-(idle.value-previous[1])/(total-previous[0])))))
                    previous = total,idle.value
                memory = (c.c_ulong*16)(64)
                if c.windll.kernel32.GlobalMemoryStatusEx(c.byref(memory)):
                    ram = memory[1]
                self.values = cpu,gpu.read() if gpu else None,ram
                self.stop.wait(2)
        finally:
            if gpu: gpu.close()

    def close(self):
        self.stop.set()
        self.thread.join(.25)


class Performance:
    def __init__(self):
        self.load = SystemLoad()
        self.times = deque(maxlen=40)
        self.level = 1 if (os.cpu_count() or 2) <= 4 else 2
        self.change = self.last_hand = time.monotonic()
        self.latency = 0.
        self.status = ''

    def close(self):
        self.load.close()

    def record(self, camera, engaged, image, worker, vision):
        now = time.monotonic()
        self.times.append(now)
        fps = (len(self.times)-1)/max(.001,now-self.times[0])
        delay = 1000*(now-camera.captured_at)
        self.latency = .88*self.latency+.12*delay if self.latency else delay
        cpu,gpu,ram = self.load.values
        if engaged: self.last_hand = now
        idle = now-self.last_hand > 3
        if not idle and now-self.change > 8:
            if self.latency > 85 or (cpu or 0)>85 or (ram or 0)>92:
                self.level = max(1,self.level-1)
            elif self.latency < 42 and cpu is not None and cpu < 65 and (ram or 0)<85:
                self.level = min(3,self.level+1)
            self.change = now
        level = 0 if idle else self.level
        camera.configure(level)
        h,w = image.shape[:2]
        worker.metrics = dict(fps=round(fps,1), latency_ms=round(self.latency,1),
                              cpu=cpu,gpu=gpu,ram=ram,width=w,height=h,restarts=camera.restarts,
                              state=vision.reason, fps_limit=MODES[level][2], idle=idle,
                              environment=vision.environment)
        usage = '  '.join(f'{name} {value}%' if value is not None else f'{name} —'
                          for name,value in zip(('CPU','GPU','RAM'),(cpu,gpu,ram)))
        self.status = f'{fps:.1f} FPS · {self.latency:.0f} ms · {w}×{h} · {usage}'
        if idle:
            self.status += ' · Bekleme modu'
        return delay < 275
