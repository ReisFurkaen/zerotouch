"""Jest kalibrasyonu ve zaman tabanlı eşik doğrulaması."""
import math
import statistics
from pathlib import Path
from .depolama import _oku, _yaz

from ..app_storage import PROFILES as PROFILE, profile_get, profile_set
STEPS = ('Açık avuç', 'Yumruk', 'Yalnız işaret parmağını bük', 'Yalnız başparmağını bük', 'Başparmak ve işaret parmağıyla kıskaç')
DEFAULT = {'close': [140]*4+[135], 'open': [155]*4+[150], 'pinch_close': .35, 'pinch_open': .5}


def valid_profile(data):
    try:
        return (isinstance(data,dict) and all(isinstance(data[k],list) and len(data[k]) == 5 for k in ('close','open'))
                and all(math.isfinite(a) and math.isfinite(b) and 0 <= a < b <= 180 for a,b in zip(data['close'],data['open']))
                and 0 < data['pinch_close'] < data['pinch_open'] < 3
                and math.isfinite(data.get('two_finger_gap',.95))
                and .2 <= data.get('two_finger_gap',.95) <= 1.5)
    except (KeyError, TypeError, ValueError, OverflowError):
        return False


def load_profile_sources():
    """Kayıtlı profilleri, oturumda öğrenilebilecek ellerden ayır."""
    data = profile_get('hands', {})
    if valid_profile(data):
        return {'Right':data, 'Left':data.copy()},set()
    if not isinstance(data,dict):
        data = {}
    missing = {key for key in ('Right','Left') if not valid_profile(data.get(key))}
    return {key:DEFAULT.copy() if key in missing else data[key] for key in ('Right','Left')},missing


def load_profiles():
    return load_profile_sources()[0]


def load_profile():
    return load_profiles()['Right']


def valid_saved_profiles(data):
    return valid_profile(data) or (isinstance(data,dict) and all(valid_profile(data.get(k)) for k in ('Right','Left')))


def save_profiles(profiles):
    if not isinstance(profiles,dict) or not all(valid_profile(profiles.get(k)) for k in ('Right','Left')):return False
    try:
        profile_set('hands',profiles,backup_if=valid_saved_profiles)
        return True
    except OSError:return False

def restore_profiles():
    data=profile_get('hands_backup',None)
    if not valid_saved_profiles(data):return False
    try:profile_set('hands',data);return True
    except OSError:return False


def build_profile(samples):
    if len(samples) != 5 or any(len(rows) < 15 for rows in samples):
        raise ValueError('Her poz için en az 15 geçerli ölçüm gerekiyor.')
    if any(len(row) != 6 or not all(isinstance(v,(float,int)) and math.isfinite(v) for v in row) for rows in samples for row in rows):
        raise ValueError('Geçersiz ölçüm alındı. Kalibrasyonu tekrarlayın.')
    for rows in samples:
        for i in range(5):
            values = sorted(row[i] for row in rows)
            if values[int(len(values)*.9)]-values[int(len(values)*.1)] > 25:
                raise ValueError('Poz fazla değişti. Her kayıt sırasında elinizi sabit tutarak tekrar deneyin.')
    medians = [[statistics.median(row[i] for row in rows) for i in range(6)] for rows in samples]
    opened, fist, index, thumb, pinch = medians
    closed = [index[0],fist[1],fist[2],fist[3],thumb[4]]
    if any(a-b < 18 for a,b in zip(opened[:5],closed)):
        raise ValueError('Açık ve bükülü pozlar yeterince ayrışmadı. Avucunuzu kameraya çevirerek tekrar deneyin.')
    if opened[5]-pinch[5] < .25:
        raise ValueError('Kıskaç ile açık el yeterince ayrışmadı. Parmak uçlarını birleştirerek tekrar deneyin.')
    profile = {'close':[b+(a-b)*.4 for a,b in zip(opened[:5],closed)],
               'open':[b+(a-b)*.7 for a,b in zip(opened[:5],closed)],
               'pinch_close':pinch[5]+(opened[5]-pinch[5])*.2,
               'pinch_open':pinch[5]+(opened[5]-pinch[5])*.35}
    if not valid_profile(profile):
        raise ValueError('Ölçümler geçersiz, kalibrasyonu tekrarlayın.')
    return profile


