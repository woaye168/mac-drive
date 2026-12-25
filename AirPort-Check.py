"""Read-only link preflight for the pinned AirPortRTW USB release. No kext installation."""
import hashlib, io, json, mmap, plistlib, struct, sys, urllib.request, zipfile


def commands(buf, offset):
    if buf[offset:offset+8] != bytes.fromhex('cffaedfe07000001'):
        raise ValueError('Expected x86_64 Mach-O')
    count, size = struct.unpack_from('<II',buf,offset+16)
    pos=offset+32
    end=pos+size
    if end>len(buf): raise ValueError('Truncated load commands')
    for _ in range(count):
        cmd,n=struct.unpack_from('<II',buf,pos)
        if n<8 or pos+n>end: raise ValueError('Invalid command')
        yield cmd,pos,n
        pos+=n
    if pos!=end: raise ValueError('Load command size mismatch')


def symbols(buf,offset,imports):
    pos,=[p for c,p,_ in commands(buf,offset) if c==2]
    tab,num,st,sz=struct.unpack_from('<IIII',buf,pos+8)
    if tab+num*16>len(buf) or st+sz>len(buf): raise ValueError('Bad symbol table')
    for i in range(num):
        idx,kind=struct.unpack_from('<IB',buf,tab+i*16)
        if kind&0xe0 or not kind&1 or ((kind&14)==0)!=imports: continue
        if idx>=sz: raise ValueError('Bad string offset')
        stop=buf.find(b'\0',st+idx,st+sz)
        if stop<0: raise ValueError('Missing terminator')
        yield buf[st+idx:stop].decode('ascii')


def release(modern=False):
    url='https://github.com/kodeaqua/AirPort-RTW-USB/releases/download/v1.0.0/AirPortRTW-USB-v1.0.0.zip'
    digest='6f0594ffecda669da1d644ca44743f6d8451ed3022ae07d42c399ebdcdded710'
    bundle='AirPortRTW'
    if modern:
        url='https://github.com/zexry619/RTL8188EAirport/releases/download/v0.9.10/RTL8188EAirport.kext.zip'
        digest='566f3186a9582eed0deb25ad048d7e2afb08e588f17c88389b7466142fab6428'
        bundle='RTL8188EAirport'
    with urllib.request.urlopen(url,timeout=20) as f: data=f.read()
    if hashlib.sha256(data).hexdigest()!=digest: raise ValueError('Unverified release')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        path,=[p for p in z.namelist() if p.endswith(bundle+'.kext/Contents/Info.plist')]
        meta=plistlib.loads(z.read(path))
        if not any(v.get('idVendor')==3034 and v.get('idProduct')==33145 and v.get('IOProviderClass')=='IOUSBHostInterface' for v in meta['IOKitPersonalities'].values()): raise ValueError('No matching USB personality')
        deps=meta['OSBundleLibraries']
        binary=z.read(path[:-10]+'MacOS/'+meta['CFBundleExecutable'])
    required=set(symbols(binary,0,True))
    print(json.dumps({'bundle':bundle,'legacy':deps.get('com.apple.iokit.IO80211FamilyLegacy'),'imports':sorted(required)}))


def compare(report):
    required=set(report['imports'])
    libraries={}
    with open('/System/Library/KernelCollections/BootKernelExtensions.kc','rb') as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as buf:
        for cmd,pos,size in commands(buf,0):
            if cmd!=0x80000035: continue
            name=buf[pos+32:pos+size].split(b'\0')[0].decode('ascii')
            if name not in ('com.apple.iokit.IO80211Family','com.apple.iokit.IOSkywalkFamily'): continue
            off=struct.unpack_from('<Q',buf,pos+16)[0]
            libraries[name]=set(symbols(buf,off,False))
    if len(libraries)!=2 or not required: raise ValueError('Incomplete comparison')
    defined=set.union(*libraries.values())
    print(report['bundle'],'declared legacy dependency:',report['legacy'],'total imported names:',len(required))
    for term in ['IO80211','IOSkywalk']:
        names={n for n in required if term in n}
        missing=sorted(names-defined)
        print(term,'required:',len(names),'matched:',len(names&defined),'not in these two tables:',len(missing))
        for n in missing[:6]:print(n[:140])
    unmatched={n for n in required-defined if 'IO80211' in n or 'IOSkywalk' in n}
    print('Unique unmatched wireless names:',len(unmatched))
    all_missing=required-defined
    for collection in ('Boot','System'):
        with open('/System/Library/KernelCollections/'+collection+'KernelExtensions.kc','rb') as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as buf:
            matches=set()
            for cmd,pos,size in commands(buf,0):
                if cmd!=0x80000035: continue
                off=struct.unpack_from('<Q',buf,pos+16)[0]
                if not any(c==2 for c,_,_ in commands(buf,off)): continue
                matches.update(all_missing.intersection(symbols(buf,off,False)))
            all_missing-=matches
            matches &= unmatched
            print(collection,'additional matching names:',len(matches))
            unmatched-=matches
    print('Remaining unmatched:',len(unmatched))
    print('All unmatched including non-WiFi:',len(all_missing))
    for n in sorted(all_missing)[:12]:print(n[:130])
    print('Names only; not a load, ABI or security compatibility guarantee.')
    return all_missing


if __name__=='__main__' and sys.argv[1:]==['release']: release()
if __name__=='__main__' and sys.argv[1:]==['modern']: release(True)
