"""Use Invoke-Build.ps1. Adaptation is also usable offline without running the guest build."""
from pathlib import Path
import tempfile, subprocess, shutil, os, re


def fetch_source(base, repo, rev, expected, folders):
    url='https://codeload.github.com/'+repo+'/zip/'+rev
    data=subprocess.check_output(['/usr/bin/curl','-q','-fsS','--max-time','35',url])
    if hashlib.sha256(data).hexdigest().upper()!=expected: raise ValueError('Source changed: '+repo)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for e in z.infolist():
            if e.is_dir(): continue
            rel=e.filename.split('/',1)[1]
            if not rel.startswith(folders): continue
            dst=base/rel
            if '..' in Path(rel).parts or not dst.resolve().is_relative_to(base) or (e.external_attr>>16)&0o170000==0o120000:raise ValueError(rel)
            dst.parent.mkdir(parents=True,exist_ok=True)
            with dst.open('xb') as out:out.write(z.read(e))


def package_n1(w,objs,run):
    import base64
    name='RTL8188EAirport';bid='io.github.zekri.'+name
    root=w/(name+'.kext');contents=root/'Contents';(contents/'MacOS').mkdir(parents=True)
    meta=plistlib.loads((w/'src/airport/Info.plist').read_bytes())
    assert meta['CFBundleIdentifier']==bid and meta['CFBundleExecutable']==name and meta['CFBundleVersion']=='0.9.10'
    assert 'com.apple.iokit.IO80211Family' in meta['OSBundleLibraries'] and not any('Legacy' in k for k in meta['OSBundleLibraries'])
    pers=meta['IOKitPersonalities']; keep=('NetworkController','RTL8188EUSWrapper_Realtek')
    meta['IOKitPersonalities']={k:pers[k] for k in keep}
    assert pers[keep[0]]['IOProviderClass']=='IOPCIEDeviceWrapper' and pers[keep[0]]['IOClass']=='AirportItlwm'
    assert [pers[keep[1]][k] for k in ('IOClass','IOProviderClass','idVendor','idProduct','bConfigurationValue','bInterfaceNumber')]==['IOPCIEDeviceWrapper','IOUSBHostInterface',3034,33145,1,0]
    assert all(pers[k]['CFBundleIdentifier']==bid for k in keep)
    meta['CFBundleGetInfoString']='P1a N1 / RTL8188EAirport 0.9.10 / Tahoe 25G429 lab build'
    info=contents/'Info.plist';info.write_bytes(plistlib.dumps(meta,sort_keys=False));run(['/usr/bin/plutil','-lint',str(info)])
    exported=sorted(set(re.findall(r'(?m)^[a-fA-F0-9]+ T (_\S+)$',run(['/usr/bin/nm','-g']+objs))))
    assert exported; (w/'exports').write_text('\n'.join(exported)+'\n')
    binary=contents/'MacOS'/name
    run(['/usr/bin/ld','-kext','-arch','x86_64','-undefined','dynamic_lookup','-exported_symbols_list','exports','-L','Library/x86_64','-lkmod','-o',str(binary)]+objs)
    run(['/usr/bin/codesign','--sign','-',str(root)])
    run(['/usr/bin/codesign','--verify','--strict','--deep',str(root)])
    data=binary.read_bytes();assert struct.unpack_from('<I',data,12)[0]==11 and b'_kmod_info\0' in data and bid.encode()+b'\0' in data
    assert any(c==0x1d for c,_,_ in commands(data,0))
    required=set(symbols(data,0,True));assert required and not compare({'bundle':name+' N1 final','legacy':None,'imports':sorted(required)})
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for f in (info,binary,contents/'_CodeSignature/CodeResources'):
            assert f.is_file() and f.resolve()==f;z.write(f,f.relative_to(w))
    print('N1 SHA256',hashlib.sha256(buf.getvalue()).hexdigest())
    print('N1 ZIP',base64.b64encode(buf.getvalue()).decode('ascii'))

