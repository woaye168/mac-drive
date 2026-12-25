"""Offline ABI check for published Apple networking base classes on P1a, not a loader."""
import re

def wifi_base_methods():
    wanted=('IO80211InfraInterface','IO80211SkywalkInterface','IO80211Controller','IO80211InfraProtocol','IOEthernetInterface','IOService')
    tables={}; names={}; segments=[]
    with open('/System/Library/KernelCollections/BootKernelExtensions.kc','rb') as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as buf:
        for cmd,pos,size in commands(buf,0):
            if cmd==0x19:
                vm,_,fileoff,filesize=struct.unpack_from('<QQQQ',buf,pos+24)
                if filesize:segments.append((vm,fileoff,filesize))
            if cmd!=0x80000035:continue
            ident=buf[pos+32:pos+size].split(b'\0')[0]
            if ident not in (b'com.apple.iokit.IO80211Family',b'com.apple.iokit.IOSkywalkFamily',b'com.apple.kernel',b'com.apple.iokit.IONetworkingFamily'):continue
            off=struct.unpack_from('<Q',buf,pos+16)[0]
            for c,p,_ in commands(buf,off):
                if c!=2:continue
                tab,num,st,sz=struct.unpack_from('<IIII',buf,p+8)
                for i in range(num):
                    idx,kind,_,_,value=struct.unpack_from('<IBBHQ',buf,tab+16*i)
                    if kind&0xe0 or kind&14!=14 or idx>=sz:continue
                    n=buf[st+idx:buf.find(b'\0',st+idx,st+sz)].decode('ascii','replace')
                    if n.startswith('__ZTV'):
                        for base in wanted:
                            if n=='__ZTV'+str(len(base))+base: tables[base]=(value,ident)
                    if n.startswith('__ZN') or n=='___cxa_pure_virtual':names.setdefault(value,set()).add(n)
        if len(tables)!=len(wanted):raise ValueError('Missing ABI tables: '+str(set(wanted)-set(tables)))
        start=min(v for v,_,_ in segments)
        result={}
        for base,(v,ident) in tables.items():
            off,=[p+v-a for a,p,s in segments if a<=v<a+s]
            if buf[off:off+16]!=bytes(16):raise ValueError('Unexpected table header')
            methods={}
            for slot in range(2,1600):
                x=struct.unpack_from('<Q',buf,off+slot*8)[0]
                if x==0:break
                target=x if ident==b'com.apple.kernel' else start+(x&0x3fffffff)
                methods[slot]=names.get(target,set())
            print(base,'table entries',len(methods),'named',sum(bool(n) for n in methods.values()))
            result[base]=methods
        return result

def check_overrides(dumps):
    parents={'AirportItlwm':'IO80211Controller','AirportItlwmSkywalkInterface':'IO80211InfraProtocol',
             'AirportItlwmEthernetInterface':'IOEthernetInterface','IOPCIEDeviceWrapper':'IOService'}
    tables={}
    for dump in dumps:
        for block in re.split(r"(?m)^Vtable for '",dump)[1:]:
            key=block.split("'",1)[0]
            if key not in parents and key not in parents.values():continue
            rows={int(i):s for i,s in re.findall(r'^\s*(\d+) \| (.+)$',block.split('\n\n',1)[0],re.M) if int(i)>=2 and not s.startswith('vcall_offset')}
            if key in tables and rows!=tables[key]:
                delta=[(i,tables[key].get(i),rows.get(i)) for i in sorted(tables[key].keys()|rows.keys()) if tables[key].get(i)!=rows.get(i)]
                print('inconsistent entries',len(delta),delta[:3]);raise ValueError('Inconsistent layouts: '+key)
            tables[key]=rows
    for child,parent in parents.items():
        if child not in tables or parent not in tables:raise ValueError('Missing table: '+child+' or '+parent)
        base=tables[parent];sub=tables[child];matched=0;pure=[];unknown=[];lifecycle=[];mismatch=[]
        if not base.keys()<=sub.keys():raise ValueError('Truncated child: '+child)
        for i,s in base.items():
            if s==sub[i]:continue
            if '::~' in s and '::~' in sub[i]:lifecycle.append(i);continue
            name=re.search(r'::([A-Za-z_][A-Za-z_0-9]*)\(',s)
            if not name or not re.search(r'::'+re.escape(name[1])+r'\(',sub[i]):mismatch.append((i,s,sub[i]));continue
            name=name[1];actual=apple.get(parent,{}).get(i,set())
            if ' [pure]' in s and '___cxa_pure_virtual' in actual:pure.append(i)
            elif any(str(len(name))+name in a for a in actual):matched+=1
            else:unknown.append((i,name,'pure' if '[pure]' in s else 'named'))
        print('overrides',child,'matched',matched,'pure',len(pure),'destructors',len(lifecycle),'unknown',len(unknown),unknown[:6],'mismatch',len(mismatch),mismatch[:2])
        if mismatch or unknown or len(lifecycle)!=2:raise ValueError('Unexpected child override: '+child)

def compare_layouts(dumps):
    seen=set()
    for dump in dumps:
        for block in re.split(r"(?m)^Vtable for '",dump)[1:]:
            base=block.split("'",1)[0]
            if base not in apple or base in seen:continue
            seen.add(base);matched=0;skipped=0;diff=[];slots=0;reserved=[];unpaired=[]
            for line in block.split('\n\n',1)[0].splitlines():
                m=re.match(r'^\s*(\d+) \| (.*)',line)
                if not m or int(m[1])<2:continue
                slot=int(m[1])
                if m[2]=='vcall_offset (0)' and slot==len(apple[base])+2:continue
                slots+=1
                if slot not in apple[base]:unpaired.append((slot,m[2][:85]))
                n=re.search(r'::(~?[A-Za-z_][A-Za-z_0-9]*)\(',m[2]);actual=apple[base].get(slot)
                if not actual or not n or n[1].startswith('~') or 'pure' in m[2]:skipped+=1;continue
                name=n[1]
                if any(str(len(name))+name in a for a in actual):matched+=1
                elif name.startswith(('_abi_', '_RESERVED')):reserved.append(slot)
                else: diff.append((slot,name))
            print('method-name check',block.splitlines()[0],'clang',slots,'local',len(apple[base]),'match',matched,'skip',skipped,'reserved',len(reserved),'different',len(diff),diff[:8],'unpaired',unpaired[:3])
            if diff or unpaired or slots!=len(apple[base]):raise ValueError('Review class layout: '+base)
    print('classes without clang dump:',sorted(set(apple)-seen))
    if set(apple)!=seen:raise ValueError('Incomplete class comparison')
    check_overrides(dumps)

if __name__=='__main__':
    apple=wifi_base_methods()
    for slot,methods in apple['IO80211InfraInterface'].items():
        for name in methods:
            if 'setLinkState' in name or 'createLinkQualityMonitor' in name:print('local slot',slot,name)
