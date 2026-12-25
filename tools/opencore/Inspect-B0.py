"""Read only a pinned lab EFI volume in memory. Default is B0; replay also checks N1."""
import hashlib, pathlib, struct, plistlib, re
from datetime import datetime, timezone

path = pathlib.Path(r'D:\Reims-Lab\Backup\B0-20261226-0135\root\data\reims-ctl\vms\macos-tahoe\opencore.qcow2')
sha = lambda b: hashlib.sha256(b).hexdigest()
b = path.read_bytes()
if globals().get('READ_N1') is True:
    path=pathlib.Path('D:/Reims-Lab/P1a/N1/OpenCore-N1.qcow2')
    if path.resolve(strict=True)!=path or path.stat().st_nlink!=1:raise ValueError('N1 alias')
    b=path.read_bytes()
    expected='713b802e922b9575d06803e89d49108fe4cc85532423d843e2f61d8de6e537f6'
    logical='2340178dfdaba465ca7eef758aa156d1c22fb3209f8457c5d61fc51ae1b515d8'
else:
    expected='9fe6d908bac2dd7c874c27a9225d15a2d7335d87bebfd04d525faeab40fd38ff'
    logical='c76aeb1c55a7e851b1ca2ede95c9d65f2392c111ef6e638f0f1ea007d4b84abb'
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
