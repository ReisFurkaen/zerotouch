"""Five-second real camera smoke check; preview mode, no recordings/input."""
if __name__ == '__main__':
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QTimer
    from zerotouch.mfy.kamera_kontrolu import CameraWorker
    app=QApplication([]); worker=CameraWorker(0,True)
    seen=[]; counts=[0]; errors=[]
    def status(s):
        seen.append(s)
        if 'durdu:' in s: errors.append(s)
    def sample():
        if worker.take_frame() is not None: counts[0]+=1
    worker.status.connect(status); worker.finished.connect(app.quit)
    timer=QTimer(); timer.timeout.connect(sample); timer.start(50)
    worker.start(); QTimer.singleShot(5000,worker.requestInterruption)
    app.exec(); worker.wait()
    assert not errors, errors
    assert counts[0]>0, 'No camera/model preview received'
    print('PASS: real camera + model + worker, preview frames:',counts[0],'; no video saved, no desktop control.')
