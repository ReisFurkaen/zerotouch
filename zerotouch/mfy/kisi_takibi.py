"""Oturumluk omuz izi ve anatomik bilek eşleştirmesi. Görüntü saklanmaz."""
from dataclasses import dataclass
from .el_takibi import HandTracker, assign_hands, palm_center
from math import dist, isfinite
from contextlib import ExitStack
from ..app_storage import resources

ARMS = {'Right': (12, 14, 16), 'Left': (11, 13, 15)}


@dataclass
class Person:
    center: tuple
    width: float
    color: tuple
    joints: dict

    @classmethod
    def from_pose(cls, points, rgb):
        # Pose doğal kamera görüntüsünde, el modeli ve önizleme aynalı çalışır.
        joints = {i: (1-p.x, p.y) for i,p in enumerate(points)
                  if 11 <= i <= 16 and min(p.visibility or 0., p.presence if p.presence is not None else 1.) >= .5
                  and 0 < p.x < 1 and 0 < p.y < 1}
        if 11 not in joints or 12 not in joints:
            return None
        a, b = joints[11], joints[12]
        width = dist(a, b)
        if width < .09 or a[0] >= b[0]:
            return None
        x, y = (a[0]+b[0])/2, (a[1]+b[1])/2
        h, w = rgb.shape[:2]
        patch = rgb[int(y*h):int((y+.32*width)*h),
                    max(0,int((x-.22*width)*w)):int((x+.22*width)*w):4]
        if not patch.size:
            return None
        return cls((x,y), width, tuple(patch.mean(axis=(0,1))), joints)

    def arms(self):
        return {side: self.joints[w] for side, (s,e,w) in ARMS.items()
                if e in self.joints and w in self.joints
                and dist(self.joints[e],self.joints[w]) < 1.6*self.width
                and dist(self.joints[s],self.joints[e]) < 1.6*self.width}


