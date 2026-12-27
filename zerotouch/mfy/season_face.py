"""Local, latest-frame-only face tracking for the seasonal preview."""
from dataclasses import dataclass
import logging
import math
import threading
import time
import numpy as np


# FaceMesh landmarks and their matching points on the 1122 x 1402 mask.
# Inset the boundary points slightly so the steel wraps past the skin line.
_FIT = (
    (10,561,57), (67,333,111), (54,189,247), (127,125,463),
    (234,111,635), (132,148,852), (172,204,1047), (150,305,1190),
    (148,425,1322), (152,561,1351), (377,697,1322), (379,817,1190),
    (397,918,1047), (361,974,852), (454,1011,635), (356,997,463),
    (284,933,247), (297,789,111),
    (33,248,598), (133,435,607), (362,687,607), (263,874,598), (1,561,856),
)
MASK_UV = np.array([(u,v) for _,u,v in _FIT],np.float64)


@dataclass(frozen=True)
class Head:
    x: float
    y: float
    scale: float
    landmarks: np.ndarray


def head_pose(points, width, height):
    def xy(i):
        return points[i].x*width, points[i].y*height
    l,r = sorted((xy(33),xy(263)))
    eye_span = math.dist(l,r)
    face_height = math.dist(xy(10),xy(152))
    if eye_span < 12 or face_height < 32:
        return None
    x,y = (l[0]+r[0])*.5, (l[1]+r[1])*.5
    scale = max(eye_span/84,face_height/164)
    landmarks = np.array([xy(i) for i,_,_ in _FIT],np.float64)
    if not np.isfinite(landmarks).all():
        return None
    return Head(x,y,scale,landmarks)


class FaceTracker:
    """Single producer, one inference at a time. The hand worker never waits for inference."""
    def __init__(self):
        self.wake = threading.Event()
        self.stop = threading.Event()
        self.frame = self.result = None
        self.failed = False
        self.thread = threading.Thread(target=self._run, name='ZeroTouch-Face', daemon=True)
        self.thread.start()

    def sample(self, bgr, now):
        if self.frame is None and not self.failed:
            self.frame = (now,bgr)
            self.wake.set()
        result = self.result
        return result[1] if result and now-result[0] < .24 else None

    def _run(self):
        try:
            import cv2
            from mediapipe.python.solutions.face_mesh import FaceMesh
            with FaceMesh(max_num_faces=1,refine_landmarks=False,
                          min_detection_confidence=.55,min_tracking_confidence=.55) as mesh:
                previous = None
                while not self.stop.is_set():
                    self.wake.wait()
                    if self.stop.is_set():
                        break
                    self.wake.clear()
                    stamp,frame = self.frame
                    h,w = frame.shape[:2]
                    if w>384:
                        frame = cv2.resize(frame,(384,round(h*384/w)))
                    result = mesh.process(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
                    head = head_pose(result.multi_face_landmarks[0].landmark,w,h) if result.multi_face_landmarks else None
                    if head and previous and math.hypot(head.x-previous.x,head.y-previous.y)<55*head.scale:
                        # Damp small landmark jitter, but avoid dragging the aperture behind a moving face.
                        motion = math.hypot(head.x-previous.x,head.y-previous.y)/head.scale
                        weight = min(1.,.58+motion*.055)
                        head = Head(*(getattr(head,k)*weight+getattr(previous,k)*(1-weight)
                                      for k in Head.__annotations__))
                    previous = head
                    self.result = (stamp,head)
                    del frame
                    self.stop.wait(max(0.,stamp+.066-time.monotonic()))
                    self.frame = None
        except Exception:
            logging.exception('Doomsday yüz takibi kullanılamıyor')
            self.failed = True
        finally:
            self.frame = self.result = None

    def close(self):
        self.stop.set()
        self.wake.set()
