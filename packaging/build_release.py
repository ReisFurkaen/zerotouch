"""Build the standalone application and then the per-user Inno installer."""
import ast,hashlib,importlib.metadata as md,json,os,re,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
output=ROOT/'build'/'pyinstaller'
output.mkdir(parents=True,exist_ok=True)
config=ast.parse((ROOT/'zerotouch/release_config.py').read_text(encoding='utf-8-sig'))
key=next(n.value.value for n in config.body if isinstance(n,ast.Assign) and n.targets[0].id=='ED25519_PUBLIC_KEY_HEX')
if not re.fullmatch('[0-9a-fA-F]{64}',key):raise SystemExit('Release requires a real Ed25519 public key.')
for path in ('LICENSE','NOTICE','models/hand_landmarker.task','zerotouch.ico','zerotouch/en.json',
             'zerotouch/assets/doomsday-mask.png','zerotouch/assets/doomsday-cowl.png'):
    if not (ROOT/path).is_file():raise SystemExit('Missing resource: '+path)
for p in (ROOT/'zerotouch').rglob('*.py'):ast.parse(p.read_text(encoding='utf-8-sig'),filename=str(p))
# Gather actual installed-package license notices; no source profiles/settings included.
notices=ROOT/'build'/'THIRD_PARTY_NOTICES';notices.mkdir(parents=True,exist_ok=True)
manifest=[]
for dist in md.distributions():
    name=dist.metadata.get('Name','unknown');version=dist.version
    manifest.append({'name':name,'version':version,'license':dist.metadata.get('License-Expression') or dist.metadata.get('License',''),'homepage':dist.metadata.get('Home-page','')})
    for f in dist.files or []:
        if any(term in f.name.lower() for term in ('license','copying','notice')) and not str(f).endswith(('.py','.pyc','.pyd')):
            src=Path(dist.locate_file(f))
            if src.is_file():
                target=notices/re.sub('[^a-zA-Z0-9_.-]','_',name)/Path(str(f).replace('..','_'))
                target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,target)
python_license=Path(sys.base_prefix)/'LICENSE.txt'
if python_license.exists():shutil.copy2(python_license,notices/'PYTHON-LICENSE.txt')
(notices/'components.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
(notices/'MODEL.txt').write_text('MediaPipe HandLandmarker model\nhttps://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker\nPackaged file SHA256: '+hashlib.sha256((ROOT/'models/hand_landmarker.task').read_bytes()).hexdigest()+'\n',encoding='utf-8')
args=[sys.executable,'-m','PyInstaller','--noconfirm','--onedir','--windowed',
      '--name','ZeroTouch','--icon',str(ROOT / 'zerotouch.ico'),'--contents-directory','.',
      '--specpath',str(output),'--workpath',str(output/'work'),'--distpath',str(output/'dist'),
      '--collect-all','mediapipe','--hidden-import','win32timezone','--noupx']
for source,target in [('LICENSE','.'),('NOTICE','.'),('zerotouch.ico','.'),
                      ('models/hand_landmarker.task','models'),('zerotouch/en.json','zerotouch'),
                      ('zerotouch/assets','zerotouch/assets'),(notices,'THIRD_PARTY_NOTICES')]:
    args.extend(['--add-data',f'{ROOT/source}{os.pathsep}{target}'])
subprocess.run([*args,str(ROOT/'main.py')],check=True)
dist=output/'dist'/'ZeroTouch'
if not (dist/'ZeroTouch.exe').exists():raise SystemExit('Standalone executable was not generated.')
for forbidden in ('license.dat','settings.json','profiles.json','first_run.flag','kamera_profili.json','kamera_profili.json.backup','goz_profili.json','gesture_mappings.json'):
    if list(dist.rglob(forbidden)):raise SystemExit('Personal data unexpectedly present in distribution: '+forbidden)
iscc=next((p for p in (Path(os.environ.get('ProgramFiles','C:/Program Files'))/'Inno Setup 7/ISCC.exe',Path(os.environ.get('ProgramFiles(x86)','C:/Program Files (x86)'))/'Inno Setup 7/ISCC.exe') if p.exists()),None)
if not iscc:raise SystemExit('Inno Setup 7 ISCC.exe was not found.')
subprocess.run([str(iscc),f'/DDistDir={dist}',str(ROOT/'installer.iss')],check=True)
installer=ROOT/'release/ZeroTouch_Setup.exe'
(ROOT/'release/SHA256SUMS.txt').write_text(hashlib.sha256(installer.read_bytes()).hexdigest()+'  '+installer.name+'\n',encoding='ascii')
print('Release ready:',installer)