class OwnerLock:
    def __init__(self):
        self.anchor = self.last = None
        self.seen = self.start = None
        self.lost = False
        self.reason = 'Beklemede'
        self.history = {}
        self.disputed = False
        self.label_conflict_since = None

    def select(self, people, now):
        if self.lost:
            self.reason = 'Takip kayıp • Tek başınıza Etkinleştir’e basın'
            return None
        if self.anchor is None:
            if len(people) != 1 or not .22 < people[0].center[0] < .78:
                self.start = self.last = None
                self.reason = 'Tek kişi olarak ortada durun • Omuzlarınızı gösterin'
                return None
            candidate = people[0]
            if (self.last is None or dist(candidate.center,self.last.center) > .08
                    or now-self.seen > .4 or dist(candidate.color,self.last.color) > 65):
                self.start = now
            self.last, self.seen = candidate, now
            if now-self.start < .45:
                self.reason = 'Kişi doğrulanıyor'
                return None
            self.anchor = candidate
        if now-self.seen >= .75:
            self.lost = True
            self.reason = 'Takip kayıp • Tek başınıza Etkinleştir’e basın'
            return None
        nearby = [p for p in people if dist(p.center,self.last.center) < min(.16, .42*self.last.width)
                  and .67 < p.width/self.last.width < 1.48]
        if len(nearby)>1:
            self.disputed = True
        if self.disputed or len(nearby) != 1 or dist(nearby[0].color,self.anchor.color) > 85:
            self.reason = 'Kişi belirsiz • Kontrol donduruldu'
            return None
        self.last, self.seen = nearby[0], now
        self.reason = 'Kilitli'
        return self.last

    def associate(self, owner, people, detected, now, extra_wrists=()):
        wrists = owner.arms()
        foreign = list(extra_wrists) + [p.joints[i] for p in people if p is not owner for i in (15,16) if i in p.joints]
        result = {}
        limit = max(.045, min(.115, owner.width*.29))
        if len(wrists)==2 and dist(*wrists.values()) < limit*1.1:
            return self.freeze()
        for points in detected:
            wrist = points[0].x, points[0].y
            if not all(isfinite(v) and 0 < v < 1 for v in wrist):
                continue
            matches = sorted((dist(wrist,pos),key) for key,pos in wrists.items())
            if not matches or matches[0][0] > limit:
                continue
            gap, key = matches[0]
            foreign_gap = min((dist(wrist,pos) for pos in foreign),default=float('inf'))
            if foreign_gap+.045 < gap:
                continue
            if (key in result or foreign_gap <= gap+.045
                    or (len(matches)>1 and matches[1][0]-gap < .035)):
                return self.freeze()
            if len(points) != 21 or any(not (0 < p.x < 1 and 0 < p.y < 1) for p in points):
                return self.freeze()
            if key in self.history:
                previous, stamp = self.history[key]
                if now-stamp < .24 and dist(wrist, previous) > .07+1.45*(now-stamp):
                    return self.freeze()
                other = self.history.get('Left' if key=='Right' else 'Right')
                if other and now-other[1] < .18 and now-stamp < .18:
                    if dist(wrist,other[0])+.035 < dist(wrist,previous):
                        return self.freeze()
            result[key] = points
        if len(result)==2:
            a,b = result.values()
            if dist((a[9].x,a[9].y),(b[9].x,b[9].y)) < limit:
                return self.freeze()
        self.label_conflict_since = None
        for key, points in result.items():
            self.history[key] = ((points[0].x,points[0].y),now)
        return result

    def hands_only(self, result, now):
        hands = {}
        self.reason = 'El bekleniyor'
        if self.anchor is not None and now-self.seen >= .75:
            self.lost = True
        if self.disputed or self.lost:
            self.reason = 'Takip kayıp • Tek başınıza Etkinleştir’e basın'
            return {}
        if len(result.hand_landmarks) > 2:
            return self.freeze()
        conflict = False
        for index, points in enumerate(result.hand_landmarks):
            if len(points) != 21 or any(not (0 < p.x < 1 and 0 < p.y < 1) for p in points):
                return self.freeze()
            wrist = points[0].x, points[0].y
            recent = sorted((dist(wrist,pos),side) for side,(pos,stamp) in self.history.items()
                            if 0 <= now-stamp < .27)
            labels = result.handedness[index] if index < len(result.handedness) else []
            label = labels[0].category_name if labels and labels[0].score >= .65 else None
            if len(recent)==2 and recent[1][0]-recent[0][0] < .035:
                return self.freeze()
            if recent and recent[0][0] < .105:
                key = recent[0][1]
                if label and key != label and len(recent)==2:
                    # Dirsek kaybolunca kısa etiket sapmasını iki sabit bilekle doğrula.
                    if len(result.hand_landmarks)!=2 or recent[0][0] > .045:
                        return self.freeze()
                    conflict = True
            else:
                key = label
            if key not in ARMS or key in hands:
                return self.freeze()
            if key in self.history:
                old,stamp = self.history[key]
                if now-stamp < .24 and dist(wrist,old) > .07+1.45*(now-stamp):
                    return self.freeze()
            hands[key] = points
        if len(hands)==2:
            a,b = hands.values()
            if any(dist((a[i].x,a[i].y),(b[i].x,b[i].y)) < .09 for i in (0,9)):
                return self.freeze()
        if conflict:
            if any(dist((pts[0].x,pts[0].y),self.history[side][0]) > .045 for side,pts in hands.items()):
                return self.freeze()
            if self.label_conflict_since is None:
                self.label_conflict_since = now
            if now-self.label_conflict_since >= .20:
                return self.freeze()
        else:
            self.label_conflict_since = None
        for key,points in hands.items():
            self.history[key] = (points[0].x,points[0].y),now
        if hands:
            self.reason = 'Yalnızca el takibi'
        return hands

    def freeze(self):
        self.reason = 'Eller belirsiz • Kontrol donduruldu'
        return {}


