"""İki elin avuç konumunu izleyen kamera modeli."""
import logging
import math
import time
from contextlib import ExitStack
from copy import copy
from ..app_storage import resources

PROFILE_RATIO = .55


class HandPoints(list):
    """Ekran noktalarıyla aynı tespitin metrik 3B eklemlerini birlikte taşı."""
    def __init__(self, points, world):
        super().__init__(points)
        self.world = world


def _measurements(result):
    world = getattr(result,'hand_world_landmarks',None) or ()
    return [HandPoints(points,world[i] if i < len(world) else None)
            for i,points in enumerate(result.hand_landmarks)]


def palm_center(points):
    return tuple(sum(getattr(points[i], axis) for i in (0,5,9,13,17))/5 for axis in ('x','y'))


def assign_hands(detected, previous, active):
    """Başlangıç kutuları kimliği belirler; aktifken en yakın avuç izlenir."""
    if not active or not previous:
        hands = {}
        for points in detected:
            x, _ = palm_center(points)
            key = 'Right' if x > .5 else 'Left'
            if key not in hands:
                hands[key] = points
        return hands
    if len(detected) == 2 and len(previous) == 2:
        keys = list(previous)
        assignments = ((0,1),(1,0))
        def assignment_cost(order):
            distances = [math.dist(palm_center(detected[index]),previous[key]) for key,index in zip(keys,order)]
            return (sum(value >= .25 for value in distances),sum(distances))
        order = min(assignments,key=assignment_cost)
        if assignment_cost(order)[0] == 0:
            return {key:detected[index] for key,index in zip(keys,order)}
    pairs = sorted((math.dist(palm_center(points), center), key, index)
                   for key, center in previous.items()
                   for index, points in enumerate(detected))
    hands, used = {}, set()
    for gap, key, index in pairs:
        if gap < .25 and key not in hands and index not in used:
            hands[key] = detected[index]
            used.add(index)
    # Takipten çıkan el önceki karede bulunmadığından yeni kimlik adayı gerekir.
    # Yalnızca boş olan, görüntü konumuyla uyumlu tarafa yeniden bağlanır.
    for index, points in enumerate(detected):
        if index in used:
            continue
        x, _ = palm_center(points)
        key = 'Right' if x > .55 else 'Left' if x < .45 else None
        if key is not None and key not in hands:
            hands[key] = points
    return hands


class HandTracker:
    """Klasik izleme: önce ekran tarafı, sonra son görülen avuç konumu."""
    def __init__(self):
        self.positions = {}
        self.seen = {}

    def update(self, detected, active, now):
        self.positions = {side:point for side,point in self.positions.items()
                          if now-self.seen[side] < .25}
        hands = assign_hands(detected,self.positions,active)
        for side,points in hands.items():
            self.positions[side] = palm_center(points)
            self.seen[side] = now
        return hands


def span(hand, a, b, aspect):
    """İki noktanın görüntü yüksekliği cinsinden uzaklığı."""
    return math.hypot((hand[a].x-hand[b].x)*aspect, hand[a].y-hand[b].y)


def _size(hand, aspect):
    # Yandan görünen avuçta en dar eksen tek başına ölçek olamaz.
    return max(span(hand,5,17,aspect), span(hand,0,9,aspect))


def _valid(hand, width, height):
    if len(hand) != 21 or any(not (-.05 <= p.x <= 1.05 and -.05 <= p.y <= 1.05) for p in hand):
        return False
    if any(not (0 <= hand[i].x <= 1 and 0 <= hand[i].y <= 1) for i in (0,4,8,9)):
        return False
    return _size(hand,width/height)*height >= 8


def _separation(a, b, aspect, shift=(0.,0.)):
    ax, ay = palm_center(a)
    bx, by = palm_center(b)
    scale = max(_size(a,aspect), _size(b,aspect))
    return math.hypot((ax+shift[0]-bx)*aspect,ay+shift[1]-by)/scale


def _origin(cx, cy, side, width, height):
    return (min(width-side,max(0,round(cx-side/2))),
            min(height-side,max(0,round(cy-side/2))))