class StableHand:
    def __init__(self, profile):
        self.profile = profile
        self.initialized = False
        self.states = [False]*5
        self.pending = [None]*5
        self.since = [0]*5
        self.rest_thumb = None

    def relaxed_palm(self, gap, thumb_angle, learn=False):
        # Kilit açılışında serçe veya yüzük parmağı hafif bükülebilir.
        if not (self.states[0] and sum(self.states[:4]) >= 3 and thumb_angle > 85 and gap > self.profile['pinch_open']):
            return False
        if learn and thumb_angle >= 120:
            self.rest_thumb = max(self.rest_thumb or 0., thumb_angle)
        return True

    def update(self, angles, now):
        if not self.initialized:
            self.states = [angle >= self.profile["open"][i] for i, angle in enumerate(angles)]
            self.initialized = True
        for i, angle in enumerate(angles):
            opened, closed = self.profile['open'][i], self.profile['close'][i]
            if i == 4 and self.rest_thumb is not None:
                # Yalnız bu oturumdaki rahat avuca uyum sağla. Kayıtlı profili değiştirme.
                opened = min(opened, max(opened-25, self.rest_thumb-6))
                closed = min(closed, opened-10)
            desired = angle > closed if self.states[i] else angle >= opened
            if desired == self.states[i]:
                self.pending[i] = None
            elif self.pending[i] != desired:
                self.pending[i], self.since[i] = desired, now
            elif now-self.since[i] >= (.025 if abs(angle-(opened if desired else closed)) > 15 else .07):
                self.states[i] = desired
                self.pending[i] = None
        return list(self.states)


