"""Construct an uninstalled candidate from pinned B0 or the verified T3b archive."""
from pathlib import Path
import struct, plistlib, runpy, zipfile, hashlib, sys, math, copy
duo_drivers={'N5A':'N2G','N5B':'N2H','N5C':'N2I'}
if len(sys.argv)!=2 or sys.argv[1] not in ('T2','N1','N2','N2A','N2B','N2C','N2D','N2E','N2F','N2G',*duo_drivers,'--replay-n1'): raise SystemExit('Unknown OpenCore trial')
replay=sys.argv[1]=='--replay-n1'
candidate='N1' if replay else sys.argv[1]
duo=candidate in duo_drivers
trial=duo_drivers.get(candidate,candidate)
wifi=trial.startswith('N')
w=Path('D:/Reims-Lab/P1a')/candidate/'work'
if not replay and (not w.is_dir() or w.resolve()!=w): raise RuntimeError('Unexpected work area')
if not __debug__: raise RuntimeError('Assertions required')
inspect=str(Path(__file__).with_name('Inspect-B0.py'))
x=runpy.run_path(inspect,init_globals={'READ_ARCHIVE':'T3b' if duo else None})
base_label='T3b' if duo else 'B0'
raw=x['raw'];le=x['le'];part=x['part'];n=x['count'];fat=x['fat'];fs=x['fat_size'];nxt=x['next_id'];start=x['start'];sha=x['sha']
assert x['cluster']==512 and x['copies']==2 and x['pe'] and sha(x['pe'])=='9ef21f9d846a992c030fa5858736a6d9efa70a3b4ad88b8d747338bb457b14d4'
if not replay:assert all(not (w/f).exists() and not (w/f).is_symlink() for f in [candidate+'.raw',candidate+'.plist',base_label+'.plist','ocvalidate.exe'])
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
    a=list(walk(i))
    offset=next(j for j in range(0,512,32) if raw[pos(a[-1])+j]==0)
    assert len(e)%32==0 and not any(raw[pos(a[-1])+offset:pos(a[-1])+512])
    # VFAT long-name records may continue in the next, nonadjacent cluster.
    room=512-offset
    if len(e)>room:
        assert duo and a==[2125] and room==64 and len(e)==96
        extra=alloc(1)[0]
        setfat(a[-1],extra)
        raw[pos(extra):pos(extra)+len(e)-room]=e[room:]
    begin=pos(a[-1])+offset
    raw[begin:begin+min(room,len(e))]=e[:room]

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
assert list(walk(2125))==[2125] and raw[pos(2125)+(448 if duo else 288)]==0
if duo:
    source=runpy.run_path(inspect,init_globals={'READ_ARCHIVE':'N2G'})
    bt=config['Kernel']['Add']; wl=source['d']['Kernel']['Add']
    assert bt[:-2]==wl[:-1] and [k['BundlePath'] for k in bt[-2:]]==['Lilu.kext','BlueToolFixup.kext']
    assert all(k['Enabled'] for k in bt[-2:])
    expected_config=copy.deepcopy(source['d'])
    expected_config['Kernel']['Add'][-1:-1]=bt[-2:]
    wifi_row=expected_config['Kernel']['Add'][-1]
    assert wifi_row['Comment']=='P1a N2G RTL8188EAirport 0.9.10 for 25G429'
    wifi_row['Comment']=wifi_row['Comment'].replace('N2G',trial)
    nv=expected_config['NVRAM']['Add']['7C436110-AB2A-4BBB-A880-FE41995C9F82']
    assert not {'bluetoothExternalDongleFailed','bluetoothInternalControllerInfo'} & nv.keys()
    nv.update(bluetoothExternalDongleFailed=bytes(1),bluetoothInternalControllerInfo=bytes(14))
    nv['boot-args']=nv['boot-args'].rstrip()+' -btlfxboardid'
    kexts=x['ocdir']+[b'KEXTS      ']
    def bt_files():
        for alias in (b'LILU~1  ',b'BLUETO~1'):
            root=kexts+[alias+b'KEX',b'CONTENTS   ']
            yield x['get'](root+[b'INFO~1  PLI'])
            yield x['get'](root+[b'MACOS      ',b'LILU       ' if alias.startswith(b'LILU') else alias+b'   '])
    originals=list(bt_files())
    old_entries=bytes(raw[pos(2125):pos(2125)+448])
