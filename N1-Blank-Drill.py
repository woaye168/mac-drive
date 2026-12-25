"""Synthetic-only N1 offline isolation drill. No VM paths or caller-supplied filenames."""
import hashlib, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

lab = Path('D:/Reims-Lab/P1a')
parent = lab/'tmp'
q = lab/'root/runtimes/b179047/qemu/bin/qemu-img.exe'
if not __debug__ or len(sys.argv)!=1 or os.name!='nt': raise RuntimeError('Windows lab-only drill; no arguments')
for path in (parent,q):
    assert path.resolve(strict=True)==path and all(not a.is_symlink() and not a.is_junction() for a in (path,*path.parents))
work=Path(tempfile.mkdtemp(prefix='n1-blank-',dir=parent))
allowed={'disk.qcow2','stage.qcow2','saved.qcow2','after.qcow2','readback.raw','vars.fd','saved.fd','after.fd'}

def guard():
    assert work.parent==parent and work.name.startswith('n1-blank-') and work.resolve(strict=True)==work
    assert not work.is_symlink() and not work.is_junction()
    for p in work.iterdir():
        assert p.name in allowed and p.is_file() and not p.is_symlink() and p.resolve(strict=True)==p and p.stat().st_nlink==1

def run(*args):
    guard();subprocess.run([q,*args],cwd=work,check=True)

def rename(a,b):
    guard();src=work/a;dst=work/b
    assert a in allowed and b in allowed and src.resolve(strict=True)==src and not os.path.lexists(dst) and dst.resolve()==dst
    src.rename(dst)

def verify(name):
    guard();run('check','-q','-f','qcow2',name)
    data=json.loads(subprocess.check_output([q,'info','--output=json','--backing-chain','-f','qcow2',name],cwd=work))
    assert len(data)==1 and data[0]['virtual-size']==16*1024**2 and not data[0].get('backing-filename')

def marker(byte):
    run('bench','-q','-w','--pattern',str(byte),'-c','1','-d','1','-s','4096','-o','1048576','-f','qcow2','disk.qcow2')

def digest(name):return hashlib.sha256((work/name).read_bytes()).digest()
try:
    guard();run('create','-q','-f','qcow2','disk.qcow2','16M');marker(90);verify('disk.qcow2')
    (work/'vars.fd').write_bytes(bytes([3])*8192)
    before=(digest('disk.qcow2'),digest('vars.fd'))
    shutil.copyfile(work/'disk.qcow2',work/'stage.qcow2');verify('stage.qcow2')
    assert not os.path.samefile(work/'disk.qcow2',work/'stage.qcow2') and digest('stage.qcow2')==before[0]
    run('compare','-q','-f','qcow2','-F','qcow2','disk.qcow2','stage.qcow2')
    rename('disk.qcow2','saved.qcow2');rename('stage.qcow2','disk.qcow2');rename('vars.fd','saved.fd')
    shutil.copyfile(work/'saved.fd',work/'vars.fd');guard()
    assert not os.path.samefile(work/'vars.fd',work/'saved.fd')
    marker(165);(work/'vars.fd').write_bytes(bytes([7])*8192);verify('disk.qcow2');verify('saved.qcow2')
    assert (digest('saved.qcow2'),digest('saved.fd'))==before
    assert digest('disk.qcow2')!=before[0] and digest('vars.fd')!=before[1]
    run('convert','-f','qcow2','-O','raw','disk.qcow2','readback.raw')
    with (work/'readback.raw').open('rb') as h:
        h.seek(1048576-1);assert h.read(4098)==b'\0'+bytes([165])*4096+b'\0'
    print('PASS: independent QCOW2 and mock variables, changed sector read back, saved originals unchanged')
    rename('disk.qcow2','after.qcow2');rename('vars.fd','after.fd')
    rename('saved.qcow2','disk.qcow2');rename('saved.fd','vars.fd');verify('disk.qcow2')
    assert (digest('disk.qcow2'),digest('vars.fd'))==before
    print('PASS: original paths and hashes restored, no backing chain')
finally:
    guard();shutil.rmtree(work);assert not work.exists();print('Synthetic directory removed')
