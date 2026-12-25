"""Construct only a new lab candidate from the exact B0 logical image. Never installs it."""
from pathlib import Path
import struct, plistlib, runpy, zipfile, hashlib, sys, math, copy
if sys.argv[1:] not in (['T2'], ['N1'],['--replay-n1']): raise SystemExit('Usage: Build-OpenCore.py T2|N1|--replay-n1 (W1 retired)')
replay=sys.argv[1]=='--replay-n1'
trial='N1' if replay else sys.argv[1]
w=Path('D:/Reims-Lab/P1a')/trial/'work'
if not replay and (not w.is_dir() or w.resolve()!=w): raise RuntimeError('Unexpected work area')
if not __debug__: raise RuntimeError('Assertions required')
x=runpy.run_path(str(Path(__file__).with_name('Inspect-B0.py')))
raw=x['raw'];le=x['le'];part=x['part'];n=x['count'];fat=x['fat'];fs=x['fat_size'];nxt=x['next_id'];start=x['start'];sha=x['sha']
assert x['cluster']==512 and x['copies']==2 and x['pe'] and sha(x['pe'])=='9ef21f9d846a992c030fa5858736a6d9efa70a3b4ad88b8d747338bb457b14d4'
if not replay:assert all(not (w/f).exists() for f in [trial+'.raw',trial+'.plist','B0.plist','ocvalidate.exe'])
def pos(i):
    assert 2<=i<n+2
    return start+(i-2)*512
def walk(i):
    seen=set()
    while i<0xffffff8:
        assert i not in seen and 2<=i<n+2
        seen.add(i);yield i;i=nxt(i)
def setfat(i,v):
    for j in range(2):struct.pack_into('<I',raw,fat+fs*j+4*i,v)
free=[i for i in range(2,n+2) if nxt(i)==0]
assert len(free)==le(part+512+488) and free[0]>10314
used=0
def alloc(k):
    global used
    a=free[used:used+k];assert len(a)==k;used+=k
    for i,j in zip(a,a[1:]+[0xfffffff]):
        assert nxt(i)==0;setfat(i,j);raw[pos(i):pos(i)+512]=bytes(512)
    return a
def store(data,old=None):
    a=list(walk(old)) if old else []
    num=math.ceil(len(data)/512);assert num>=len(a)
    if num>len(a):
        extra=alloc(num-len(a))
        if a:setfat(a[-1],extra[0])
        a+=extra
    for j,i in enumerate(a):raw[pos(i):pos(i)+512]=data[j*512:j*512+512].ljust(512,b'\0')
    return a[0]
def short(alias,cl,size=0,folder=True):
    assert len(alias)==11
    e=bytearray(32);e[:11]=alias;e[11]=16 if folder else 32
    for off in [16,18,24]:struct.pack_into('<H',e,off,0x21)
    struct.pack_into('<H',e,20,cl>>16);struct.pack_into('<HI',e,26,cl&65535,size)
    return e
def entry(name,alias,cl,size=0):
    ck=0
    for ch in alias:ck=(((ck&1)<<7)+(ck>>1)+ch)&255
    codes=[ord(ch) for ch in name]
    if len(codes)%13:codes+=[0]+[65535]*(12-len(codes)%13)
    entries=bytearray();k=len(codes)//13
    for j in range(k,0,-1):
        a=struct.pack('<13H',*codes[13*(j-1):13*j]);entries+=bytes([j|(64 if j==k else 0)])+a[:10]+bytes([15,0,ck])+a[10:22]+bytes(2)+a[22:]
    return entries+short(alias,cl,size,not size)
def folder(parent):
    i=alloc(1)[0];raw[pos(i):pos(i)+64]=short(b'.          ',i)+short(b'..         ',parent);return i
def append(i,e):
    a=list(walk(i));off=next((pos(k)+j for k in a for j in range(0,512,32) if raw[pos(k)+j]==0),None)
    assert off is not None and off+len(e)<=pos(a[-1])+512 and not any(raw[off:off+len(e)])
    raw[off:off+len(e)]=e

def asset(name,expected):
    if replay:
        import io
        assert name=='N1'
        base=ref['ocdir']+[b'KEXTS      ',b'RTL818~1KEX',b'CONTENTS   ']
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w') as out:
            for filename,parts in [('Info.plist',[b'INFO~1  PLI']),('MacOS/RTL8188EAirport',[b'MACOS      ',b'RTL818~1   ']),('_CodeSignature/CodeResources',[b'_CODES~1   ',b'CODERE~1   '])]:
                out.writestr('RTL8188EAirport.kext/Contents/'+filename,ref['get'](base+parts))
        return zipfile.ZipFile(buf)
    src=w/(name+'.zip');assert sha(src.read_bytes())==expected
    return zipfile.ZipFile(src)
if replay:
    ref=runpy.run_path(str(Path(__file__).with_name('Inspect-B0.py')),init_globals={'READ_N1':True})