packages=[
 ('Lilu','Lilu','53967d7dcfaab01023a33df2e969a89522f13d6654a6a56ac4711b62dabf3ab8','as.vit9696.Lilu','1.7.2'),
 ('BlueToolFixup','BrcmPatchRAM','e1c1c55347526d031a8ae2fdd1f52efa3019161e497fb38e1cfa809752f8af21','as.acidanthera.BlueToolFixup','2.7.2')]
if wifi:
    reviewed={'N1':'d8887da3616010809528c3bd3ae9062e7bb4686b0a42fad4dd6e3bf96166cb02',
              'N2':'62cc64850a5de8e18f11f72034e5c2589994beefaade235db6782d73966c2653',
              'N2A':'6f64c529df964b5ea105090d36f147a28c0d848af541e85bb2e7863ce06540d3',
              'N2B':'08257f2e7d3ca3e42de4e4b11b3a38edeff98fc75dea38ba8bf4bdddeb823cb2',
              'N2C':'94f831001203e4fcd79b7248fb043b3154e290a72b156e00a15cffc2d90a2b2d',
              'N2D':'39df6facd60b3bafc45581b423f45ea6e4db92dbfc94cbd22f50fdabb55e786a',
              'N2E':'a22ae04a577c123a38577418b01a8afa5ed2ee12b37fef97641b095fe194a425',
              'N2F':'8cca35f7b663273767d9892ae92daed3d8cd6120e7a6876a786092dac9456b70',
              'N2G':'97d59b0cc17ff5e8bcedad8f92979c4c3649ddefc1fb04f58d9a58d2d2c2fd6f',
              'N2H':'fb89b7960909caea4cf41073b684ac02f01d77203ce26576f9b16aa0f09b7970',
              'N2I':'5219b9fd59a81a39919eba1c42a58e4d60d41035a99900bd0ab806e5fff81bad'}
    packages=[('RTL8188EAirport',trial,reviewed[trial],'io.github.zekri.RTL8188EAirport','0.9.10')]
