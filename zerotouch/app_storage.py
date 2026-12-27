"""Per-user atomic storage; no writable files beside the installed executable."""
import base64,json,os,tempfile,threading
from pathlib import Path
from PySide6.QtCore import QByteArray,QPoint,QSettings as LegacySettings
DATA_DIR=Path(os.environ.get('LOCALAPPDATA',Path.home()/'AppData'/'Local'))/'ZeroTouch'
SETTINGS=DATA_DIR/'settings.json'
PROFILES=DATA_DIR/'profiles.json'
FIRST_RUN=DATA_DIR/'first_run.flag'
_LOCK=threading.RLock()
def read_json(path,default):
    try:
        value=json.loads(Path(path).read_text(encoding='utf-8-sig'))
        return default if isinstance(default,dict) and not isinstance(value,dict) else value
    except (OSError,ValueError):return default

def atomic_bytes(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=path.name+'.',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def write_json(path,data):atomic_bytes(path,json.dumps(data,ensure_ascii=False,indent=2).encode('utf-8'))
def encode(value):
    if isinstance(value,QByteArray):return {'$bytes':base64.b64encode(bytes(value)).decode('ascii')}
    if isinstance(value,QPoint):return {'$point':[value.x(),value.y()]}
    return value

def decode(value):
    if isinstance(value,dict) and '$bytes' in value:return QByteArray(base64.b64decode(value['$bytes']))
    if isinstance(value,dict) and '$point' in value:return QPoint(*value['$point'])
    return value
class Settings:
    def __init__(self,organization='ZeroTouch',section='Application'):
        self.section=section;self.legacy=LegacySettings(organization,section)
    def value(self,key,default=None,type=None):
        with _LOCK:
            data=read_json(SETTINGS,{})
            section=data.get(self.section)
            try:
                value=decode(section[key]) if isinstance(section,dict) and key in section else self.legacy.value(key,default)
            except (ValueError,TypeError,OverflowError):
                return default
            if isinstance(default,str) and not isinstance(value,str):return default
        if type is bool:return value.lower()=='true' if isinstance(value,str) else bool(value)
        if type is not None:
            try:return type(value)
            except (ValueError,TypeError,OverflowError):return default
        return value
    def setValue(self,key,value):
        with _LOCK:
            data=read_json(SETTINGS,{})
            # Migrate this legacy section once, without deleting registry values.
            if not isinstance(data.get(self.section),dict):data[self.section]={k:encode(self.legacy.value(k)) for k in self.legacy.allKeys()}
            data[self.section][key]=encode(value);write_json(SETTINGS,data)
def profile_get(key,default):
    with _LOCK:
        value=read_json(PROFILES,{}).get(key,default)
    if key!='applications':return value
    if not isinstance(value,dict):return {}
    return {name:dict(sensitivity=item['sensitivity'],fatigue=item.get('fatigue') is True)
            for name,item in value.items() if name and isinstance(item,dict)
            and type(item.get('sensitivity')) is int and 100<=item['sensitivity']<=400}
def profile_set(key,value,*,backup_if=None):
    with _LOCK:
        data=read_json(PROFILES,{})
        if backup_if and backup_if(data.get(key)):
            data[key+'_backup']=data[key]
        data[key]=value
        write_json(PROFILES,data)

def resources():return Path(__file__).resolve().parent.parent

def migrate_source_profiles():
    if PROFILES.exists():return
    base=Path(__file__).parent
    candidates={'hands':base/'mfy'/'kamera_profili.json','hands_backup':base/'mfy'/'kamera_profili.json.backup','gestures':base/'gesture_mappings.json','gaze':base/'mfy'/'goz_profili.json'}
    values={k:read_json(p,None) for k,p in candidates.items() if p.exists()}
    if values:write_json(PROFILES,values)