def adapt(w,package):
    # Tahoe call shape also used by WTLWireless and real88. Not a runtime guarantee.
    p=w/'src/airport/AirportItlwm.cpp'; text=p.read_text(encoding='utf-8')
    call='that->fNetIf->setLinkState((IO80211LinkState)(uint64_t)arg0, 0, false, 0);'
    assert text.count(call)==1
    p.write_text(text.replace(call,'\n#if __IO80211_TARGET == __MAC_26_0\n    '+call[:-2]+', 0);\n#else\n    '+call+'\n#endif'),encoding='utf-8')
    # The copied WCL.cpp lives one level higher than in itlwm. Do not pick the Intel class definitions.
    for unit in ('WCL.cpp','AirportItlwmSkywalkInterface.cpp'):
        p=w/'src/airport'/unit; text=p.read_text(encoding='utf-8')
        old='../AirportItlwmV2.hpp' if unit=='WCL.cpp' else 'AirportItlwmV2.hpp'
        assert text.count('"'+old+'"')==1
        text=text.replace('"'+old+'"','"AirportItlwm.hpp"')
        if unit=='WCL.cpp':
            assert text.count('"../AirportItlwmSkywalkInterface.hpp"')==1
            text=text.replace('"../AirportItlwmSkywalkInterface.hpp"','"AirportItlwmSkywalkInterface.hpp"')
        # Preserve the previous signal conversion without pulling in Intel controller definitions.
        defs=(w/'upstream/itlwm/itlwm/hal_iwm/if_iwmreg.h').read_text(encoding='utf-8')
        assert re.search(r'^#define IWM_MIN_DBM\s+-100\s*$',defs,re.M)
        assert text.count('IWM_MIN_DBM')==(2 if unit=='WCL.cpp' else 3)
        p.write_text(text.replace('IWM_MIN_DBM','(-100)'),encoding='utf-8')
    if package:
        p=w/'src/driver/kmod_info.c';text=p.read_text(encoding='utf-8');assert text.count('"0.9.1"')==1
        p.write_text(text.replace('"0.9.1"','"0.9.10"'),encoding='utf-8')

