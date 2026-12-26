"""Read only a pinned lab EFI volume in memory. Never reads the active VM disk."""
import hashlib, pathlib, struct, plistlib, re
from datetime import datetime, timezone

path = pathlib.Path(r'D:\Reims-Lab\Backup\B0-20261226-0135\root\data\reims-ctl\vms\macos-tahoe\opencore.qcow2')
sha = lambda b: hashlib.sha256(b).hexdigest()
archive = 'N1' if globals().get('READ_N1') is True else globals().get('READ_ARCHIVE')
if archive is not None:
    expected, logical = {
        'N1': ('713b802e922b9575d06803e89d49108fe4cc85532423d843e2f61d8de6e537f6',
               '2340178dfdaba465ca7eef758aa156d1c22fb3209f8457c5d61fc51ae1b515d8'),
        'T3b': ('5716ffeb9d6b1e49dc36fb58643b3d90c9584c968cdf9a62b3fe34bfbd68d976',
                '6dc33047079983d3d76bf3e74934c506b930a72e4b7341874f9a54508df88f6f'),
        'N2G': ('29e76d817658024302b918a86ccd3fd5e182adc3be76998e95e42aacc3faf29e',
                '501287937b1437ece1a6a024484809c8b661294c55a44aaabccaafa25b642191'),
        'N5A': ('476046f21610d2aa0f54b7f9ba4445febd4b41a112b6748c63f517d61c6e5aea',
                '1813c52fafdb846062aba1a71ea847c2518b7f7796eb2d8688e54ce592a2d31b'),
        'N5B': ('2aef0ef515ce0022dcf5257dec7fe7bea02bf096ad2919b9173422f880a640f3',
                'b621c525fc59bb1e9493c6ff95a747dc58a446bd70eb96b1fee6087d16380102'),
        'N5C': ('fcd824d82db852374ab7182e4bd71fbbc2673bbbb41d4006c6d7fb1d0acef71b',
                'a69ab1fcf569a2cb85822c28cefd853f09cf49b4a4dba4322e21643dc7e9f51b'),
    }[archive]
    path=pathlib.Path('D:/Reims-Lab/P1a')/archive/f'OpenCore-{archive}.qcow2'
    if path.resolve(strict=True)!=path or path.stat().st_nlink!=1:raise ValueError('Archive alias')
else:
    expected='9fe6d908bac2dd7c874c27a9225d15a2d7335d87bebfd04d525faeab40fd38ff'
    logical='c76aeb1c55a7e851b1ca2ede95c9d65f2392c111ef6e638f0f1ea007d4b84abb'
b = path.read_bytes()
if sha(b)!=expected:raise ValueError('Unexpected image digest')
u = lambda i: struct.unpack_from('>Q', b, i)[0]
c = 1 << int.from_bytes(b[20:24], 'big')
mask = 0x00fffffffffffe00
raw = bytearray(u(24))
for j in range(len(raw)//c):
    i, k = divmod(j, c//8)
    l = u(u(40)+8*i) & mask
    if not l: continue
    v = u(l+k*8)
    off = v & mask
    if off and not v & 1: raw[j*c:(j+1)*c] = b[off:off+c]
if sha(raw) != logical:
    raise ValueError('Unexpected logical disk')
le = lambda i, n=4: int.from_bytes(raw[i:i+n], 'little')
part = le(le(512+72,8)*512+32,8)*512
if raw[part+82:part+90]!=b'FAT32   ': raise ValueError('Not FAT32')
bps, spc, reserved, copies = le(part+11,2),raw[part+13],le(part+14,2),raw[part+16]
fat = part+reserved*bps
fat_size = le(part+36)*bps
start = fat+fat_size*copies
cluster = bps*spc
count = (part+le(part+32)*bps-start)//cluster
next_id = lambda i: le(fat+4*i)&0xfffffff
if any(raw[fat:fat+fat_size]!=raw[fat+i*fat_size:fat+(i+1)*fat_size] for i in range(1,copies)):
    raise ValueError('FAT copies disagree')
print('FAT32 copies:',copies,'cluster bytes:',cluster,'free bytes:',sum(not next_id(i) for i in range(2,count+2))*cluster)

def chain(i):
    seen=set()
    while i<0xffffff8:
        if i in seen or not 2<=i<count+2: raise ValueError('Bad FAT chain')
        seen.add(i)
        pos=start+(i-2)*cluster
        yield raw[pos:pos+cluster]
        i=next_id(i)

def get(names):
    node=le(part+44)
    for name in names:
        directory=b''.join(chain(node))
        for i in range(0,len(directory),32):
            e=directory[i:i+32]
            if not e[0]: raise KeyError(name)
            if e[0]==229 or e[11]&8: continue
            if e[:11]!=name: continue
            node=struct.unpack_from('<H',e,20)[0]*65536+struct.unpack_from('<H',e,26)[0]
            size=struct.unpack_from('<I',e,28)[0]
            break
        else: raise KeyError(name)
    data=b''.join(chain(node))[:size]
    if len(data)!=size: raise ValueError('Truncated file')
    return data

ocdir=[b'EFI        ',b'OC         ']
pe=get(ocdir+[b'OPENCOREEFI'])
p=struct.unpack_from('<I',pe,60)[0]
if pe[p:p+4]!=b'PE\0\0': raise ValueError('Invalid PE')
print('OpenCore.efi bytes:',len(pe),'SHA256:',sha(pe))
print('PE timestamp (not a version):',datetime.fromtimestamp(struct.unpack_from('<I',pe,p+8)[0],timezone.utc))
print('version hints:',re.findall(rb'(?:REL|DBG)-[0-9X]{3}-[0-9Y]{4}-[0-9M]{2}-[0-9D]{2}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) [ 0-9][0-9] 20[0-9]{2}',pe)[:6])
config=get(ocdir+[b'CONFIG~1PLI'])
print('config.plist SHA256:',sha(config))
d=plistlib.loads(config)
for key in ['Vault','SecureBootModel','DmgLoading']:print(key,d['Misc']['Security'][key])
print('Enabled:',[i['BundlePath'] for i in d['Kernel']['Add'] if i['Enabled']])
