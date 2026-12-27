"""Local gesture mappings; native defaults remain in the existing engine."""
import json, os, time
from pathlib import Path
from .i18n_widgets import QWidget,QVBoxLayout,QHBoxLayout,QListWidget,QPushButton,QDialog,QFormLayout,QComboBox,QSpinBox,QDialogButtonBox,QMessageBox,QLabel
from .i18n_widgets import QPainter
from .i18n import tr
PATH=Path(__file__).with_name('gesture_mappings.json')
DEFAULTS={'cursor':'İşaret → imleç','selection':'İşaret pozu → basılı tutma','thumb':'Başparmak → sağ tık','pinch':'Kıskaç → tık / taşıma / boyutlandırma','scroll':'İki parmak → kaydırma / sekme','fist':'Ana el yumruk → klavye','left_fist':'Yardımcı yumruk → tekerlek / öne getir'}
ACTIONS={'left':'Sol tık','right':'Sağ tık','keyboard':'Klavye','wheel':'Kolay işlem tekerleği','play':'Oynat / duraklat','up':'Ses artır','down':'Ses azalt','mute':'Sessiz','copy':'Kopyala','paste':'Yapıştır','undo':'Geri al','desktop':'Masaüstü','next':'Sonraki sekme','previous':'Önceki sekme'}
CHOICES={'hand':['Right','Left','Either'],'pose':['open','fist','pinch','index','two'],
         'trigger':['hold','release'],'direction':['none','left','right','up','down'],'action':list(ACTIONS)}

def valid_rule(rule):
    return (isinstance(rule,dict) and isinstance(rule.get('name'),str)
            and type(rule.get('duration')) is int and 150<=rule['duration']<=3000
            and all(rule.get(k) in values for k,values in CHOICES.items()))

def conflicts(a,b):
    return ('Either' in (a['hand'],b['hand']) or a['hand']==b['hand']) and all(
        a[k]==b[k] for k in ('pose','trigger','direction'))

def load():
    from .app_storage import profile_get
    value=profile_get('gestures',{'disabled':[],'rules':[]})
    if not isinstance(value,dict):value={}
    disabled=value.get('disabled')
    rules=value.get('rules')
    return {'disabled':[k for k in DEFAULTS if k in disabled] if isinstance(disabled,list) else [],
            'rules':[r for r in rules if valid_rule(r)] if isinstance(rules,list) else []}
def save(data):
    from .app_storage import profile_set
    profile_set('gestures',data)
