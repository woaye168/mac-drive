"""Compare the N1 transformations with a reviewed patch; never compile or install."""
import difflib, hashlib, io, json, runpy, sys, tempfile, urllib.request, zipfile
from pathlib import Path

root=Path(__file__).resolve().parents[1]
lock=json.loads((root/'upstream.lock.json').read_text(encoding='utf-8'))['driver']
ref=root/'patches/n1.patch'
if not __debug__ or sys.argv[1:] not in ([],['--initial']): raise SystemExit('Use normal Python without optimization; no argument for verification')
with urllib.request.urlopen('https://codeload.github.com/'+lock['repo']+'/zip/'+lock['commit'],timeout=30) as resp:
    data=resp.read()
if hashlib.sha256(data).hexdigest()!=lock['sha256']:raise ValueError('Refuse unexpected source')
files=['src/airport/'+n+'.cpp' for n in ('AirportItlwm','WCL','AirportItlwmSkywalkInterface')]+['src/driver/kmod_info.c','upstream/itlwm/itlwm/hal_iwm/if_iwmreg.h']
with zipfile.ZipFile(io.BytesIO(data)) as z, tempfile.TemporaryDirectory(prefix='n1-source-') as tmp:
    w=Path(tmp);old={};prefix=lock['repo'].split('/')[-1]+'-'+lock['commit']+'/'
    for name in files:
        p=w/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(prefix+name));old[name]=p.read_text(encoding='utf-8')
    runpy.run_path(str(root/'build.py'))['adapt'](w,True)
    diff=''.join(line for name in files for line in difflib.unified_diff(old[name].splitlines(True),(w/name).read_text(encoding='utf-8').splitlines(True),'a/'+name,'b/'+name,n=2))
    if diff.count('--- a/')!=4:raise ValueError('N1 expected exactly four source edits')
    if sys.argv[1:]==['--initial']:
        ref.parent.mkdir(exist_ok=True)
        with ref.open('x',encoding='utf-8',newline='\n') as f:f.write(diff)
    if ref.read_text(encoding='utf-8')!=diff:raise ValueError('Patch drift')
    print('PASS: pinned source -> four exact diffs; no binary generated')
