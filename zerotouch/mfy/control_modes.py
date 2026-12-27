"""Tek el kıskaç hareketi ve mod geçişleri."""
class VisibilityActivation:
    def __init__(self):
        self.since={}; self.last=None; self.blocked=False
    def pause(self):
        self.blocked=True; self.since.clear()
    def manual(self):
        self.blocked=False; self.since.clear()
    def update(self,hands,now):
        if self.last is not None and now-self.last>.3: self.since.clear()
        self.last=now
        if not hands:
            self.blocked=False; self.since.clear(); return False,0.
        if self.blocked: return False,0.
        self.since={key:self.since.get(key,now) for key in hands}
        elapsed=max(now-start for start in self.since.values())
        return elapsed>=1., min(1.,elapsed)

class SinglePinch:
    HOLD = .25
    def __init__(self): self.reset()
    def reset(self):
        self.armed=False; self.closed=False; self.dragging=False; self.origin=None; self.started=0; self.motion=PinchMotion(); self.scale=None; self.gate=TimedHysteresis()
    def update(self,ratio,close_limit,open_limit,center,now,scale=None):
        state=self.gate.update(ratio,close_limit,open_limit,now)
        if state is False:
            click=self.closed and not self.dragging and .06<=now-self.started<self.HOLD
            self.closed=self.dragging=False; self.armed=True
            return 'click' if click else None
        if state is True and self.armed:
            self.armed=False; self.closed=True; self.origin=center; self.started=now; self.motion=PinchMotion(); self.scale=scale
        if self.closed:
            distance=sum((a-b)**2 for a,b in zip(center,self.origin))**.5
            if self.motion.moved(distance,now,self.scale) or now-self.started>=self.HOLD: self.dragging=True
            return 'drag' if self.dragging else 'pending'
        return None


class ModeStability:
    """Require 180 ms entry / 220 ms loss; never synthesize missing hands."""
    def __init__(self): self.current=None; self.pending=None; self.since=0
    def update(self,keys,now):
        keys=frozenset(keys)
        if self.current is None: self.current=keys; return True
        if keys==self.current: self.pending=None; return True
        if keys!=self.pending: self.pending=keys; self.since=now
        delay=.22 if len(keys)<len(self.current) else .18
        if now-self.since>=delay:
            self.current=keys; self.pending=None; return True
        return False

class PinchMotion:
    """Reject isolated position spikes; normalize movement by palm width."""
    def __init__(self): self.since=None
    def moved(self,distance,now,scale=None):
        threshold=.025 if scale is None else max(.012,min(.045,scale*.22))
        if distance<threshold*.75: self.since=None; return False
        if self.since is None:
            if distance<threshold: return False
            self.since=now
        return now-self.since>=.05


class TimedHysteresis:
    """Low values enter; high values leave. Boundary noise preserves state."""
    def __init__(self, enter_delay=.035, exit_delay=.045):
        self.enter_delay, self.exit_delay = enter_delay, exit_delay
        self.state = self.pending = None
        self.since = 0.

    def update(self, value, enter, leave, now):
        desired = True if value <= enter else False if value >= leave else None
        if desired is None or desired == self.state:
            self.pending = None
        elif desired != self.pending:
            self.pending, self.since = desired, now
        elif now-self.since >= (self.enter_delay if desired else self.exit_delay):
            self.state, self.pending = desired, None
        return self.state
