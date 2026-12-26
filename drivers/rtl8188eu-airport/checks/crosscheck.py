"""Object-only preflight on the host. Never links, installs, or contacts a VM."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import runpy
import struct
import subprocess
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT/'upstream.lock.json').read_text(encoding='utf-8'))
SYMBOLS = runpy.run_path(str(ROOT/'checks/imports.py'))['symbols']
BUILD = runpy.run_path(str(ROOT/'build.py'), init_globals={'hashlib': hashlib})


def unpack(w, key, prefixes):
    pin = LOCK[key]
    url = 'https://codeload.github.com/{repo}/zip/{commit}'.format(**pin)
    with urllib.request.urlopen(url, timeout=35) as response:
        data = response.read(70_000_000)
    if hashlib.sha256(data).hexdigest() != pin['sha256']:
        raise ValueError('Unexpected archive: '+key)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for item in archive.infolist():
            rel = item.filename.partition('/')[2]
            if item.is_dir() or not rel.startswith(prefixes):
                continue
            dest = w/rel
            if (not dest.resolve().is_relative_to(w) or '..' in dest.parts or ':' in rel
                    or '\\' in rel or (item.external_attr >> 16) & 0o170000 == 0o120000):
                raise ValueError('Unsafe archive entry')
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open('xb') as f:
                f.write(archive.read(item))


def compiler(src,driver,flags):
    lang = BUILD['language'](src,driver)
    if lang[1]=='c++':
        lang += ['-fno-sized-deallocation','-fno-use-cxa-atexit']
    return ['zig','cc','-target','x86_64-macos',*lang,*flags[2:],
            '-fstack-protector-strong','-Wno-inconsistent-missing-override']


def compile_objects(w, label, files, driver, flags):
    defined, needed = set(), set()
    assert flags[:2] == ['-arch', 'x86_64'] and len(set(files)) == len(files) == 68
    for idx, src in enumerate(files):
        out = w/f'{label}-{idx}.o'
        dep = out.with_suffix('.d')
        cmd = compiler(src,driver,flags)+['-MMD','-MF',str(dep),'-c',src,'-o',str(out)]
        result = subprocess.run(cmd,cwd=w,capture_output=True,text=True,errors='replace',timeout=45)
        if result.returncode:
            errors = [line for line in result.stderr.splitlines() if 'error:' in line]
            raise RuntimeError(src+': '+'\n'.join(errors[:6] or result.stderr.splitlines()[-5:]))
        deps = dep.read_text(encoding='utf-8').replace('\\','/')
        if re.search(r'upstream/itlwm/AirportItlwm/(?:WCL/\.\./)?AirportItlwm(?:V2|SkywalkInterface|EthernetInterface)?\.hpp',deps):
            raise ValueError('Mixed controller definitions: '+src)
        data = out.read_bytes()
        assert struct.unpack_from('<I',data,12)[0] == 1
        defined.update(SYMBOLS(data,0,False))
        needed.update(SYMBOLS(data,0,True))
    print(label, len(files), 'Mach-O objects;', len(needed-defined), 'external names before linking', flush=True)
    return defined, needed-defined


def simulate_stop(w, fixed):
    # Extract the real stop, HAL dispatch, link status and gated notification bodies.
    src = (w/'src/airport/AirportItlwm.cpp').read_text(encoding='utf-8')
    methods = [BUILD['link_worker']()] if fixed else []
    for signature in ('void AirportItlwm::stop(IOService *provider)',
                      'void AirportItlwm::disableAdapter(IONetworkInterface *netif)',
                      'bool AirportItlwm::\nsetLinkStatus(UInt32 status,',
                      'IOReturn AirportItlwm::\nsetLinkStateGated(OSObject *target,'):
        assert src.count(signature) == 1
        start = src.index(signature)
        methods.append(src[start:src.index('\n}', start)+2])
    (w/'controller_methods.inc').write_text('\n'.join(methods), encoding='utf-8')
    exe = w/('stop-test.exe' if os.name == 'nt' else 'stop-test')
    test = ROOT.parents[1]/'tests/stop_reentry.cpp'
    subprocess.run(['g++','-std=c++14','-Wall','-Wno-unused-function','-Werror',
                    '-DFIXED='+str(int(fixed)),'-I',str(w),str(test),'-o',str(exe)],
                   cwd=w,check=True,timeout=30)
    subprocess.run([str(exe)], cwd=w,check=True,timeout=5)


def check_stop(w):
    src = (w/'src/airport/AirportItlwm.cpp').read_text(encoding='utf-8')
    assert src.count(BUILD['link_worker']()) == 1
    stop = src.split('void AirportItlwm::stop(IOService *provider)')[1].split('void AirportItlwm::free()')[0]
    assert stop.index('stopLinkUpdates();') < stop.index('disableAdapter(') < stop.index('stopWCL();')
    assert 'setLinkStatus(' not in stop
    assert src.count('thread_call_enter1(') == src.count('thread_call_free(linkStateThreadCall)') == 1
    gated = src.split('setLinkStateGated(OSObject *target,')[1]
    assert gated.index('that->linksStopping()') < gated.index('that->fNetIf->setLinkState(')
    status = src.split('setLinkStatus(UInt32 status,')[1]
    assert status.index('linksStopping()') < status.index('fHalService->get80211Controller()')


def object_only_names(w, flags):
    # Require evidence for both pre-link deltas. Neither is a new N2G import.
    archive = (w/'Library/x86_64/libkmod.a').read_bytes()
    assert archive.startswith(b'!<arch>\n')
    defined = set()
    off = 8
    while off < len(archive):
        hdr = archive[off:off+60]
        assert hdr[58:] == b'`\n'
        length = int(hdr[48:58])
        item = archive[off+60:off+60+length]
        assert len(item) == length
        off += 60+length+length%2
        if hdr.startswith(b'#1/'):
            item = item[int(hdr[3:16]):]
        if item.startswith(bytes.fromhex('cffaedfe07000001')):
            defined.update(SYMBOLS(item,0,False))
    entry = {'__start','__stop'}
    assert entry <= defined
    probe = w/'probe.cpp'
    probe.write_text('struct P { P(); ~P(); }; P obj;\n', encoding='ascii')
    subprocess.run(compiler('probe.cpp',[],flags)+['-c','probe.cpp','-o','probe.o'],
                   cwd=w,check=True,timeout=30)
    emitted = set(SYMBOLS((w/'probe.o').read_bytes(),0,True))
    runtime = emitted & {'___cxa_atexit','___dso_handle'}
    print('SDK entry points:',sorted(entry),'compiler-generated:',sorted(runtime))
    return entry | runtime


def compare_reference(w, flags, path, candidate):
    manifest = json.loads((ROOT.parents[1]/'manifests/artifacts.json').read_text(encoding='utf-8'))
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest['n2fIolZipSHA256']:
        raise ValueError('Not the pinned N2F archive')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        binary = z.read('RTL8188EAirport.kext/Contents/MacOS/RTL8188EAirport')
    linked = set(SYMBOLS(binary,0,True))
    print('Native N2F matches:', len(candidate & linked), '/', len(linked),
          'object only:', sorted(candidate-linked), 'native only:', sorted(linked-candidate))
    if (candidate-linked) - object_only_names(w,flags) or linked-candidate:
        raise ValueError('Review object vs native external symbols')


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=Path, help='Optional original N2F ZIP')
    parser.add_argument('--tx-probe', action='store_true', help='Compare diagnostic N2I directly to N2G')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='rtl-compile-') as tmp:
        w = Path(tmp).resolve(strict=True)
        unpack(w,'driver',('src/','upstream/itlwm/','scripts/build-m4.sh'))
        unpack(w,'sdk',('Headers/','Library/x86_64/libkmod.a'))
        loader = (ROOT/'firmware_8188e.c').read_text(encoding='utf-8')
        files,_,driver,flags = BUILD['prepare_sources'](w,'N2G' if args.tx_probe else 'N2F',loader)
        if args.tx_probe:
            check_stop(w)
            simulate_stop(w,True)
            _,baseline=compile_objects(w,'N2G',files,driver,flags)
            BUILD['trace_tx'](w)
            unit=(w/'src/driver/ItlRtl8188E.cpp').read_text(encoding='utf-8')
            assert unit.count('bulkOpen(fInterface)')==1 and unit.count('bulkOpen(fInterface, true)')==2
            assert unit.count('me->fTxHangSec >= 5')==1
            _,probe=compile_objects(w,'N2I',files,driver,flags)
            assert baseline==probe, sorted(baseline^probe)
            if args.reference:compare_reference(w,flags,args.reference,probe)
            print('PASS: N2I diagnostic matches N2G imported names, original cold-open policy retained.')
            return
        simulate_stop(w,False)
        old, baseline = compile_objects(w,'N2F',files,driver,flags)
        BUILD['quiet_stop'](w)
        check_stop(w)
        simulate_stop(w,True)
        new, candidate = compile_objects(w,'N2G',files,driver,flags)
        for method in ('stopLinkUpdates','deferLinkUpdate'):
            assert any(method in s for s in new-old), method
        if candidate != baseline:
            raise RuntimeError('Review external dependency changes: '+str(sorted(candidate ^ baseline)))
        if args.reference:
            compare_reference(w, flags, args.reference, candidate)
        unit='src/driver/ItlRtl8188E.cpp'
        original=(w/unit).read_text(encoding='utf-8')
        BUILD['initial_pipes'](w)
        changed=(w/unit).read_text(encoding='utf-8')
        assert original!=changed and original.replace('bulkOpen(fInterface)', 'bulkOpen(fInterface, true)')==changed
        check_stop(w)
        h_defs,h_imports=compile_objects(w,'N2H',files,driver,flags)
        assert h_defs==new and h_imports==candidate
        changed_units=[s for i,s in enumerate(files) if (w/f'N2G-{i}.o').read_bytes()!=(w/f'N2H-{i}.o').read_bytes()]
        assert changed_units==[unit], changed_units
        print('N2H: only the cold-open implementation unit differs; same imports and definitions.')
        print('PASS: no new external names vs same-toolchain N2F. Not a kext or runtime test.')


if __name__ == '__main__':
    main()