else:
    with asset('OpenCore','2011e8b7216ecb2645d97ea710df965947edd406846e92050b9bc4190be6d27b') as z:
        assert z.read('X64/EFI/OC/OpenCore.efi')==x['pe']
        (w/'ocvalidate.exe').write_bytes(z.read('Utilities/ocvalidate/ocvalidate.exe'))
config=copy.deepcopy(x['d']);added=[]
assert list(walk(2125))==[2125] and raw[pos(2125)+288]==0
packages=[
 ('Lilu','Lilu','53967d7dcfaab01023a33df2e969a89522f13d6654a6a56ac4711b62dabf3ab8','as.vit9696.Lilu','1.7.2'),
 ('BlueToolFixup','BrcmPatchRAM','e1c1c55347526d031a8ae2fdd1f52efa3019161e497fb38e1cfa809752f8af21','as.acidanthera.BlueToolFixup','2.7.2')]
if trial=='N1':
    packages=[('RTL8188EAirport','N1','d8887da3616010809528c3bd3ae9062e7bb4686b0a42fad4dd6e3bf96166cb02','io.github.zekri.RTL8188EAirport','0.9.10')]
for idx,(name,assetname,digest,bid,version) in enumerate(packages):
    base=name+'.kext/Contents/'
    with asset(assetname,digest) as z:
        expected=[base+'Info.plist',base+'MacOS/'+name]
        if trial=='N1':
            expected.append(base+'_CodeSignature/CodeResources')
            signature=z.read(expected[-1]);assert signature
        assert sorted(p for p in z.namelist() if p.startswith(base) and not p.endswith('/'))==sorted(expected)
        info=z.read(base+'Info.plist');binary=z.read(base+'MacOS/'+name)
    meta=plistlib.loads(info);assert meta['CFBundleIdentifier']==bid and meta['CFBundleExecutable']==name and meta['CFBundleVersion']==version
    if idx:assert 'as.vit9696.Lilu' in meta['OSBundleLibraries']
    k=folder(2125);ct=folder(k);mac=folder(ct)
    if trial=='N1':
        assert set(meta['IOKitPersonalities'])=={'RTL8188EUSWrapper_Realtek','NetworkController'}
        match=meta['IOKitPersonalities']['RTL8188EUSWrapper_Realtek']
        assert [match[i] for i in ('idVendor','idProduct','bConfigurationValue','bInterfaceNumber','IOProviderClass','IOClass')]==[3034,33145,1,0,'IOUSBHostInterface','IOPCIEDeviceWrapper']
        sig=folder(ct)
        append(ct,entry('_CodeSignature',b'_CODES~1   ',sig))
        append(sig,entry('CodeResources',b'CODERE~1   ',store(signature),len(signature)))
    alias=b'RTL818~1' if trial=='N1' else [b'LILU~1  ',b'BLUETO~1'][idx]
    append(2125,entry(name+'.kext',alias+b'KEX',k))
    append(k,entry('Contents',b'CONTENTS   ',ct))
    append(ct,entry('Info.plist',b'INFO~1  PLI',store(info),len(info))+entry('MacOS',b'MACOS      ',mac))
    append(mac,entry(name,b'LILU       ' if name=='Lilu' else alias+b'   ',store(binary),len(binary)))
    added.append(dict(Arch='x86_64',BundlePath=name+'.kext',Comment=name+' '+version,Enabled=True,ExecutablePath='Contents/MacOS/'+name,MaxKernel='25.99.99',MinKernel='25.0.0',PlistPath='Contents/Info.plist'))
    if trial=='N1':added[-1].update(MinKernel='25.6.0',MaxKernel='25.6.0',Comment='P1a N1 RTL8188EAirport 0.9.10 for 25G429')
    print('added',name,version,len(binary))
config['Kernel']['Add']+=added
new=plistlib.dumps(config,sort_keys=False);assert plistlib.loads(new)==config
cfg=next(pos(i)+j for i in walk(55) for j in range(0,512,32) if raw[pos(i)+j:pos(i)+j+11]==b'CONFIG~1PLI')
assert le(cfg+26,2)==2085 and le(cfg+28)==len(x['config'])
store(new,2085);struct.pack_into('<I',raw,cfg+28,len(new))
for s in (1,7):
    o=part+512*s;assert le(o)==0x41615252 and le(o+484)==0x61417272
    struct.pack_into('<II',raw,o+488,len(free)-used,free[used])
assert raw[fat:fat+fs]==raw[fat+fs:fat+2*fs]
assert x['get'](x['ocdir']+[b'CONFIG~1PLI'])==new
assert x['get'](x['ocdir']+[b'OPENCOREEFI'])==x['pe']
if replay:
    assert raw==ref['raw']
    print('PASS: B0 + verified N1 embedded bundle reproduce the complete N1 logical disk; no output files')
else:
    (w/'B0.plist').write_bytes(x['config']);(w/(trial+'.plist')).write_bytes(new)
    (w/(trial+'.raw')).write_bytes(raw)
print('new EFI logical SHA-256',sha(raw))
