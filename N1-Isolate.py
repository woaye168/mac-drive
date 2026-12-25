"""One shot N1 isolation for P1a, not a VM launcher. Only --stage changes files."""
import sys, subprocess, shutil, hashlib, os, json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

lab=Path('D:/Reims-Lab/P1a')
vm=lab/'root/data/reims-ctl/vms/macos-tahoe'
n1=lab/'N1'; saved=n1/'before'; stage=n1/'staging'
q=lab/'root/runtimes/b179047/qemu/bin/qemu-img.exe'
image=n1/'OpenCore-N1.qcow2'
files=('disk.qcow2','OVMF_VARS.fd','opencore.qcow2')
original='5716ffeb9d6b1e49dc36fb58643b3d90c9584c968cdf9a62b3fe34bfbd68d976'
target='713b802e922b9575d06803e89d49108fe4cc85532423d843e2f61d8de6e537f6'
config='439dd5e75bc207055d8ff0377e12813a0516aed6b1098c4dcccd0b3021c487ce'

def check(test,msg):
    if not test:raise RuntimeError(msg)

def plain(p):
    check(p.resolve(strict=True)==p and p.is_file() and p.stat().st_nlink==1 and all(not d.is_symlink() and not d.is_junction() for d in p.parents),'Unsafe alias: '+str(p))

def idle():
    subprocess.run(['pwsh.exe','-NoProfile','-NonInteractive','-Command','if(Get-Process *reims*,*qemu* -ErrorAction Ignore){exit 1};exit 0'],check=True)
    check(not any(os.path.lexists(vm/n) for n in ('qemu.pid','qmp.sock')),'Socket/PID not released')

def digest(p):
    plain(p)
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def validate(p):
    plain(p)
    info=json.loads(subprocess.check_output([q,'info','--output=json','-f','qcow2',p]))
    check(not (info.get('backing-filename') or info.get('snapshots') or info.get('format-specific',{}).get('data',{}).get('data-file')),'Unexpected chain or storage')
    subprocess.run([q,'check','-q','-f','qcow2',p],check=True)

def copy_file(src,dst):
    plain(src);check(dst.parent==stage and dst.name in files and dst.resolve()==dst,'Stage target')
    with src.open('rb') as f,dst.open('xb') as g:
        shutil.copyfileobj(f,g,8*1024**2);g.flush();os.fsync(g.fileno())
    plain(dst);check(not src.samefile(dst),'Alias')

def move(src,dst):
    check(src.name==dst.name and src.name in files and (src.parent,dst.parent) in ((vm,saved),(stage,vm),(saved,vm),(vm,stage)),'Unexpected move')
    plain(src);check(dst.parent.resolve(strict=True)==dst.parent and dst.resolve()==dst and not os.path.lexists(dst),'Occupied or aliased destination')
    src.rename(dst)

def main():
    check(os.name=='nt' and sys.argv[1:] in (['--stage'],['--verify']),'Use --stage once or --verify while offline')
    idle();plain(q);check(digest(vm/'vm.toml')==config and digest(image)==target,'Config or candidate changed')
    if sys.argv[1:]==['--verify']:
        plain(saved/'checksums.json');m=json.loads((saved/'checksums.json').read_bytes())
        check(set(m)==set(files) and m['opencore.qcow2']==original and digest(vm/'opencore.qcow2')==target,'Unexpected manifest or image')
        for n in files:
            check(digest(saved/n)==m[n] and not (saved/n).samefile(vm/n),'Recovery copy changed')
        print('Cold rollback set verified');return
    check(not os.path.lexists(saved) and not os.path.lexists(stage) and digest(vm/'opencore.qcow2')==original,'Not fresh T3b')
    check(shutil.disk_usage(n1).free>sum((vm/n).stat().st_size for n in files)+32*1024**3,'Headroom insufficient')
    for p in (vm/files[0],vm/files[2],image):validate(p)
    plain(vm/files[1]);check((vm/files[1]).stat().st_size==540672,'Unexpected variables size')
    initial={n:(vm/n).stat() for n in files};stage.mkdir();saved.mkdir();m={}
    for n in files:
        idle();src=vm/n;dst=stage/n;candidate=image if n==files[2] else src
        copy_file(candidate,dst)
        with ThreadPoolExecutor(max_workers=2) as pool:
            one,two=pool.map(digest,[src,dst])
        check(two==(target if n==files[2] else one),'File verification failed');m[n]=one
        if n.endswith('.qcow2'):
            validate(dst);subprocess.run([q,'compare','-q','-f','qcow2','-F','qcow2',candidate,dst],check=True)
        print('Verified separate file',n,dst.stat().st_size,flush=True)
    with (saved/'checksums.json').open('x') as f:json.dump(m,f);f.flush();os.fsync(f.fileno())
    idle();check(digest(vm/'vm.toml')==config and m[files[2]]==original,'Source changed')
    for n in files:
        a,b=initial[n],(vm/n).stat();check((a.st_ino,a.st_size,a.st_mtime_ns)==(b.st_ino,b.st_size,b.st_mtime_ns),'VM modified')
    actions=[]
    try:
        for n in files:
            for a,b in [(vm/n,saved/n),(stage/n,vm/n)]:move(a,b);actions.append((a,b))
        for n in files:
            plain(saved/n);plain(vm/n);check((saved/n).stat().st_ino==initial[n].st_ino and not (saved/n).samefile(vm/n),'File identity')
        check(digest(vm/files[2])==target and digest(vm/files[1])==m[files[1]],'Wrong trial state')
        validate(vm/files[0]);validate(vm/files[2]);idle()
    except Exception:
        idle()
        for a,b in reversed(actions):move(b,a)
        raise
    check(stage.resolve(strict=True)==Path('D:/Reims-Lab/P1a/N1/staging') and not any(stage.iterdir()),'Stage not empty')
    stage.rmdir();print('N1 ready, originals parked, no automatic start')

if __name__=='__main__':main()
