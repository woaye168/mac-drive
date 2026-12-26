"""Cold P1a isolation. --stage makes N1 from T3b; --stage-n2 makes N2 from N1."""
import sys, subprocess, shutil, hashlib, os, json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

lab=Path('D:/Reims-Lab/P1a')
vm=lab/'root/data/reims-ctl/vms/macos-tahoe'
boot_trials={
    'N2A':'d0d40a0a796c8a6c3179824e8a8ce2386f0084e112e1816d88589b270e34be82',
    'N2B':'a998c63a339da7090bbb846f67c455c6106ad145ebf2eed294e12857f41e21ab',
    'N2C':'fafa2c6e2fad0ae4d575f16c3cac812f773212095267f5c1ed1bf1332ce6e057',
    'N2D':'1500e9f755c7505f54fbfb8cfc5559c53cbbb5d4812e95b0702506f69de47177',
    'N2E':'ba690ada573b1997f7f0f1b4a627e29dcc5f722822eed9eca8192f47ae37a9ae',
    'N2F':'2b4c2c2cb681164165cd98665f93ed1260df002c214488dfc8269ddae1fe2bc3',
    'N2G':'29e76d817658024302b918a86ccd3fd5e182adc3be76998e95e42aacc3faf29e',
    'N5A':'476046f21610d2aa0f54b7f9ba4445febd4b41a112b6748c63f517d61c6e5aea',
    'N5B':'2aef0ef515ce0022dcf5257dec7fe7bea02bf096ad2919b9173422f880a640f3',
    'N5C':'fcd824d82db852374ab7182e4bd71fbbc2673bbbb41d4006c6d7fb1d0acef71b',
}
mode=sys.argv[1] if len(sys.argv)==2 else ''
variant=next((k for k in boot_trials if mode in ('--switch-'+k.lower(),'--verify-'+k.lower())),None)
trial='N2' if variant or mode in ('--stage-n2','--verify-n2') else 'N1'
base=lab/trial; saved=base/'before'; stage=base/'staging'
q=lab/'root/runtimes/b179047/qemu/bin/qemu-img.exe'
image=base/f'OpenCore-{trial}.qcow2'
files=('disk.qcow2','OVMF_VARS.fd','opencore.qcow2')
original='5716ffeb9d6b1e49dc36fb58643b3d90c9584c968cdf9a62b3fe34bfbd68d976'
target='713b802e922b9575d06803e89d49108fe4cc85532423d843e2f61d8de6e537f6'
if trial=='N2':
    original,target=target,'d514d3ded85bffa97a65b86a6422a36bb60134e823074a5ffa16d0a0d45fc389'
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

def firmware_boot(name,previous,switch):
    # Only the independent boot disk changes. Leave N2/before and the active OS/vars alone.
    firmware_trial=boot_trials[name]
    folder=lab/name; candidate=folder/f'OpenCore-{name}.qcow2'; active=vm/files[2]
    prior=folder/'previous.qcow2'; pending=folder/'pending.qcow2'
    check(digest(candidate)==firmware_trial and not os.path.lexists(pending),'Candidate changed or incomplete switch')
    if name.startswith('N5'):
        snapshot=lab/'N5A/before'; index=snapshot/'checksums.json'
        check(digest(index)=='6b5d268aecfbb25fdd7cb02d54a76db303c419b2b7d013432b228a6d7d351cce','N2G recovery manifest changed')
        frozen=json.loads(index.read_bytes())
        check(set(frozen)==set(files) and frozen['opencore.qcow2']==boot_trials['N2G'],'Wrong N2G set')
        for n in files:
            check(digest(snapshot/n)==frozen[n] and not (snapshot/n).samefile(vm/n),'N2G recovery changed or aliased')
            if switch and name=='N5A':check(digest(vm/n)==frozen[n],'Live trial diverged from N2G checkpoint')
        check((vm/'OVMF_VARS.fd').stat().st_size==540672,'Unexpected firmware variables size')
        idle()
    if switch:
        check(not os.path.lexists(prior) and digest(active)==previous,'Already switched or wrong source')
        for p in (active,vm/files[0],candidate):validate(p)
        with candidate.open('rb') as f,pending.open('xb') as out:
            shutil.copyfileobj(f,out);out.flush();os.fsync(out.fileno())
        check(digest(pending)==firmware_trial and digest(active)==previous,'Boot copy failed')
        idle()
        check(prior.resolve()==prior and not os.path.lexists(prior) and active.resolve(strict=True)==active,'Unexpected boot paths')
        active.rename(prior)
        # Windows rename never replaces a destination. On interruption leave both files for inspection.
        check(pending.resolve(strict=True)==pending and active.resolve()==active and not os.path.lexists(active),'Occupied path')
        pending.rename(active)
    check(digest(prior)==previous and digest(active)==firmware_trial,'Boot pair changed')
    validate(active);idle()

def main():
    check(os.name=='nt' and (variant or mode in ('--stage','--verify','--stage-n2','--verify-n2')),'Unknown operation')
    idle();plain(q);check(digest(vm/'vm.toml')==config and digest(image)==target,'Config or candidate changed')
    if trial=='N2':
        check(digest(lab/'N1/before/checksums.json')=='f43b09c408c73ad25b16acc5ccb9c14df2e2848fd414b703535f96848e147cc8','N1 recovery manifest changed')
        check(digest(lab/'N1/OpenCore-N1.qcow2')==original and not os.path.lexists(lab/'N1/staging'),'N1 candidate or stage changed')
    if variant or mode in ('--verify','--verify-n2'):
        check(not os.path.lexists(stage),'Incomplete isolation')
        if trial=='N2':check(digest(saved/'checksums.json')=='c9fdbd97acc80dd55c3e4473f7a7abfa4b7bcf73066b4f432f580d5615004722','N2 recovery manifest changed')
        plain(saved/'checksums.json');m=json.loads((saved/'checksums.json').read_bytes())
        previous=target
        if variant:
            check(not any(os.path.lexists(lab/k/'pending.qcow2') for k in boot_trials),'Interrupted switch')
            for name,sha in boot_trials.items():
                if name==variant:break
                check(digest(lab/name/'previous.qcow2')==previous and digest(lab/name/f'OpenCore-{name}.qcow2')==sha,'Previous boot chain changed')
                previous=sha
        expected=boot_trials[variant] if variant and mode.startswith('--verify-') else previous
        check(set(m)==set(files) and m['opencore.qcow2']==original and digest(vm/'opencore.qcow2')==expected,'Unexpected manifest or image')
        for n in files:
            plain(vm/n)
            check(digest(saved/n)==m[n] and not (saved/n).samefile(vm/n),'Recovery copy changed')
        if variant:firmware_boot(variant,previous,mode.startswith('--switch-'))
        print('Cold rollback set verified');return
    check(not os.path.lexists(saved) and not os.path.lexists(stage) and digest(vm/'opencore.qcow2')==original,'Not a fresh trial or wrong source')
    check(shutil.disk_usage(base).free>sum((vm/n).stat().st_size for n in files)+32*1024**3,'Headroom insufficient')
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
    check(stage.resolve(strict=True)==Path('D:/Reims-Lab/P1a')/trial/'staging' and not any(stage.iterdir()),'Stage not empty')
    stage.rmdir();print(trial,'ready, originals parked, no automatic start')

if __name__=='__main__':main()