class Vision:
    def __init__(self, owner_lock=True):
        self.gesture_hands = ()
        self.classic = None if owner_lock else HandTracker()
        self.lock = OwnerLock()
        self.owner = None
        self.people = []
        self.environment = ''
        self.stack = ExitStack()
        self.hand_only = False
        self.next_pose = 0.

    def __enter__(self):
        import mediapipe as mp
        self.mp = mp
        vision = mp.tasks.vision
        def model(name):
            return mp.tasks.BaseOptions(model_asset_path=str(resources()/'models'/name))
        try:
            if self.classic is None:
                self.pose = self.stack.enter_context(vision.PoseLandmarker.create_from_options(
                    vision.PoseLandmarkerOptions(base_options=model('pose_landmarker_lite.task'),
                        running_mode=vision.RunningMode.VIDEO, num_poses=4)))
            self.hands = self.stack.enter_context(vision.HandLandmarker.create_from_options(
                vision.HandLandmarkerOptions(base_options=model('hand_landmarker.task'),
                    running_mode=vision.RunningMode.VIDEO, num_hands=2 if self.classic else 4)))
        except Exception:
            self.stack.close()
            raise
        return self

    def __exit__(self,*args):
        self.stack.close()

    def detect(self, rgb, timestamp, now, track_hands=True, active=False):
        import cv2
        def image(data):
            return self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=data)
        brightness = rgb[::16,::16].mean()
        tips = ['Işığı artırın'] if brightness < 55 else ['Işığı azaltın'] if brightness > 220 else []
        self.environment = ' • '.join(tips)
        self.gesture_hands = ()
        if not track_hands:
            self.lock.reason = 'Duraklatıldı • Etkinleştir’e basın'
            self.owner = None
            self.people = []
            self.next_pose = 0.
            return {}
        result = self.hands.detect_for_video(image(rgb), timestamp)
        if self.classic is not None:
            # Contact can put both palms in one screen half; retain the unassigned pair.
            self.gesture_hands = result.hand_landmarks
            hands = self.classic.update(result.hand_landmarks,active,now)
            self.lock.reason = 'El izleniyor' if hands else 'El bekleniyor'
            return hands
        if self.hand_only and now < self.next_pose and self.lock.anchor is None:
            return self.lock.hands_only(result,now)

        poses = self.pose.detect_for_video(image(cv2.flip(rgb,1)), timestamp).pose_landmarks
        self.people = []
        self.owner = None
        extra_wrists = []
        for pose in poses:
            person = Person.from_pose(pose,rgb)
            if person is None:
                extra_wrists.extend((1-p.x,p.y) for p in pose[15:17] if (p.visibility or 0.) >= .5)
            else:
                self.people.append(person)

        # Tek kişide, görünen elin dirsek-bilek zinciri eksikse vücut şartı yok.
        arms = self.people[0].arms() if len(self.people)==1 else {}
        missing = not arms or len(result.hand_landmarks) > len(arms)
        if not missing and len(arms)==1 and result.hand_landmarks:
            wrist = result.hand_landmarks[0][0]
            missing = dist((wrist.x,wrist.y),next(iter(arms.values()))) > .115
        if self.lock.anchor is not None and len(self.people)==1 and missing:
            if self.lock.select(self.people, now) is None:
                return {}
        if len(poses) <= 1 and missing and not self.lock.disputed:
            self.hand_only = True
            self.next_pose = now+.65
            self.people = []
            return self.lock.hands_only(result,now)

        was_hand_only = self.hand_only
        self.hand_only = False
        self.owner = self.lock.select(self.people,now)
        if self.owner is None and was_hand_only and len(poses)==1 and self.lock.anchor is None:
            self.hand_only = True
            self.people = []
            return self.lock.hands_only(result,now)
        if self.owner:
            p = self.owner
            if p.width < .19: tips.append('Yaklaşın')
            if p.width > .63: tips.append('Uzaklaşın')
            if abs(p.joints[11][1]-p.joints[12][1]) > .19*p.width:
                tips.append('Kamerayı omuzlara paralel tutun')
        self.environment = ' • '.join(tips)
        if self.owner is None or not self.owner.arms():
            return {}
        return self.lock.associate(self.owner,self.people,result.hand_landmarks,now,extra_wrists)

    def draw(self, picture, hands):
        import cv2
        from ..theme import bgr
        h,w = picture.shape[:2]
        def pixel(point):
            return round(point[0]*w),round(point[1]*h)
        for person in self.people:
            color = bgr(73) if person is self.owner else (128,128,128)
            joints = person.joints
            for a,b in ((11,12),(11,13),(13,15),(12,14),(14,16)):
                if a in joints and b in joints:
                    cv2.line(picture,pixel(joints[a]),pixel(joints[b]),color,2,cv2.LINE_AA)
            for point in joints.values():
                cv2.circle(picture,pixel(point),5,color,-1,cv2.LINE_AA)
            if person is self.owner:
                for side, points in hands.items():
                    wrist = points[0]
                    cv2.line(picture,pixel(joints[ARMS[side][2]]),pixel((wrist.x,wrist.y)),color,2)