def _tile(width, height, index, fraction=.70):
    """Örtüşen kareler, ilk taramadan sonra dik duran ince eller için yatay genişletme."""
    side = max(1,round(fraction*min(width,height)))
    cols = 1+math.ceil((width-side)/(.8*side))
    rows = 1+math.ceil((height-side)/(.8*side))
    sweep, slot = divmod(index,cols*rows)
    row, col = divmod(slot,cols)
    return (round(col*(width-side)/max(1,cols-1)), round(row*(height-side)/max(1,rows-1)),
            side, 1.3 if sweep%2 else 1., 1.)


def _focus(hand, width, height, shift=(0.,0.)):
    xs = [p.x*width for p in hand]
    ys = [p.y*height for p in hand]
    short = min(width,height)
    extent = max(max(xs)-min(xs),max(ys)-min(ys))
    side = min(short,round(max(.28*short,2.4*extent)))
    x,y = _origin((max(xs)+min(xs))/2+shift[0]*width,
                  (max(ys)+min(ys))/2+shift[1]*height,side,width,height)
    sx = sy = 1.
    aspect = width/height
    if span(hand,5,17,aspect) < PROFILE_RATIO*span(hand,0,9,aspect):
        # Bilek-orta parmak doğrultusuna dik olan dar ekseni genişlet.
        if abs(xs[9]-xs[0]) < abs(ys[9]-ys[0]):
            sx = 1.3
        else:
            sy = 1.3
    return x,y,side,sx,sy


def _thumbnail(rgb):
    import cv2
    h,w = rgb.shape[:2]
    ratio = min(1.,320/max(w,h))
    small = cv2.resize(rgb,(max(1,round(w*ratio)),max(1,round(h*ratio))))
    return cv2.GaussianBlur(cv2.cvtColor(small,cv2.COLOR_RGB2GRAY),(3,3),0)


