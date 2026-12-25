"""T1 lab-only -S toggle. No write unless explicitly armed and all Reims processes offline."""
from pathlib import Path
import sys, json, tomllib, hashlib, os, subprocess

root = Path('D:/Reims-Lab/P1a/root')
vm = root/'data/reims-ctl/vms/macos-tahoe'
config = vm/'vm.toml'
saved = root.parent/'t1-original.toml'
original_hash = '439dd5e75bc207055d8ff0377e12813a0516aed6b1098c4dcccd0b3021c487ce'

def check(condition, error):
    if not condition: raise RuntimeError(error)

def plain(p):
    check(p.resolve(strict=True)==p and p.is_file() and p.stat().st_nlink==1, 'Unexpected file alias: '+p.name)

def validate(data):
    check(hashlib.sha256(data).hexdigest()==original_hash, 'Unreviewed VM config; do not arm')
    before=tomllib.loads(data.decode())
    check(before['name']=='macos-tahoe' and before['disk']=='disk.qcow2' and before['network']['enabled'], 'Unexpected VM or network')
    check(data.count(b'extra_args = [')==1 and b'D:/Data/' not in data and b'-S"' not in data, 'Unexpected options')
    candidate=data.replace(b'extra_args = [', b'extra_args = ["-S",',1)
    after=tomllib.loads(candidate.decode())
    check(after['extra_args'].pop(0)=='-S' and before==after,'Changes outside pause flag')
    return candidate

def offline():
    cmd='if(Get-Process *qemu*,*reims* -ErrorAction Ignore){exit 1};exit 0'
    result=subprocess.run(['pwsh.exe','-NoProfile','-NonInteractive','-Command',cmd],check=False)
    check(result.returncode==0 and not any((vm/name).exists() for name in ['qmp.sock','qemu.pid']), 'Live instance or stale PID/socket; no changes')

def replace(data, expected):
    temp=config.with_name('vm.toml.t1-new')
    with temp.open('xb') as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    try:
        offline(); plain(config)
        check(config.read_bytes()==expected,'Unexpected concurrent config update')
        os.replace(temp,config)
        check(config.read_bytes()==data,'Verification failed')
    finally:
        if temp.exists() and temp.resolve()==temp and temp.read_bytes()==data:temp.unlink()

mode=sys.argv[1:] or ['check']
check(mode in (['check'],['arm'],['restore']), 'Usage: check | arm | restore')
plain(config)
reg=root/'config/reims-ctl/vms.toml';plain(reg)
entries=tomllib.loads(reg.read_text(encoding='utf8'))['vm']
check(len(entries)==1 and Path(entries[0]['dir'])==vm, 'Wrong registry')
app=root/'reims-go.json';plain(app)
check(Path(json.loads(app.read_bytes())['data_root'])==root,'Wrong data root')
for n in ['disk.qcow2','opencore.qcow2','OVMF_CODE.fd','OVMF_VARS.fd']:plain(vm/n)
current=config.read_bytes()
if saved.exists():plain(saved)
base=saved.read_bytes() if saved.exists() else current
armed=validate(base)
check(current in (base,armed),'Config changed; preserve both for review')
if mode==['check']:
    print('In-memory TOML diff verified: -S only; current state:', 'armed' if current==armed else 'normal')
elif mode==['arm']:
    offline();check(current==base and not saved.exists(),'Existing rollback state')
    with saved.open('xb') as f:
        f.write(base); f.flush(); os.fsync(f.fileno())
    check(saved.read_bytes()==base,'Rollback copy mismatch')
    replace(armed,base);print('Lab pause flag armed. No start performed.')
else:
    offline();check(saved.exists() and saved.read_bytes()==base, 'No valid rollback copy')
    if current==armed:replace(base,armed)
    check(config.read_bytes()==base and saved.resolve()==saved,'Restore not verified')
    saved.unlink();print('Lab config restored byte for byte.')