def trial(w):
    assert 'compare_layouts' in globals() and subprocess.check_output(['/usr/bin/sw_vers','-buildVersion']).strip()==b'25G429'
    fetch_source(w,'zexry619/RTL8188EAirport','1a6941d73d6a2fb36ef92d1141bd7eadeecab823','D1B590528764D5836C8AE8AD6B6EA66424CDDC34499B4CDE35043D4FC7CFC3CA',('src/','upstream/itlwm/','scripts/build-m4.sh'))
    fetch_source(w,'acidanthera/MacKernelSDK','3f750085caa17ec3a7880f11c11bf4f48cd6a164','F028466E8A18CAE2E95724152F915A44AFC6352A8A80AE3D85567C55B6C1D60D',('Headers/','Library/x86_64/libkmod.a'))
    adapt(w,sys.argv[1:]==['--n1'])
    script=(w/'scripts/build-m4.sh').read_text(encoding='utf-8')
    up='upstream/itlwm'
    def group(name):
        text=script.split('\n'+name+'=(\n',1)[1].split('\n)',1)[0]
        return [p.strip('"').replace('$UP',up).replace('$SRC','src').replace('firmware_rtl8188euufw','firmware_rtl8188eufw') for p in text.split() if not p.endswith('_placeholder')]
    front=group('FRONTEND');driver=group('DRIVER')
    files=front+driver+group('SUPPORT')+group('CRYPTO_EXTRA')+[up+'/itl80211/openbsd/net80211/'+s for s in group('NET80211')]+[up+'/itl80211/openbsd/crypto/'+s for s in group('CRYPTO')]
    for s in files:
        if not re.fullmatch(r'(src|upstream)/[a-zA-Z0-9_./-]+',s) or '..' in s or not (w/s).is_file(): raise ValueError('Missing or unexpected source: '+s)
    inc=['Headers','src/urtwn','src/usb','src/driver','src/airport']+[up+'/'+s for s in ['include','include/Airport','include/HAL','AirportItlwm','AirportItlwm/WCL','itlwm','itlwm/hal_iwm','itlwm/hal_iwx','itlwm/hal_iwn','itl80211','itl80211/linux','itl80211/openbsd','itl80211/openbsd/net80211']]
    flags=['-arch','x86_64','-mkernel','-fno-common','-O2','-fno-modules','-Wno-deprecated-declarations','-Wno-macro-redefined','-DKERNEL=1','-DKERNEL_PRIVATE=1','-DAIRPORT_WCL','-D__IO80211_TARGET=__MAC_26_0','-DIO80211FAMILY_V2','-D__PRIVATE_SPI__','-DAIRPORT','-DIEEE80211_STA_ONLY','-DITLWM_VERSION="0.9.10"','-DGIT_COMMIT="1a6941d"']+['-I'+s for s in inc]
    def run(cmd):
        r=subprocess.run(cmd,cwd=w,env={'PATH':'/usr/bin:/bin','TMPDIR':str(w),'LC_ALL':'C'},capture_output=True,text=True,timeout=60)
        if r.returncode:
            lines=r.stderr.splitlines();print('\n'.join([line for line in lines if 'error:' in line][:18] or lines[-24:]));raise RuntimeError('Build failed: '+str(cmd[-3:]))
        return r.stdout
    objs=[];dumps=[]
    for idx,s in enumerate(files):
        c=s in driver and s.endswith('.c');obj=str(idx)+'.o'
        lang=['-x','c','-std=gnu11'] if c else ['-x','c++','-std=gnu++14','-fno-rtti','-fno-exceptions','-nostdinc++']
        inspect=s in front
        opts=['-Xclang','-fdump-vtable-layouts','-Xclang','-fdump-record-layouts'] if inspect else []
        dump=run(['/usr/bin/clang']+lang+flags+opts+['-MMD','-MF',obj+'.d','-c',s,'-o',obj]);objs.append(obj)
        deps=(w/(obj+'.d')).read_text(encoding='utf-8')
        if re.search(r'upstream/itlwm/AirportItlwm/(?:WCL/\.\./)?AirportItlwm(?:V2|SkywalkInterface|EthernetInterface)?\.hpp',deps):
            raise ValueError('Mixed frontend definitions: '+s)
        if inspect:dumps.append(dump)
        if s.endswith('/AirportItlwmSkywalkInterface.cpp'):
            for block in dump.split('*** Dumping AST Record Layout'):
                match=re.match(r'\s*0 \| class (IO80211InfraInterface|IO80211SkywalkInterface|AirportItlwmSkywalkInterface)\s*\n',block)
                if match:print(match[1],re.search(r'\[sizeof=(\d+)',block)[1],'bytes')
    if 'compare_layouts' in globals():compare_layouts(dumps)
    print('compiled units:',len(objs))
    if sys.argv[1:]==['--n1']:
        assert len(objs)==68
        return package_n1(w,objs,run)
    run(['/usr/bin/ld','-kext','-arch','x86_64','-undefined','dynamic_lookup','-L','Library/x86_64','-lkmod','-o','sample']+objs)
    compare({'bundle':'RTL8188EAirport-Tahoe-link-sample','legacy':None,'imports':sorted(set(symbols((w/'sample').read_bytes(),0,True)))})

if __name__=='__main__':
    if sys.platform!='darwin' or os.getuid()==0 or not __debug__ or sys.argv[1:] not in ([],['--n1']):raise RuntimeError('Requires unprivileged guest, use Invoke-Build.ps1')
    work=Path(tempfile.mkdtemp(prefix='airport-abi-',dir='/private/tmp'))
    try: trial(work)
    finally:
        if work.resolve()!=work or work.parent!=Path('/private/tmp') or not work.name.startswith('airport-abi-') or work.stat().st_uid!=os.getuid():raise RuntimeError('Invalid temporary directory')
        shutil.rmtree(work);print('Build scratch removed:',not work.exists())
