"""Kare ölçümleri ve oturumluk jest kararları. Sistem girdisi üretmez."""
import math
from collections import deque
from statistics import median

from .el_takibi import palm_center, span


JOINTS = ((5,6,8),(9,10,12),(13,14,16),(17,18,20),(2,3,4))


def depth_features(points, angles, pinch, gap, narrow):
    """Örtüşen parmakların derinliğini aynı tespitin dünya koordinatlarından ölç."""
    world = getattr(points,'world',None)
    if not world or len(world) != 21:
        return angles,pinch,gap
    xyz = [(p.x,p.y,p.z) for p in world]
    if any(v is None or not math.isfinite(v) for pt in xyz for v in pt):
        return angles,pinch,gap
    width = math.dist(xyz[5],xyz[17])
    length = math.dist(xyz[0],xyz[9])
    if not (.025 < width < .15 and .035 < length < .18 and .35 < width/length < 1.6):
        return angles,pinch,gap
    fused = []
    for angle,(a,b,c) in zip(angles,JOINTS):
        u = [x-y for x,y in zip(xyz[a],xyz[b])]
        v = [x-y for x,y in zip(xyz[c],xyz[b])]
        norm = math.hypot(*u)*math.hypot(*v)
        if norm < 1e-5:
            return angles,pinch,gap
        cosine = sum(x*y for x,y in zip(u,v))/norm
        measured = math.degrees(math.acos(max(-1.,min(1.,cosine))))
        weight = .60 if narrow else .28
        fused.append(angle+max(-28.,min(28.,weight*(measured-angle))))
    # Uçlar görüntüde çakışsa bile derinlikte belirgin biçimde ayrı olabilir.
    separation = math.dist(xyz[4],xyz[8])/width
    spacing = math.dist(xyz[8],xyz[12])/width
    pinch = max(pinch,min(pinch+.55,.78*separation))
    gap = max(gap,min(gap+.35,.75*spacing))
    return fused,pinch,gap


class SessionFit:
    """Yalnızca rahat açık elden, dar sınırlar içinde ve tek oturum için öğren."""
    def __init__(self):
        self.samples = deque(maxlen=20)
        self.done = False

    def learn(self, profile, angles, pinch, score, now):
        if self.done:
            return
        if (score < .78 or angles[0] < 150 or min(angles[:4]) < 135
                or sum(a >= 148 for a in angles[:4]) < 3 or angles[4] < 125
                or not .72 <= pinch <= 2.5):
            self.samples.clear()
            return
        if self.samples and now-self.samples[-1][0] > .18:
            self.samples.clear()
        self.samples.append((now,angles,pinch))
        if len(self.samples) < 6 or now-self.samples[0][0] < .32:
            return
        columns = list(zip(*(row[1] for row in self.samples)))
        if any(max(col)-min(col) > 18 for col in columns):
            return
        opened = [max(142 if i < 4 else 130,min(profile['open'][i],median(col)-8))
                  for i,col in enumerate(columns)]
        close = max(.30,min(.40,median(row[2] for row in self.samples)*.34))
        profile.update(open=opened,close=[angle-15 for angle in opened],
                       pinch_close=close,pinch_open=close+.17)
        self.done = True
        self.samples.clear()


class GestureHistory:
    """Geometrik ölçüm kalitesi ile pozun zamansal tutarlılığını ayrı tut."""
    def __init__(self):
        self.last = None
        self.poses = deque(maxlen=5)

    def quality(self, points, shape, now):
        h,w = shape[:2]
        aspect = w/h
        size = max(span(points,0,9,aspect),span(points,5,17,aspect))
        center = palm_center(points)
        score = min(1.,size*h/19)
        clipped = sum(not (0 <= p.x <= 1 and 0 <= p.y <= 1) for p in points)
        score -= min(.65,clipped*.16)
        if min(span(points,a,b,aspect) for a,b,_ in JOINTS) < .025*size:
            score -= .22
        if self.last:
            stamp,old,scale = self.last
            dt = now-stamp
            shift = math.hypot((old[0]-center[0])*aspect,old[1]-center[1])
            if not 0 < dt <= .20:
                self.poses.clear()
            elif shift > max(.10,1.5*size)+2*dt or not .5 < size/max(scale,1e-6) < 2:
                score -= .55
        self.last = now,center,size
        if score < .55:
            self.poses.clear()
        return max(0.,score)

    def observe(self, digits, pinch, profile, quality, now):
        if pinch <= profile['pinch_close'] and any(digits[:4]):
            pose = 'Kıskaç'
        elif not any(digits[:4]):
            pose = 'Yumruk'
        elif digits[:4] == [True,True,False,False]:
            pose = 'İki parmak'
        elif digits[0] and not any(digits[1:4]):
            pose = 'İşaret'
        elif sum(digits[:4]) >= 3:
            pose = 'Açık el' if digits[4] else 'Başparmak bükülü'
        else:
            pose = 'Geçiş'
        while self.poses and now-self.poses[0][0] > .24:
            self.poses.popleft()
        self.poses.append((now,pose))
        votes = sum(p == pose for _,p in self.poses)
        stable = (pose != 'Geçiş' and votes >= 2 and votes/len(self.poses) >= .6
                  and self.poses[-2][1] == pose and quality >= .55)
        score = quality*(.45+.55*votes/max(3,len(self.poses)))
        if pose == 'Geçiş':
            score = min(score,.49)
        return pose,round(100*score),stable