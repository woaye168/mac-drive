"""Read-only checkout checks: no subprocess, network, VM access or driver execution."""
import ast, json, re, sys
from pathlib import Path

root=Path(__file__).resolve().parents[1]
def read(path):return (root/path).read_text(encoding='utf-8')
def require(ok,why):
    if not ok:raise ValueError(why)

driver=Path('drivers/rtl8188eu-airport')
for file in ('AGENTS.md','HANDOVER.md','README.md','tools/lab/LabGuest.ps1','tools/lab/LabStatus.ps1','tools/lab/GuestIdentity.ps1','tools/lab/Start-Lab.ps1','tools/lab/LabPause.py','tools/guest/Tahoe-Check.sh','tools/opencore/Inspect-B0.py','tools/isolation/N1-Isolate.py','plugins/tahoe-duo/package/plugin.json','docs/decisions.md','docs/operations.md','docs/architecture.md','docs/recovery.md'):
    require((root/file).is_file(),file)
md=[root/n for n in ('AGENTS.md','HANDOVER.md','README.md')]
for folder in ('docs','drivers','plugins','tools','tests','manifests'):
    md.extend((root/folder).rglob('*.md'))
for doc in md:
    for dest in re.findall(r'\]\(([^)]+)\)',doc.read_text(encoding='utf-8')):
        if dest.startswith(('https://','http://','#')):continue
        p=(doc.parent/dest.split('#')[0]).resolve()
        require(p.is_relative_to(root) and p.exists(),f'{doc.name}: {dest}')
scripts=[p for d in ('tools','drivers','tests') for p in (root/d).rglob('*.py')]
for p in scripts:ast.parse(read(p),str(p))
units=[read(driver/n) for n in ('checks/imports.py','checks/layout.py','build.py')]
compile('\n'.join(units),'guest-stream','exec')
lock=json.loads(read(driver/'upstream.lock.json'))
for key in ('driver','sdk'):
    for field in ('repo','commit','sha256'):
        require(lock[key][field].lower() in units[2].lower(),f'lock mismatch: {key}/{field}')
require(read(driver/'patches/n1.patch').count('--- a/')==4,'patch count')
meta=json.loads(read('manifests/artifacts.json'));builder=read('tools/opencore/Build-OpenCore.py')
for digest in [lock['opencore']['sha256']]+[v for k,v in meta.items() if k.endswith('ZipSHA256')]:require(digest in builder,'builder mismatch')
for record in meta['files']:
    if record['path'].endswith('.qcow2'):
        for file in ('tools/lab/Start-Lab.ps1','tools/isolation/N1-Isolate.py'):
            require(record['sha256'] in read(file).lower(),f'hash mismatch: {file}')
for record in meta['offlineCandidates']:
    digest=record['sha256']
    require(digest in read('tools/opencore/Inspect-B0.py'),'offline candidate not pinned for inspection')
    require(all(item['sha256']!=digest for item in meta['files']),'candidate also listed as active asset')
    for file in ('tools/lab/Start-Lab.ps1','tools/isolation/N1-Isolate.py'):
        require(digest not in read(file).lower(),f'offline-only candidate enabled: {file}')
require('..\\guest\\Tahoe-Check.sh' in read('tools/lab/LabGuest.ps1'),'guest path')
require('..\\guest\\airport_chain.py' in read('tools/lab/LabGuest.ps1') and (root/'tools/guest/airport_chain.py').is_file(),'native chain reporter')
require(json.loads(read('plugins/tahoe-duo/package/plugin.json'))['id']=='local.tahoe-duo','plugin ID')
print(f'PASS: {len(md)} active docs, {len(scripts)} Python files, combined guest syntax, pinned inputs and lab references')