def transition_samples(rows, step):
    """Üç aç-kapat döngüsünü doğrular, kapalı pozun kararlı bölümünü seçer."""
    if step == 0:
        return rows
    if len(rows) < 30:
        raise ValueError('Hareket ölçümü yetersiz, tekrar deneyin.')
    feature = (lambda row: sum(row[:4])/4) if step == 1 else (lambda row: row[{2:0,3:4,4:5}[step]])
    values = sorted(feature(row) for row in rows)
    low, high = values[len(values)//5], values[len(values)*4//5]
    if high-low < (.2 if step == 4 else 18):
        raise ValueError('Açık ve kapalı hareketler ayrışmadı.')
    state, cycles = 'open', 0
    for row in rows:
        value = feature(row)
        if state == 'open' and value <= low+(high-low)*.2:
            state = 'closed'
        elif state == 'closed' and value >= high-(high-low)*.2:
            cycles += 1
            state = 'open'
    if cycles < 3:
        raise ValueError('En az üç kez kapatıp yeniden açın.')
    return sorted(rows,key=feature)[:max(15,len(rows)//3)]


# Her elin kullandığı pozlar; eski işaret-parmağı tıklaması artık istenmez.
CALIBRATION_POSES = {
    'Right': ('open', 'fist', 'thumb', 'pinch', 'select', 'scroll'),
    'Left': ('open', 'fist', 'thumb', 'pinch', 'select', 'scroll'),
}
POSE_LABELS = {
    'open': 'Avucunuzu rahatça açın; parmakları zorlayarak germeyin',
    'fist': 'Elinizi rahatça kapatın; sıkmanız gerekmez',
    'thumb': 'Yalnız başparmağınızı bükün, diğer parmakları açık tutun',
    'pinch': 'Başparmak ve işaret uçlarını birleştirin, diğer parmakları açık tutun',
    'select': 'Yalnız işaret parmağınızı uzatın, diğerlerini kapatın',
    'scroll': 'İşaret ve orta parmağı uzatıp yaklaştırın, diğerlerini kapatın',
}


class AutoCalibration:
    """Kamera hızından bağımsız, kararlı pozlarla ilerleyen kalibrasyon."""
    def __init__(self, hands, now):
        self.steps = [(hand, pose) for hand in hands for pose in CALIBRATION_POSES[hand]]
        self.index = 0
        self.samples = {hand: {} for hand in hands}
        self.result = {}
        self.rows = []
        self.ready_at = now + 1.2
        self.last_seen = None
        self.done = False
        self.repeat = 0
        self.release_rows = []
        self.await_release = False
        self.verifying = False
        self.verify_index = 0
        self.verify_poses = ("open", "pinch", "thumb", "fist", "select", "scroll")

    @property
    def hand(self):
        return self.steps[self.index][0]

    def median(self, hand, pose):
        return [statistics.median(row[i] for row in self.samples[hand][pose]) for i in range(7)]

    def matches(self, row, hand, pose):
        if pose == 'open':
            return sum(a > 115 for a in row[:4]) >= 3 and row[4] > 85 and row[5] > .25
        opened = self.median(hand, 'open')
        if pose == 'fist':
            return sum(row[i] < opened[i]-12 for i in range(4)) >= 3
        fist = self.median(hand, 'fist')
        up = [row[i] >= fist[i]+(opened[i]-fist[i])*.35 for i in range(4)]
        down = [row[i] <= fist[i]+(opened[i]-fist[i])*.75 for i in range(4)]
        if pose == 'thumb':
            return sum(up) >= 2 and row[4] < opened[4]-10
        if pose == 'pinch':
            return row[5] < opened[5]-.12
        if pose == 'select':
            thumb = self.median(hand, 'thumb')[4]
            return up[0] and sum(down[1:]) >= 2 and row[4] <= thumb+(opened[4]-thumb)*.75
        return all(up[:2]) and all(down[2:]) and row[6] < 1.45

    def build(self, hand):
        opened = self.median(hand, 'open')
        fist = self.median(hand, 'fist')
        thumb = self.median(hand, 'thumb')
        pinch = self.median(hand, 'pinch')
        closed = fist[:4]+[thumb[4]]
        # Görev pozlarında rahat tutulan açıları da kullan; yalnızca tam yumruğu
        # ölçmek yarı bükülen yüzük/serçe parmaklarını sürekli açık bırakıyordu.
        if 'scroll' in self.samples[hand]:
            scroll = self.median(hand,'scroll')
            opened[:2] = [min(opened[i],scroll[i]) for i in range(2)]
            closed[2:4] = [max(closed[i],scroll[i]) for i in (2,3)]
        if 'select' in self.samples[hand]:
            select = self.median(hand,'select')
            opened[0] = min(opened[0],select[0])
            closed[1:] = [max(closed[i],select[i]) for i in range(1,5)]
        if any(a-b < 10 for a,b in zip(opened[:5],closed)):
            raise ValueError('Açık ve kapalı pozlar yeterince ayrışmadı')
        span = opened[5]-pinch[5]
        if span < .15:
            raise ValueError('Açık el ile kıskaç yeterince ayrışmadı')
        profile = {
            'close': [b+(a-b)*.4 for a,b in zip(opened[:5],closed)],
            'open': [b+(a-b)*.7 for a,b in zip(opened[:5],closed)],
            'pinch_close': pinch[5]+span*.2,
            'pinch_open': pinch[5]+span*.35,
            'calibration_version': 5,
        }
        if 'scroll' in self.samples[hand]:
            profile['two_finger_gap'] = min(1.3, max(.5, self.median(hand,'scroll')[6]+.2))
        if not valid_profile(profile):
            raise ValueError('Eşikler güvenilir değil')
        return profile

    def update(self, row, now):
        if self.done:
            return 'Kalibrasyon tamamlandı • Profili onaylayabilir veya iptal edebilirsiniz'
        hand, pose = self.steps[self.index]
        if self.verifying:
            pose = self.verify_poses[self.verify_index]
        prefix = f'{"SAĞ EL" if hand == "Right" else "SOL EL"} — {"Kontrol provası" if self.verifying else f"Tekrar {self.repeat+1}/3"}\n{POSE_LABELS[pose]}'
        if now < self.ready_at:
            return prefix + ' • Hazırlanın'
        valid = row is not None and len(row) == 7 and all(math.isfinite(v) for v in row)
        if not valid or (self.last_seen is not None and now-self.last_seen > .3):
            self.rows = []; self.release_rows = []
        self.last_seen = now if valid else None
        if not valid:
            return prefix + ' • Elin tamamını kameraya gösterin; biraz yaklaştırın'
        if self.await_release:
            # Open between gestures; relax fingers between open-palm captures.
            baseline = self.median(hand,'open') if 'open' in self.samples[hand] else [140]*5+[.6,1.]
            released = (sum(row[:4])/4 >= sum(baseline[:4])/4-15 and row[5] >= baseline[5]-.15) if pose != 'open' else sum(row[:4])/4 < sum(baseline[:4])/4-12
            if not released:
                self.release_rows = []
            else:
                self.release_rows.append(now)
            if len(self.release_rows)<3 or now-self.release_rows[0]<.15:
                return f'{"SAĞ" if hand=="Right" else "SOL"} EL — Tekrar arası\n'+('Elinizi hafif kapatın. Ardından yeniden açmanız istenecek.' if pose=='open' else 'Elinizi açın; başparmak ve işaret parmağını ayırın. Sonra hareketi tekrarlayacağız.')
            self.await_release=False;self.release_rows=[];self.rows=[];self.ready_at=now+.3
            return prefix+' • Yeniden yapın; elinizin açısını veya mesafesini hafifçe değiştirebilirsiniz'
        if not self.matches(row,hand,pose):
            self.rows=[]
            return prefix+'\nHenüz ölçüm alınmıyor. Parmakları zorlamadan bu şekle yaklaşın; elinizi kameraya çevirin.'
        self.rows.append((now,list(row)))
        self.rows=[(t,r) for t,r in self.rows if now-t<=1.5]
        if len(self.rows)>=6:
            for i in range(7):
                values=sorted(r[i] for _,r in self.rows)
                if values[int(len(values)*.9)]-values[int(len(values)*.1)] > (32 if i<5 else .32):
                    self.rows=self.rows[-1:]
                    return prefix+' • Kısa süre rahat ve sabit tutun'
        progress=min(1.,(now-self.rows[0][0])/.45,len(self.rows)/8)
        if progress<1:
            return prefix+f' • %{int(progress*100)}'
        captured=[r for _,r in self.rows];self.rows=[]
        if self.verifying:
            profile=self.result[hand]
            med=[statistics.median(r[i] for r in captured) for i in range(7)]
            opened=[med[i]>=profile['open'][i] for i in range(5)]
            closed=[med[i]<=profile['close'][i] for i in range(5)]
            checks={'open':all(opened) and med[5]>=profile['pinch_open'],
                    'pinch':med[5]<=profile['pinch_close'],
                    'thumb':closed[4] and med[5]>=profile['pinch_open'],
                    'fist':all(closed[:4]),
                    'select':opened[0] and all(closed[1:]),
                    'scroll':all(opened[:2]) and all(closed[2:4]) and med[6]<=profile.get('two_finger_gap',.95)}
            if not checks[pose]:
                self.verifying=False;self.repeat=0
                self.index=self.steps.index((hand,pose));self.samples[hand].pop(pose,None)
                self.await_release=True
                return prefix+' • Eşiklerle uyuşmadı; yalnız bu pozu yeniden ölçeceğiz'
            self.verify_index+=1
            if self.verify_index<len(self.verify_poses):
                self.ready_at=now+1.;return prefix+' • Doğrulandı'
            self.verifying=False
            indices=[i for i,(h,_) in enumerate(self.steps) if h==hand]
            self.index=max(indices)
            if self.index==len(self.steps)-1:
                self.done=True
                return 'Ölçüm ve bağımsız poz provası tamamlandı • Profili onayla ile kaydedin'
            self.index+=1;self.repeat=0;self.ready_at=now+1.2
            return 'Bu el doğrulandı • Diğer ele geçiliyor'
        self.samples[hand].setdefault(pose,[]).extend(captured)
        self.repeat+=1
        if self.repeat<3:
            self.await_release=True
            return prefix+f' • {self.repeat}/3 tekrar alındı'
        self.repeat=0
        missing=[p for p in CALIBRATION_POSES[hand] if p not in self.samples[hand]]
        if missing:
            self.index=self.steps.index((hand,missing[0]));self.ready_at=now+1.
            return prefix+' • Kaydedildi'
        try:
            self.result[hand]=self.build(hand)
        except ValueError as exc:
            self.samples[hand].pop(pose,None);self.await_release=True
            return str(exc)+' • Son pozu yeniden ölçün; gerekirse iptal ederek baştan başlayın'
        self.verifying=True;self.verify_index=0;self.ready_at=now+1.2
        return 'Ölçümler alındı • Şimdi ayrı pozlarla kontrol edeceğiz; masaüstü komutları kapalı'
