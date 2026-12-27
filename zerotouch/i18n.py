"""Offline presentation translation. Language changes apply on restart."""
import json,re
from pathlib import Path
from .app_storage import Settings as QSettings
LANGUAGE=QSettings('ZeroTouch','Preferences').value('language','tr')
CATALOG=json.loads(Path(__file__).with_name('en.json').read_text(encoding='utf-8'))
PATTERN=re.compile('|'.join((r'(?<!\w)'+re.escape(k)+r'(?!\w)' if k.isalpha() else re.escape(k)) for k in sorted(CATALOG,key=len,reverse=True)))
def tr(value):
    if LANGUAGE!='en' or not isinstance(value,str):return value
    if value in CATALOG:return CATALOG[value]
    return PATTERN.sub(lambda match:CATALOG[match.group()],value)