for idx,(name,assetname,digest,bid,version) in enumerate(packages):
    base=name+'.kext/Contents/'
    with asset(assetname,digest) as z:
        expected=[base+'Info.plist',base+'MacOS/'+name]
        if wifi:
            expected.append(base+'_CodeSignature/CodeResources')
            signature=z.read(expected[-1]);assert signature
        assert sorted(p for p in z.namelist() if p.startswith(base) and not p.endswith('/'))==sorted(expected)
        info=z.read(base+'Info.plist');binary=z.read(base+'MacOS/'+name)
    meta=plistlib.loads(info);assert meta['CFBundleIdentifier']==bid and meta['CFBundleExecutable']==name and meta['CFBundleVersion']==version
    if idx:assert 'as.vit9696.Lilu' in meta['OSBundleLibraries']
    k=folder(2125);ct=folder(k);mac=folder(ct)
    if wifi:
        assert meta['CFBundleGetInfoString']==f'P1a {trial} / RTL8188EAirport 0.9.10 / Tahoe 25G429 lab build'
        assert (b'RTL8188E-init\0' in binary)==(trial!='N1')
        assert (b'RTL8188E-iol\0' in binary)==(trial>='N2F')
        for method in (b'stopLinkUpdates',b'deferLinkUpdate'):
            assert (method in binary)==(trial in duo_drivers.values())
        for label in ('usb','first','blocked','reopen'):
            assert (('RTL8188E-tx-'+label+'\0').encode() in binary)==(trial=='N2I')
        for minimum,marker in [('N2A',b'fw-io'),('N2B',b'efuse-id'),('N2C',b'RTL8188E-fw-status'),('N2D',b'RTL8188E-fw-pages'),('N2E',b'fw-mcu-io')]:
            assert (marker+b'\0' in binary)==(trial>=minimum)
        assert set(meta['IOKitPersonalities'])=={'RTL8188EUSWrapper_Realtek','NetworkController'}
        match=meta['IOKitPersonalities']['RTL8188EUSWrapper_Realtek']
        assert [match[i] for i in ('idVendor','idProduct','bConfigurationValue','bInterfaceNumber','IOProviderClass','IOClass')]==[3034,33145,1,0,'IOUSBHostInterface','IOPCIEDeviceWrapper']
        sig=folder(ct)
        append(ct,entry('_CodeSignature',b'_CODES~1   ',sig))
        append(sig,entry('CodeResources',b'CODERE~1   ',store(signature),len(signature)))
    alias=b'RTL818~1' if wifi else [b'LILU~1  ',b'BLUETO~1'][idx]
    append(2125,entry(name+'.kext',alias+b'KEX',k))
    append(k,entry('Contents',b'CONTENTS   ',ct))
    append(ct,entry('Info.plist',b'INFO~1  PLI',store(info),len(info))+entry('MacOS',b'MACOS      ',mac))
    append(mac,entry(name,b'LILU       ' if name=='Lilu' else alias+b'   ',store(binary),len(binary)))
    added.append(dict(Arch='x86_64',BundlePath=name+'.kext',Comment=name+' '+version,Enabled=True,ExecutablePath='Contents/MacOS/'+name,MaxKernel='25.99.99',MinKernel='25.0.0',PlistPath='Contents/Info.plist'))
    if wifi:added[-1].update(MinKernel='25.6.0',MaxKernel='25.6.0',Comment=f'P1a {trial} RTL8188EAirport 0.9.10 for 25G429')
    print('added',name,version,len(binary))
config['Kernel']['Add']+=added
if duo:
    assert config==expected_config, 'Unexpected difference between T3b and N2G'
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
if wifi:
    bundle=x['ocdir']+[b'KEXTS      ',b'RTL818~1KEX',b'CONTENTS   ']
    assert x['get'](bundle+[b'INFO~1  PLI'])==info
    assert x['get'](bundle+[b'MACOS      ',b'RTL818~1   '])==binary
    assert x['get'](bundle+[b'_CODES~1   ',b'CODERE~1   '])==signature
    if duo:
        assert list(bt_files())==originals and raw[pos(2125):pos(2125)+448]==old_entries
        if trial=='N2G':
            for parts in ([b'INFO~1  PLI'],[b'MACOS      ',b'RTL818~1   '],[b'_CODES~1   ',b'CODERE~1   ']):
                assert source['get'](bundle+parts)==x['get'](bundle+parts)
        else:
            # The new payload was read back above against its pinned ZIP. Only
            # its trial label may differ in the original driver's metadata.
            original=plistlib.loads(source['get'](bundle+[b'INFO~1  PLI']))
            original['CFBundleGetInfoString']=original['CFBundleGetInfoString'].replace('N2G',trial)
            assert original==meta and source['get'](bundle+[b'MACOS      ',b'RTL818~1   '])!=binary
        directory=b''.join(x['chain'](2125))
        assert directory[448:544]==entry('RTL8188EAirport.kext',b'RTL818~1KEX',k) and not any(directory[544:])
        print(candidate, 'both BT bundles preserved; signed',trial,'payload and config union verified')
if replay:
    assert raw==ref['raw']
    print('PASS: B0 + verified N1 embedded bundle reproduce the complete N1 logical disk; no output files')
else:
    (w/(base_label+'.plist')).write_bytes(x['config']);(w/(candidate+'.plist')).write_bytes(new)
    (w/(candidate+'.raw')).write_bytes(raw)
print('new EFI logical SHA-256',sha(raw))
