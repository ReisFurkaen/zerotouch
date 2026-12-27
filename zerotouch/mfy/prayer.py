"""Two upright, edge-on hands. All distances are relative to wrist-to-fingertip length."""
from math import dist, isfinite


def _palm(hand, aspect):
    if len(hand) != 21:
        return None
    p = [(v.x * aspect, v.y) for v in hand]
    wrist = p[0]
    length = dist(wrist, p[12])
    if not .095 < length < 1.1 or not all(isfinite(a+b) for a,b in p):
        return None
    if wrist[1]-p[12][1] < .84*length:
        return None
    # Reject open palms facing the lens, pinches, fists and the two-finger scroll pose.
    if dist(p[5],p[17]) > .34*length or dist(p[8],p[20]) > .43*length:
        return None
    for tip in (8,12,16,20):
        base, joint, end = p[tip-3], p[tip-2], p[tip]
        if base[1]-end[1] < .18*length or joint[1]-end[1] < .075*length:
            return None
        if dist(base,end) < .86*(dist(base,joint)+dist(joint,end)):
            return None
    return p, length


def pair_position(hands, aspect):
    """Return approach center, tight-contact flag. No dependence on Left/Right labels."""
    if len(hands)!=2:
        return None
    a,b = (_palm(hand,aspect) for hand in hands)
    if not a or not b:
        return None
    (p,lp),(q,lq) = a,b
    if min(lp,lq) < .70*max(lp,lq):
        return None
    scale = (lp+lq)/2
    if abs(p[0][1]-q[0][1]) > .24*scale:
        return None
    gaps = [dist(p[i],q[i])/scale for i in (0,9,8,12,16)]
    if gaps[0] > .70 or max(gaps[1:]) > .55:
        return None
    # Two coincident detections of the same hand must not count as a pair.
    if max(gaps) < .045:
        return None
    center = ((p[9][0]+q[9][0])/(2*aspect), (p[9][1]+q[9][1])/2)
    contact = gaps[0] < .48 and gaps[1] < .33 and max(gaps[2:]) < .29
    return center, contact


class PrayerGesture:
    HOLD = 1.0
    GAP = .22
    RELEASE = .25

    def __init__(self):
        self.latched = False
        self.reset()

    def reset(self):
        # A dropout or pause may cancel a hold but cannot rearm a completed one.
        self.last = self.release_at = self.contact_at = None
        self.progress = 0.
        self.center = None

    def update(self, hands, stamp, aspect):
        """Return (reserve normal gesture processing, toggle once). Use camera timestamps."""
        if self.last is not None and not 0 < stamp-self.last <= self.GAP:
            self.reset()
        self.last = stamp
        pair = pair_position(hands, aspect)
        if pair:
            self.center, touching = pair
            self.release_at = None
            if self.latched:
                return True, False
            if not touching:
                self.progress = 0.
                self.contact_at = None
                return True, False
            if self.contact_at is not None:
                self.progress = min(1., self.progress+(stamp-self.contact_at)/self.HOLD)
            self.contact_at = stamp
            if self.progress >= 1.-1e-8:
                self.latched = True
                return True, True
            return True, False

        self.contact_at = None
        if len(hands)==2:
            self.progress = 0.
            # Both closed hands must reach the emergency-stop timer immediately.
            if all(len(h)==21 and all(h[i].y >= h[i-2].y for i in (8,12,16,20)) for h in hands):
                self.latched = False
                self.reset()
                return False, False
        if self.center is None and not self.latched:
            return False, False
        # Brief single-hand occlusion pauses the clock. Never trigger from one hand.
        if self.release_at is None:
            self.release_at = stamp
        if stamp-self.release_at < self.RELEASE:
            return True, False
        self.center = None
        self.progress = 0.
        if len(hands)==2 or (not hands and stamp-self.release_at >= .75):
            self.latched = False
        return False, False