def _palm_shift(previous, current, hand):
    """Avuç çevresindeki doku eşleşmesi yalnızca yeni arama merkezini belirler."""
    import cv2
    h,w = current.shape
    cx,cy = palm_center(hand)
    size = _size(hand,w/h)*h
    side = min(w,h,max(12,min(56,round(1.6*size))))
    x,y = _origin(cx*w,cy*h,side,w,h)
    patch = previous[y:y+side,x:x+side]
    if patch.std() < 9:
        return 0.,0.
    radius = max(8,min(round(.16*min(w,h)),round(1.4*size)))
    left,top = max(0,x-radius),max(0,y-radius)
    area = current[top:y+side+radius,left:x+side+radius]
    scores = cv2.matchTemplate(area,patch,cv2.TM_CCOEFF_NORMED)
    _,peak,_,(mx,my) = cv2.minMaxLoc(scores)
    if peak < .70 or peak < scores[y-top,x-left]+.08:
        return 0.,0.
    # Tekrarlayan bir desen birden çok güçlü eşleşme verebilir.
    margin = max(3,side//4)
    scores[max(0,my-margin):my+margin+1,max(0,mx-margin):mx+margin+1] = -1
    if scores.max() > peak-.05:
        return 0.,0.
    return (left+mx-x)/w,(top+my-y)/h


def _motion_region(previous, current, hands, width, height):
    """Yeni hareketi ara. Genel ışık değişiminde düzenli taramayı koru."""
    import cv2
    h,w = current.shape
    _,mask = cv2.threshold(cv2.absdiff(previous,current),20,255,cv2.THRESH_BINARY)
    if mask.mean() > 70:
        return None
    for hand in hands:
        xs = [p.x*w for p in hand]
        ys = [p.y*h for p in hand]
        pad = round(_size(hand,w/h)*h)
        mask[max(0,int(min(ys))-pad):int(max(ys))+pad+1,
             max(0,int(min(xs))-pad):int(max(xs))+pad+1] = 0
    window = max(3,round(.20*min(w,h)))
    density = cv2.blur(mask,(window,window),borderType=cv2.BORDER_CONSTANT)
    _,peak,_,(cx,cy) = cv2.minMaxLoc(density)
    if peak < 22:
        return None
    side = round(.52*min(width,height))
    x,y = _origin(cx*width/w,cy*height/h,side,width,height)
    return x,y,side,1.,1.


def _crop_hands(rgb, region, detect):
    import cv2
    h,w = rgb.shape[:2]
    x,y,side,sx,sy = region
    patch = rgb[y:y+side,x:x+side]
    if sx != 1. or sy != 1.:
        patch = cv2.resize(patch,(round(side*sx),round(side*sy)))
    for hand in detect(patch.copy() if not patch.flags.c_contiguous else patch):
        # Kesit sınırında yarım kalan tespitleri komutlara aktarma.
        if any(not (0 <= p.x <= 1 and 0 <= p.y <= 1) for p in hand):
            continue
        for p in hand:
            p.x = (x+p.x*side)/w
            p.y = (y+p.y*side)/h
            if getattr(p,'z',None) is not None:
                p.z *= side/w
        if _valid(hand,w,h):
            yield hand


class HandSearch:
    """Önceki kare yalnızca arama bölgesini belirler. Her sonuç yeni bir ölçümdür."""
    def __init__(self):
        self.recent = []
        self.pending = None
        self.tile = 0
        self.fine_tile = 0
        self.next_scan = 0.
        self.thumbnail = None
        self.last_frame = None
        self.scan_frame = None
        self.scanned_motion = False

    def update(self, rgb, hands, now, detect):
        h,w = rgb.shape[:2]
        aspect = w/h
        found = []
        previous,stamp_previous = self.thumbnail,self.last_frame
        self.thumbnail = _thumbnail(rgb) if detect is not None else None
        self.last_frame = now
        if (previous is None or self.thumbnail is None or previous.shape != self.thumbnail.shape
                or not 0 < now-stamp_previous <= .18):
            previous = None
            self.scanned_motion = False
        if previous is None or now-self.next_scan > .15:
            self.scan_frame = None

        def duplicate(hand):
            return any(_separation(hand,other,aspect) < .65 for other in found)

        for hand in hands:
            if _valid(hand,w,h) and not any(_separation(hand,other,aspect) < .12 for other in found):
                found.append(hand)

        if len(found) == 2 or detect is None:
            self.recent = [(p,now) for p in found]
            self.pending = None
            self.scan_frame = None
            self.scanned_motion = False
            return found

        missing = []
        targets = [(p,t,True) for p,t in self.recent if now-t <= .25]
        # Her tam kare tespiti en fazla bir önceki elin aramasını iptal eder.
        for hand in found:
            if targets:
                index = min(range(len(targets)),key=lambda i: _separation(hand,targets[i][0],aspect))
                if _separation(hand,targets[index][0],aspect) < 1.6:
                    targets.pop(index)
        if self.pending is not None:
            candidate,stamp = self.pending
            if now-stamp <= .25:
                targets.append((candidate,stamp,False))
            self.pending = None
        for old,stamp,confirmed in targets:
            if len(found) >= 2 or duplicate(old):
                continue
            match = None
            shift = (0.,0.)
            if previous is not None and stamp == stamp_previous and time.monotonic()-now < .085:
                shift = _palm_shift(previous,self.thumbnail,old)
            if time.monotonic()-now < .085:
                candidates = _crop_hands(rgb,_focus(old,w,h,shift),detect)
                match = min((p for p in candidates if not duplicate(p)
                             and _separation(old,p,aspect,shift) < 1.6
                             and _separation(old,p,aspect) < 2.6
                             and .55 < _size(p,aspect)/_size(old,aspect) < 1.8),
                            key=lambda p: _separation(old,p,aspect,shift),default=None)
            if match:
                found.append(match)
            elif confirmed:
                missing.append((old,stamp))

        self.recent = ([(p,now) for p in found]+missing)[:2]
        # Kare başına en fazla iki ek çıkarım. Öncelik kayıp ellerde.
        if (len(targets) < 2 and len(self.recent) < 2 and now >= self.next_scan
                and time.monotonic()-now < .065):
            # Sürekli hareket eden bir nesne sabit duran eli tarama dışı bırakmasın.
            region = None
            # İki tarama arasında kadraja girip duran eli de yakala.
            reference = self.scan_frame if self.scan_frame is not None else previous
            if reference is not None and not self.scanned_motion:
                region = _motion_region(reference,self.thumbnail,found,w,h)
            self.scan_frame = self.thumbnail
            if time.monotonic()-now >= .065:
                return found
            self.scanned_motion = region is not None
            if region is None:
                # İlk altı geniş kesitten sonra her üç taramadan birini küçük ellere ayır.
                if self.tile >= 6 and (self.tile+self.fine_tile)%3 == 0:
                    region = _tile(w,h,self.fine_tile,.46)
                    self.fine_tile += 1
                else:
                    region = _tile(w,h,self.tile)
                    self.tile += 1
            self.next_scan = now+(.20 if found else .10)
            for candidate in _crop_hands(rgb,region,detect):
                if not duplicate(candidate):
                    # İlk kez kesitte bulunan el, sonraki karede doğrulanmalı.
                    self.pending = candidate,now
                    break
        return found


class FingerFilter:
    """Küçük veya yan elde parmak titreşimini avucun hareketinden ayırır."""
    def __init__(self):
        self.last = {}
        self.stamp = None

    def update(self, hands, now, shape):
        h,w = shape[:2]
        aspect = w/h
        dt = now-self.stamp if self.stamp is not None else 0.
        result = dict(hands)
        if 0 < dt <= .12:
            for key,points in hands.items():
                old = self.last.get(key)
                if old is None or _separation(old,points,aspect) > .85:
                    continue
                size = _size(points,aspect)
                narrow = span(points,5,17,aspect) < PROFILE_RATIO*span(points,0,9,aspect)
                if (size > .14 and not narrow) or not .80 < size/_size(old,aspect) < 1.25:
                    continue
                ax,ay = palm_center(old)
                bx,by = palm_center(points)
                limit = max(2.5,min(6.,.14*size*h))
                weight = math.exp(-dt/.05)
                filtered = HandPoints(points,getattr(points,'world',None))
                for i,p in enumerate(points):
                    if i in (0,5,9,13,17):
                        continue
                    dx = (old[i].x-ax)-(p.x-bx)
                    dy = (old[i].y-ay)-(p.y-by)
                    delta = math.hypot(dx*w,dy*h)
                    if 0 < delta < limit:
                        blend = weight*(1-(delta/limit)**2)
                        x,y = p.x+blend*dx,p.y+blend*dy
                        if 0 <= x <= 1 and 0 <= y <= 1:
                            filtered[i] = copy(p)
                            filtered[i].x,filtered[i].y = x,y
                result[key] = filtered
        # Eksik bir elin geçmişini sonraki kareye taşıma.
        self.last,self.stamp = result,now
        return result


class Vision:
    def __init__(self):
        self.tracker = HandTracker()
        self.search = HandSearch()
        self.fingers = FingerFilter()
        self.stack = ExitStack()
        self.detail = None
        self.gesture_hands = ()
        self.environment = ''
        self.reason = 'El bekleniyor'

    def __enter__(self):
        import mediapipe as mp
        self.mp = mp
        vision = mp.tasks.vision
        def model(mode, detection, presence):
            options = vision.HandLandmarkerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(resources()/'models'/'hand_landmarker.task')),
                running_mode=mode, num_hands=2, min_hand_detection_confidence=detection,
                min_hand_presence_confidence=presence)
            return self.stack.enter_context(vision.HandLandmarker.create_from_options(options))

        self.hands = model(vision.RunningMode.VIDEO,.40,.50)
        try:
            # Değişen kesitler VIDEO modelinin koordinat geçmişini bozmamalı.
            self.detail = model(vision.RunningMode.IMAGE,.32,.60)
        except (OSError,RuntimeError,ValueError):
            logging.exception('Bölgesel el araması başlatılamadı')
        return self

    def __exit__(self, *args):
        self.stack.close()

    def _detail_hands(self, rgb):
        if self.detail is None:
            return ()
        try:
            image = self.mp.Image(image_format=self.mp.ImageFormat.SRGB,data=rgb)
            return _measurements(self.detail.detect(image))
        except (RuntimeError,ValueError):
            logging.exception('Bölgesel el araması durduruldu')
            self.detail = None
            return ()

    def detect(self, rgb, timestamp, now, active=False):
        brightness = rgb[::16,::16].mean()
        self.environment = 'Işığı artırın' if brightness < 55 else 'Işığı azaltın' if brightness > 220 else ''
        image = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb)
        result = self.hands.detect_for_video(image, timestamp)
        # Avuçlar birleştiğinde iki el de görüntünün aynı yarısında olabilir.
        self.gesture_hands = self.search.update(rgb,_measurements(result),now,
                                                self._detail_hands if self.detail else None)
        hands = self.tracker.update(self.gesture_hands, active, now)
        self.reason = 'El izleniyor' if hands else 'El bekleniyor'
        return self.fingers.update(hands,now,rgb.shape)
