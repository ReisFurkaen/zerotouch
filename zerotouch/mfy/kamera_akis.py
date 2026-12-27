"""Tek karelik paylaşımlı tampon. Sürücü yalnızca alt süreçte açılır."""
import logging
import multiprocessing as mp
import time

MODES = ((640, 480, 8), (640, 480, 15), (960, 540, 24), (1280, 720, 30))


def _capture(index, mode, buffer, meta, lock, stop, backend=0):
    import cv2
    import numpy as np

    cv2.setNumThreads(1)
    camera = cv2.VideoCapture(index, cv2.CAP_MSMF if backend else cv2.CAP_DSHOW)
    try:
        if not camera.isOpened():
            return
        parent = mp.parent_process()
        pixels = np.frombuffer(buffer, dtype=np.uint8)
        # DirectShow her çözünürlük/FPS değişikliğinde akışı yeniden açabilir.
        # Sürücünün kendi modunda oku, yalnızca yayımlanan kareleri sınırla.
        publish_at = 0.
        failed_since = None
        while not stop.value and parent.is_alive():
            try:
                ok, frame = camera.read()
            except cv2.error:
                ok = False
            stamp = time.monotonic()
            if not ok or frame is None or not frame.size:
                if failed_since is None:
                    failed_since = stamp
                if stamp-failed_since >= 2.5:
                    return
                time.sleep(.04)
                continue
            failed_since = None
            if stamp < publish_at:
                continue
            width, height, fps = MODES[mode.value]
            publish_at = max(publish_at+1/fps, stamp+0.5/fps)
            h, w = frame.shape[:2]
            ratio = min(1.,width/w,height/h)
            if ratio < 1.:
                frame = cv2.resize(frame,(round(w*ratio),round(h*ratio)))
            height, width = frame.shape[:2]
            with lock:
                pixels[:frame.size] = frame.reshape(-1)
                meta[:] = (meta[0]+1, stamp, width, height)
    finally:
        camera.release()


class LatestCamera:
    """Sürücü kilitlense bile tüketici sınırlı süre bekler."""
    def __init__(self, index):
        self.index = index
        self.ctx = mp.get_context('spawn')
        self.mode = self.ctx.RawValue('i', 2)
        self.process = None
        self.sequence = 0
        self.retry_at = self.captured_at = 0.
        self.restarts = self.failures = 0
        self.backend = 0
        self.closed = False
        self.status = 'Kamera açılıyor'

    def configure(self, level):
        self.mode.value = max(0, min(len(MODES)-1, level))

    def _start(self):
        self.buffer = self.ctx.RawArray('B', 1280*720*3)
        self.meta = self.ctx.RawArray('d', 4)
        self.lock = self.ctx.Lock()
        self.stop = self.ctx.RawValue('b', 0)
        self.sequence = 0
        process = self.ctx.Process(target=_capture, daemon=True,
            args=(self.index, self.mode, self.buffer, self.meta, self.lock, self.stop, self.backend))
        process.start()
        self.process = process
        self.deadline = time.monotonic()+15

    def _stop(self):
        process = self.process
        if process is None:
            return
        self.stop.value = 1
        process.join(.55)
        if process.is_alive():
            logging.warning('Kamera süreci yanıt vermedi, sonlandırılıyor')
            process.terminate()
            process.join(.4)
        if process.is_alive():
            process.kill()
            process.join(.4)
        if not process.is_alive():
            process.close()
            self.process = None

    def read(self):
        import numpy as np
        if self.closed:
            return False, None
        if self.process is None:
            if time.monotonic() < self.retry_at:
                time.sleep(.08)
                return False, None
            self._start()
        until = time.monotonic()+.28
        while time.monotonic() < until:
            alive = self.process.is_alive()
            if alive and self.lock.acquire(timeout=.01):
                try:
                    seq, stamp, width, height = self.meta
                    # Modelin gecikmesi, kamera sürücüsünün durduğu anlamına gelmez.
                    if seq and (self.sequence or time.monotonic()-stamp < .3):
                        self.deadline = stamp+4.
                    if seq != self.sequence and time.monotonic()-stamp < .22:
                        self.sequence = seq
                        self.captured_at = stamp
                        self.status = 'Kare bekleniyor'
                        self.failures = 0
                        shape = int(height), int(width), 3
                        return True, np.frombuffer(self.buffer, np.uint8, int(width*height*3)).reshape(shape).copy()
                finally:
                    self.lock.release()
            if not alive or time.monotonic() > self.deadline:
                reason = ('ilk kare bekleniyor' if not self.sequence else 'kare akışı durdu') if alive else f'süreç çıkış kodu {self.process.exitcode}'
                self._stop()
                self.failures += 1
                self.restarts += 1
                self.retry_at = time.monotonic()+min(8., .5*2**min(4,self.failures-1))
                self.status = 'Kamera bağlantısı kesildi • Yeniden bağlanılıyor'
                logging.warning('%s (%d, %s, %s)',self.status,self.restarts,
                                'MSMF' if self.backend else 'DirectShow',reason)
                self.backend = 1-self.backend
                break
            time.sleep(.005)
        return False, None

    def release(self):
        self.closed = True
        self._stop()