class GestureEditor(QWidget):
    def __init__(self,owner):
        super().__init__();self.owner=owner;self.data=load();layout=QVBoxLayout(self);layout.setContentsMargins(8,20,8,8);layout.setSpacing(18)
        note=QLabel('Varsayılanlar mevcut motoru kullanır. Düzenle, seçilen grubu yeni bir hareket–işlem eşlemesiyle değiştirir. Özel jest algılanırken mevcut jestler bekletilir. Esc ve çift yumruk durdurma korunur.');note.setWordWrap(True);layout.addWidget(note)
        self.items=QListWidget();layout.addWidget(self.items);row=QHBoxLayout();layout.addLayout(row)
        for title,callback in [('Yeni jest',lambda:self.edit(False)),('Düzenle',lambda:self.edit(True)),('Sil',self.remove),('Varsayılanlara dön',self.restore)]:
            button=QPushButton(title);button.clicked.connect(callback);row.addWidget(button)
        self.refresh()
    def refresh(self):
        self.items.clear();self.keys=[]
        for key,title in DEFAULTS.items():
            if key not in self.data['disabled']:self.items.addItem('Varsayılan: '+title);self.keys.append(key)
        for i,r in enumerate(self.data['rules']):self.items.addItem(r['name']);self.keys.append(i)
    def commit(self,candidate):
        try:save(candidate)
        except OSError as exc:QMessageBox.warning(self,'Kaydedilemedi',str(exc));return
        self.data=candidate
        if self.owner.worker:self.owner.worker.gesture_config=json.loads(json.dumps(self.data))
        self.refresh()
    def remove(self):
        row=self.items.currentRow()
        if row<0:return
        key=self.keys[row]
        candidate={k:list(v) for k,v in self.data.items()}
        if isinstance(key,str):candidate['disabled'].append(key)
        else:candidate['rules'].pop(key)
        self.commit(candidate)
    def restore(self):
        if QMessageBox.question(self,'Varsayılan set','Özel eşlemeler silinsin ve varsayılan set geri gelsin mi?')!=QMessageBox.Yes:return
        self.commit({'disabled':[],'rules':[]})
    def edit(self,existing):
        row=self.items.currentRow();key=self.keys[row] if existing and row>=0 else None
        old=self.data['rules'][key] if isinstance(key,int) else {}
        dialog=QDialog(self);dialog.setWindowTitle(tr('Hareket → işlem'));dialog.resize(520,540);form=QFormLayout(dialog);form.setContentsMargins(28,24,28,24);form.setVerticalSpacing(14);fields={}
        choices=CHOICES
        names={'hand':['Sağ el','Sol el','Herhangi bir el'],'pose':['Açık el','Yumruk','Kıskaç','Yalnız işaret','İşaret + orta'],'trigger':['Tutunca','Bırakınca'],'direction':['Yön yok','Sola','Sağa','Yukarı','Aşağı'],'action':list(ACTIONS.values())}
        labels={'hand':'El','pose':'Poz','trigger':'Tetikleme','direction':'Hareket yönü','action':'İşlem'}
        for field,values in choices.items():
            box=QComboBox()
            for value,title in zip(values,names[field]):box.addItem(title,value)
            box.setCurrentIndex(max(0,box.findData(old.get(field,values[0]))));form.addRow(labels[field],box);fields[field]=box
        duration=QSpinBox();duration.setRange(150,3000);duration.setSuffix(' ms');duration.setValue(old.get('duration',600));form.addRow('Minimum süre',duration)
        buttons=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel);buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);form.addRow(buttons)
        if dialog.exec()!=QDialog.Accepted:return
        rule={f:b.currentData() for f,b in fields.items()};rule['duration']=duration.value();rule['name']=' · '.join(b.currentText() for b in fields.values())
        if any(conflicts(r,rule) for i,r in enumerate(self.data['rules']) if i!=key):QMessageBox.warning(self,'Çakışan jest','Aynı hareket zaten kayıtlı. Mevcut eşlemeyi düzenleyin.');return
        candidate={k:list(v) for k,v in self.data.items()}
        if isinstance(key,str):candidate['disabled'].append(key)
        if isinstance(key,int):candidate['rules'][key]=rule
        else:candidate['rules'].append(rule)
        self.commit(candidate)
class RuleEngine:
    def __init__(self):self.states={};self.config=None
    def update(self,config,hands,profiles,now):
        if config is not self.config:self.states={};self.config=config
        consumed=False;actions=[]
        for i,r in sorted(enumerate(config['rules']),key=lambda item:item[1]['hand']=='Either'):
            for hand in ('Right','Left'):
                if r['hand'] not in (hand,'Either'):continue
                token=(i,hand);data=hands.get(hand);state=self.states.get(token)
                match=False
                if data:
                    fingers,thumb,ratio,point=data;pose=r['pose']
                    match={'open':all(fingers) and thumb,'fist':not any(fingers),'index':fingers[0] and not any(fingers[1:]),'two':all(fingers[:2]) and not any(fingers[2:]),'pinch':ratio<profiles[hand]['pinch_open' if state else 'pinch_close']}[pose]
                if match:
                    consumed=True
                    if state is None:state=self.states[token]=[now,point,False,False]
                    dx,dy=point[0]-state[1][0],point[1]-state[1][1]
                    direction=r['direction'];moved={'none':True,'left':dx<-.08,'right':dx>.08,'up':dy<-.08,'down':dy>.08}[direction]
                    state[3]=state[3] or moved
                    if now-state[0]>=r['duration']/1000 and state[3] and not state[2] and r['trigger']=='hold':actions.append(r['action']);state[2]=True
                elif state:
                    if data and now-state[0]>=r['duration']/1000 and state[3] and r['trigger']=='release':actions.append(r['action'])
                    self.states.pop(token,None)
        return consumed,actions[:1]
def execute(worker,action):
    if not worker.inputs.can_send():return
    if action=='keyboard':worker.inputs.perform(worker.toggle_keyboard.emit);return
    if action=='wheel':worker.wheel_serial+=1;return
    if action in ('left','right'):
        worker.inputs.click(right=action=='right')
        return
    keys={'play':[0xB3],'up':[0xAF],'down':[0xAE],'mute':[0xAD],'copy':[17,67],'paste':[17,86],'undo':[17,90],'desktop':[91,77],'next':[17,9],'previous':[17,16,9]}[action]
    worker.inputs.chord(keys)
