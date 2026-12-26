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


def package_driver(w,objs,run,trial_id):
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
    meta['CFBundleGetInfoString']=f'P1a {trial_id} / RTL8188EAirport 0.9.10 / Tahoe 25G429 lab build'
    info=contents/'Info.plist';info.write_bytes(plistlib.dumps(meta,sort_keys=False));run(['/usr/bin/plutil','-lint',str(info)])
    exported=sorted(set(re.findall(r'(?m)^[a-fA-F0-9]+ T (_\S+)$',run(['/usr/bin/nm','-g']+objs))))
    assert exported; (w/'exports').write_text('\n'.join(exported)+'\n')
    binary=contents/'MacOS'/name
    run(['/usr/bin/ld','-kext','-arch','x86_64','-undefined','dynamic_lookup','-exported_symbols_list','exports','-L','Library/x86_64','-lkmod','-o',str(binary)]+objs)
    run(['/usr/bin/codesign','--sign','-',str(root)])
    run(['/usr/bin/codesign','--verify','--strict','--deep',str(root)])
    data=binary.read_bytes();assert struct.unpack_from('<I',data,12)[0]==11 and b'_kmod_info\0' in data and bid.encode()+b'\0' in data
    assert any(c==0x1d for c,_,_ in commands(data,0))
    required=set(symbols(data,0,True));assert required and not compare({'bundle':name+' '+trial_id+' final','legacy':None,'imports':sorted(required)})
    assert (b'RTL8188E-init\0' in data)==(trial_id!='N1')
    for minimum,marker in [('N2A',b'fw-io'),('N2B',b'efuse-id'),('N2C',b'RTL8188E-fw-status'),('N2D',b'RTL8188E-fw-pages'),('N2E',b'fw-mcu-io')]:
        assert (marker+b'\0' in data)==(trial_id>=minimum)
    assert (b'RTL8188E-iol\0' in data)==(trial_id>='N2F')
    assert (b'RTL8188E-tx-usb\0' in data)==(trial_id=='N2I')
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for f in (info,binary,contents/'_CodeSignature/CodeResources'):
            assert f.is_file() and f.resolve()==f;z.write(f,f.relative_to(w))
    print(trial_id,'SHA256',hashlib.sha256(buf.getvalue()).hexdigest())
    print(trial_id,'ZIP',base64.b64encode(buf.getvalue()).decode('ascii'))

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

def trace_chip_init(w,loader=None):
    # The wrapper survives a failed start. Publish only fixed labels, not EFUSE or MAC data.
    cpp=w/'src/driver/ItlRtl8188E.cpp'
    src=cpp.read_text(encoding='utf-8')
    before,init=src.split('int ItlRtl8188E::initChip(void)')
    init,after=init.split('void ItlRtl8188E::stopChip(void)')
    for marker,label in [('if (rtwn_seq_power_on(', 'power'), ('bool efOk = ', 'efuse'),
                         ('if (rtwn_seq_dma_init(', 'dma-llt'), ('if (rtwn_seq_load_firmware(', 'fw-write'),
                         ('fChipReady = true;', 'ready')]:
        assert init.count(marker)==1
        init=init.replace(marker, f'setDiag("RTL8188E-init", "{label}");\n\t'+marker)
    # N2 keeps the pinned USB sequence. N2A replaces only its final loader function.
    seq=w/'src/urtwn/rtwn_seq.c'
    prefix,fw=seq.read_text(encoding='utf-8').split('int rtwn_seq_load_firmware(')
    timeout='if (ntries == 1000) {\n\t\treturn -1;'
    assert fw.count(timeout)==2 and fw.index('R92C_MCUFWDL_CHKSUM_RPT') < fw.index(timeout) < fw.index('R92C_MCUFWDL_WINTINI_RDY') < fw.rindex(timeout)
    if loader is None:
        for code in (-1,-2):
            fw=fw.replace(timeout, f'if (ntries == 1000) {{\n\t\tr->step = {code};\n\t\treturn -1;',1)
        loader='int rtwn_seq_load_firmware('+fw
    else:
        assert fw.rstrip().endswith('r->step = 5;\n\treturn 0;\n}')
        assert loader.count('int rtwn_seq_load_firmware(')==1
        # Value-initialize rather than zeroing RtwnUsb's timeout and failure limit.
        assert before.count('memset(&fChip, 0, sizeof(fChip));')==1
        before=before.replace('memset(&fChip, 0, sizeof(fChip));','fChip = rtwn_m1_t{};')
        usb=w/'src/usb/usb_compat.cpp'
        text=usb.read_text(encoding='utf-8')
        marker='if (isInput && userBuf && status == kIOReturnSuccess && bytes <= len)'
        assert text.count(marker)==1
        usb.write_text(text.replace(marker,'if (status == kIOReturnSuccess && bytes != len) status = kIOReturnUnderrun;\n\t'+marker),encoding='utf-8')
        init=init.replace('IOLog(LOGP "firmware gagal', '''if (res.step == -3) setDiag("RTL8188E-init", "fw-io");
        if (res.step == -4) setDiag("RTL8188E-init", "fw-header");
        IOLog(LOGP "firmware gagal''')
        # Never publish a fabricated address or start the radio with missing factory data.
        assert init.count('memcpy(fMac, res.mac, 6);')==1
        init=init.replace('memcpy(fMac, res.mac, 6);','''if (!efOk || (res.mac[0] & 1) ||
            !(res.mac[0] | res.mac[1] | res.mac[2] | res.mac[3] | res.mac[4] | res.mac[5])) {
            setDiag("RTL8188E-init", "efuse-invalid");
            return -1;
        }
        memcpy(fMac, res.mac, 6);''')
    seq.write_text(prefix+loader,encoding='utf-8')
    marker='IOLog(LOGP "firmware gagal'
    assert init.count(marker)==1
    init=init.replace(marker, '''if (res.step == -1) setDiag("RTL8188E-init", "fw-checksum");
        if (res.step == -2) setDiag("RTL8188E-init", "fw-ready");
        '''+marker)
    marker='IOLog(LOGP "initChip gagal'
    assert init.count(marker)==1
    init=init.replace(marker, '''setDiag("RTL8188E-init", macN <= 0 ? "mac" : bbN <= 0 ? "bb" :
            rfN <= 0 ? "rf" : cfgRc != 0 ? "config" : "usb-dead");
        '''+marker)
    init,count=re.subn(r'\tIOLog\(LOGP "MAC %02x:.*?fHt20OfdmDiff\);\n','',init,flags=re.S)
    assert count==1
    cpp.write_text(before+'int ItlRtl8188E::initChip(void)'+init+'void ItlRtl8188E::stopChip(void)'+after,encoding='utf-8')

def realtek_efuse(w):
    # Both upstream readers hard-code another OEM. Keep the direct reader only:
    # its fallback resets the MCU repeatedly and is not safe for an unknown ROM.
    p=w/'src/urtwn/rtwn_efuse_8188e.c'
    text=p.read_text(encoding='utf-8')
    left,tail=text.split('if (rom[0] != 0x29) {')
    checks,right=tail.split('memcpy(r->mac, rom + 215, 6);')
    assert 'rom[0xD0] != 0x57' in checks and 'rom[0xD3] != 0x01' in checks
    p.write_text(left+'''if (rom[0] != 0x29 || rom[1] != 0x81)
        return -2;
    if (rom[0xd0] != 0xda || rom[0xd1] != 0x0b ||
        rom[0xd2] != 0x79 || rom[0xd3] != 0x81)
        return -3;
    memcpy(r->mac, rom + 215, 6);'''+right,encoding='utf-8')
    p=w/'src/driver/ItlRtl8188E.cpp'
    text=p.read_text(encoding='utf-8')
    left,rest=text.split('bool efOk = (rtwn_seq_read_efuse_direct_8188e(')
    fallback,rest=rest.split('if (efOk) {')
    assert 'rtwn_seq_read_efuse_offload(' in fallback
    valid,rest=rest.split('} else {\n\t\tIOLog(LOGP "EFUSE gagal, pakai MAC default')
    fallback,rest=rest.split('setDiag("RTL8188E-init", "dma-llt");')
    assert 'res.mac[0] = 0x02;' in fallback
    start,rest=rest.split('if (!efOk || (res.mac[0] & 1) ||')
    guard,end=rest.split('memcpy(fMac, res.mac, 6);')
    assert 'efuse-invalid' in guard
    p.write_text(left+'''int efRc = rtwn_seq_read_efuse_direct_8188e(&ef, halRead, halWrite, this);
    if (fChip.usb.inFail() || fChip.usb.outFail() || efRc || !ef.efuse_ok ||
        (ef.mac[0] & 1) || !(ef.mac[0] | ef.mac[1] | ef.mac[2] | ef.mac[3] | ef.mac[4] | ef.mac[5])) {
        setDiag("RTL8188E-init", fChip.usb.inFail() || fChip.usb.outFail() ? "efuse-io" :
            efRc == -3 ? "efuse-id" : efRc == -2 ? "efuse-header" : "efuse-invalid");
        return -1;
    }
    {'''+valid+'''}
    setDiag("RTL8188E-init", "dma-llt");'''+start+'memcpy(fMac, res.mac, 6);'+end,encoding='utf-8')

def trace_handoff(w,readback=False,mcu_io=False,exit_iol=False):
    # Only six MCUFWDL status bytes. Never collect the device's ROM or identity.
    header=w/'src/urtwn/rtwn_seq.h'
    text=header.read_text(encoding='utf-8');end='} rtwn_seq_result_t;'
    assert text.count(end)==1
    fields='    uint8_t fw_before, fw_clear, fw_begin, fw_uploaded, fw_started;\n'
    if readback: fields+='    uint8_t fw_first, fw_pages[4];\n    uint32_t fw_checked;\n'
    if exit_iol: fields+='    uint8_t fw_iol;\n'
    header.write_text(text.replace(end,fields+end),encoding='utf-8')
    cpp=w/'src/driver/ItlRtl8188E.cpp';text=cpp.read_text(encoding='utf-8')
    call='if (rtwn_seq_load_firmware(&res, halRead, halWrite, this,\n\t    rtl8188eufw_bin, rtl8188eufw_bin_len) != 0) {'
    assert text.count(call)==1
    handoff='''int fwRc = rtwn_seq_load_firmware(&res, halRead, halWrite, this,
        rtl8188eufw_bin, rtl8188eufw_bin_len);
    char fwStatus[24];
    snprintf(fwStatus, sizeof(fwStatus), "%02x/%02x/%02x/%02x/%02x/%02x",
        res.fw_before, res.fw_clear, res.fw_begin, res.fw_uploaded,
        res.fw_started, (unsigned)(res.mcuwdl & 255));
    setDiag("RTL8188E-fw-status", fwStatus);
    if (fwRc != 0) {
        if (res.step == -6) setDiag("RTL8188E-init", "fw-stale");
        if (res.step == -7) setDiag("RTL8188E-init", "fw-begin");'''
    if readback:
        handoff=handoff.replace('if (fwRc != 0) {','''char pages[32];
    snprintf(pages, sizeof(pages), "%02x/%02x/%02x/%02x/%02x:%u",
        res.fw_first, res.fw_pages[0], res.fw_pages[1], res.fw_pages[2], res.fw_pages[3],
        (unsigned)res.fw_checked);
    setDiag("RTL8188E-fw-pages", pages);
    if (fwRc != 0) {
        if (res.step == -8) setDiag("RTL8188E-init", "fw-bank");
        if (res.step == -9) setDiag("RTL8188E-init", "fw-read");
        if (res.step == -10) setDiag("RTL8188E-init", "fw-block");
        if (res.step == -11) setDiag("RTL8188E-init", "fw-word");''')
    if mcu_io:
        handoff+='\n        if (res.step == -12) setDiag("RTL8188E-init", "fw-mcu-io");'
    if exit_iol:
        handoff=handoff.replace('if (fwRc != 0) {','''setDiag("RTL8188E-iol", res.fw_iol == 3 ? "cleared" :
        res.fw_iol == 2 ? "unclear" : res.fw_iol == 1 ? "off" : "unknown");
    if (fwRc != 0) {
        if (res.step == -13) setDiag("RTL8188E-init", "fw-iol");''')
    cpp.write_text(text.replace(call,handoff),encoding='utf-8')

def quiet_stop(w):
    # HAL disable synchronously re-enters setLinkStatus via net80211. Stop
    # publishing before dismantling WCL, not during ordinary Wi-Fi power off.
    h=w/'src/airport/AirportItlwm.hpp'
    cpp=w/'src/airport/AirportItlwm.cpp'
    header=h.read_text(encoding='utf-8')
    marker='    bool disassocIsVoluntary;'
    assert header.count(marker)==1
    header=header.replace(marker,marker+'''
    bool stoppingLinks = false;
    IOWorkLoop *linkQueue = nullptr;
    bool linksStopping() const { return __atomic_load_n(&stoppingLinks, __ATOMIC_ACQUIRE); }
    void deferLinkUpdate(thread_call_param_t state);
    void stopLinkUpdates();''')
    src=cpp.read_text(encoding='utf-8')
    worker,rest=src.split('static void handleLinkStateThread(')
    old,rest=rest.split('void AirportItlwm::releaseAll()')
    assert old.count('self->getCommandGate()->runAction(')==1
    src=worker+link_worker()+'void AirportItlwm::releaseAll()'+rest
    finish_quiet_stop(h,cpp,header,src)

def link_worker():
    return '''static void handleLinkStateThread(thread_call_param_t owner, thread_call_param_t state)
{
    auto self = static_cast<AirportItlwm *>(owner);
    // The queue and owner outlive this invocation even when stop holds the gate.
    if (!self->linksStopping())
        self->linkQueue->runAction(AirportItlwm::setLinkStateGated, self, state,
                                   nullptr, reinterpret_cast<void *>(1), nullptr);
    self->release();
}

void AirportItlwm::deferLinkUpdate(thread_call_param_t state)
{
    if (linksStopping() || !linkStateThreadCall) return;
    retain();
    // An existing pending call already owns its reference.
    if (thread_call_enter1(linkStateThreadCall, state)) release();
}

static IOReturn linkStopBarrier(OSObject *, void *, void *, void *, void *)
{
    return kIOReturnSuccess;
}

void AirportItlwm::stopLinkUpdates()
{
    if (__atomic_exchange_n(&stoppingLinks, true, __ATOMIC_ACQ_REL)) return;
    // Do not wait for a worker blocked on our own gate. A late worker
    // checks the stop bit again under the gate, before accessing the HAL.
    if (linkQueue && !linkQueue->inGate())
        linkQueue->runAction(linkStopBarrier, this, nullptr, nullptr, nullptr, nullptr);
    if (linkStateThreadCall && thread_call_cancel(linkStateThreadCall)) release();
}

'''

def finish_quiet_stop(h,cpp,header,src):
    def change(old,new):
        nonlocal src
        if src.count(old)!=1: raise ValueError('Unexpected stop path: '+old[:48])
        src=src.replace(old,new)
    change('void AirportItlwm::releaseAll()\n{','void AirportItlwm::releaseAll()\n{\n    stopLinkUpdates();')
    change('    linkStateThreadCall = thread_call_allocate(','''    linkQueue = _fWorkloop;
    linkQueue->retain();
    linkStateThreadCall = thread_call_allocate(''')
    change('''    if (linkStateThreadCall) {
        thread_call_cancel(linkStateThreadCall);
        thread_call_free(linkStateThreadCall);
        linkStateThreadCall = NULL;
    }
    unregistPM();''','    unregistPM();')
    change('void AirportItlwm::free()\n{','''void AirportItlwm::free()
{
    if (linkStateThreadCall) {
        thread_call_free(linkStateThreadCall);
        linkStateThreadCall = nullptr;
    }
    OSSafeReleaseNULL(linkQueue);''')
    assert src.count('thread_call_enter1(linkStateThreadCall, (thread_call_param_t)(uintptr_t)')==2
    src=src.replace('thread_call_enter1(linkStateThreadCall, (thread_call_param_t)(uintptr_t)',
                    'deferLinkUpdate((thread_call_param_t)(uintptr_t)')
    change('thread_call_enter1(that->linkStateThreadCall, (thread_call_param_t)arg0);',
           'that->deferLinkUpdate((thread_call_param_t)arg0);')
    change('void AirportItlwm::stop(IOService *provider)\n{','''void AirportItlwm::stop(IOService *provider)
{
    stopLinkUpdates();''')
    change('    super::stop(provider);\n    disableAdapter(bsdInterface);\n    setLinkStatus(kIONetworkLinkValid);',
           '    super::stop(provider);')
    change('    struct _ifnet *ifp = &fHalService->get80211Controller()->ic_ac.ac_if;\n#ifdef AIRPORT_WCL\n    if (fNetIf) {',
           '''    struct _ifnet *ifp = &fHalService->get80211Controller()->ic_ac.ac_if;
    if (scanSource) {
        scanSource->cancelTimeout();
        scanSource->disable();
    }
    disableAdapter(bsdInterface);
#ifdef AIRPORT_WCL
    if (fNetIf) {''')
    change('    if (!that || !that->fNetIf)\n        return kIOReturnNotReady;\n\n    auto queue = that->getWorkQueue();',
           '''    if (!that || that->linksStopping() || !that->fNetIf || !that->bsdInterface || !that->fHalService)
        return kIOReturnNotReady;
    if (arg2 && (IO80211LinkState)(uintptr_t)arg0 == kIO80211NetworkLinkDown) {
        auto ic = that->fHalService->get80211Controller();
        if (ic) arg1 = (void *)(uintptr_t)ic->ic_deauth_reason;
    }

    auto queue = that->getWorkQueue();''')
    change('setLinkStatus(UInt32 status, const IONetworkMedium * activeMedium, UInt64 speed, OSData * data)\n{',
           '''setLinkStatus(UInt32 status, const IONetworkMedium * activeMedium, UInt64 speed, OSData * data)
{
    if (linksStopping() || !fHalService)
        return false;''')
    change('    IO80211SkywalkInterface *interface = that->fNetIf;',
           '    if (!that || that->linksStopping()) return;\n    IO80211SkywalkInterface *interface = that->fNetIf;')
    change('    AirportItlwm *that = (AirportItlwm *)owner;\n#ifdef AIRPORT_WCL\n    if (that->fNetIf)',
           '    AirportItlwm *that = (AirportItlwm *)owner;\n    if (!that || that->linksStopping()) return;\n#ifdef AIRPORT_WCL\n    if (that->fNetIf)')
    change('void AirportItlwm::watchdogAction(IOTimerEventSource *timer)\n{\n    if (!fHalService)',
           'void AirportItlwm::watchdogAction(IOTimerEventSource *timer)\n{\n    if (linksStopping() || !fHalService)')
    h.write_text(header,encoding='utf-8')
    cpp.write_text(src,encoding='utf-8')

def initial_pipes(w):
    # N2H tests only the cold-open flag. Resume and watchdog recovery already
    # clear the bulk pipes before queueing RX; no reset or timeout is added.
    path=w/'src/driver/ItlRtl8188E.cpp'
    src=path.read_text(encoding='utf-8')
    header=(w/'src/usb/usb_compat.h').read_text(encoding='utf-8')
    assert 'bulkOpen(IOUSBHostInterface *interface, bool clearPipes = false)' in header
    cold='if (!fChip.usb.bulkOpen(fInterface)) {'
    warm='fChip.usb.bulkOpen(fInterface, true)'
    assert src.count(cold)==1 and src.count(warm)==2
    assert src.index(cold)<src.index('fChip.usb.bulkQueueRx(32)')<src.index(warm)
    path.write_text(src.replace(cold,'if (!'+warm+') {'),encoding='utf-8')

def tx_probe_source():
    # Per-device lifetime totals. bulkClose can cancel outstanding transfers;
    # compare deltas within a single open, never derive depth from the totals.
    return r'''struct LabTxProbe {
    uint32_t submitted[3] = {}, completed[3] = {}, failed[3] = {};
    uint32_t lastDone = 0, epoch = 0;
    unsigned stalls = 0;
    bool sampled = false, captured = false;

    static uint32_t get(const uint32_t *p) { return __atomic_load_n(p, __ATOMIC_RELAXED); }
    void submit(unsigned pipe) {
        if (pipe < 3) __atomic_fetch_add(&submitted[pipe], 1U, __ATOMIC_RELAXED);
    }
    void complete(unsigned pipe, bool ok) {
        if (pipe < 3) __atomic_fetch_add(ok ? &completed[pipe] : &failed[pipe], 1U, __ATOMIC_RELAXED);
    }
    uint32_t done() const {
        uint32_t total = 0;
        for (unsigned i=0; i<3; ++i) total += get(&completed[i]) + get(&failed[i]);
        return total;
    }
    void opened() {
        ++epoch; sampled = captured = false; stalls = 0; lastDone = done();
    }
    // Called on the driver work loop only. No IO in the bulk completion.
    int tick(int depth) {
        uint32_t now = done();
        if (depth < 8 || now != lastDone) stalls = 0;
        else if (stalls < 2) ++stalls;
        lastDone = now;
        if (!sampled && depth == 0) { sampled = true; return 1; }
        if (!captured && stalls == 2) { captured = true; return 2; }
        return 0;
    }
};
'''

def tx_snapshot_source():
    # 8188eu dump_mac_txfifo_88e: available HPQ/LPQ/PUBQ in FIFOPAGE,
    # available NPQ in RQPN_NPQ byte 1. The read order is not an atomic snapshot.
    return r'''auto &usb = me->fChip.usb;
            auto &probe = usb.labTx;
            if (usb.txPipeCount() == 2 && !usb.isControlDead() && usb.isDeviceAlive()) {
                char msg[180];
                const int depth = usb.txInFlight();
                const int phase = probe.tick(depth);
                snprintf(msg, sizeof(msg), "epoch=%u depth=%d p0=%u/%u/%u p1=%u/%u/%u",
                    probe.epoch, depth, probe.get(&probe.submitted[0]), probe.get(&probe.completed[0]),
                    probe.get(&probe.failed[0]), probe.get(&probe.submitted[1]), probe.get(&probe.completed[1]),
                    probe.get(&probe.failed[1]));
                me->setDiag("RTL8188E-tx-usb", msg);
                if (phase) {
                    uint8_t pages[4] = {}, normal[4] = {}, dma[4] = {}, pause = 0;
                    const bool ok = !halRead(me, R92C_FIFOPAGE, pages, 4) &&
                        !(pages[0] == 0xea && pages[1] == 0xea && pages[2] == 0xea) &&
                        !(pages[0] == 0xff && pages[1] == 0xff && pages[2] == 0xff) &&
                        !halRead(me, R92C_RQPN_NPQ, normal, 4) &&
                        !halRead(me, R92C_TXPAUSE, &pause, 1) &&
                        !halRead(me, R92C_TXDMA_STATUS, dma, 4);
                    if (ok)
                        snprintf(msg, sizeof(msg), "epoch=%u depth=%d free=%u/%u/%u/%u pause=%02x dma=%02x%02x%02x%02x",
                            probe.epoch, depth, pages[0], pages[1], normal[1], pages[2], pause,
                            dma[3], dma[2], dma[1], dma[0]);
                    else snprintf(msg, sizeof(msg), "epoch=%u unavailable", probe.epoch);
                    me->setDiag(phase == 2 ? "RTL8188E-tx-blocked" :
                        (probe.epoch == 1 ? "RTL8188E-tx-first" : "RTL8188E-tx-reopen"), msg);
                }
            }'''

def trace_tx(w):
    def replace(path, changes):
        p=w/path
        text=p.read_text(encoding='utf-8')
        for old,new in changes:
            if text.count(old)!=1:raise ValueError('Unexpected TX source: '+old[:50])
            text=text.replace(old,new)
        p.write_text(text,encoding='utf-8')
    replace('src/usb/usb_compat.h',[
        ('struct RtwnBulkCtx {',tx_probe_source()+'struct RtwnBulkCtx {\n    unsigned labPipe;'),
        ('class RtwnUsb {\npublic:', 'class RtwnUsb {\npublic:\n    LabTxProbe labTx;')])
    replace('src/usb/usb_compat.cpp',[
        ('OSDecrementAtomic(&self->fTxInFlight);',
         'self->labTx.complete(ctx->labPipe, status == kIOReturnSuccess);\n\t\tOSDecrementAtomic(&self->fTxInFlight);'),
        ('c->isRx = false;', 'c->isRx = false;\n\tc->labPipe = (unsigned)pipeIdx;'),
        ('OSIncrementAtomic(&fTxInFlight);', 'labTx.submit((unsigned)pipeIdx);\n\tOSIncrementAtomic(&fTxInFlight);'),
        ('fTxInFlight = 0;\n\tfRxActive = 0;', 'labTx.opened();\n\tfTxInFlight = 0;\n\tfRxActive = 0;')])
    marker='me->fScanDeadSec = 0;\n\t\t\tme->fLastRxMgmtSnap = me->fRxMgmt;'
    replace('src/driver/ItlRtl8188E.cpp',[(marker,tx_snapshot_source()+'\n\t\t\t'+marker)])

def prepare_sources(w,trial_id,firmware_source=None):
    adapt(w,trial_id is not None)
    if trial_id=='N2':trace_chip_init(w)
    if trial_id and trial_id>='N2A':
        fw=(w/'src/urtwn/firmware_rtl8188eufw.cpp').read_bytes()
        payload=bytes(int(x,16) for x in re.findall(rb'0x([a-f0-9A-F]{2})\b',fw))
        assert hashlib.sha256(payload).hexdigest()=='2ff74315287529dec2e50eb57d6e0c97d2116f28ae166773ccdf93b6360000c4'
        define='#define RTL8188E_FRESH_START 1\n' if trial_id>='N2C' else ''
        if trial_id>='N2D':define+='#define RTL8188E_VERIFY_PAGES 1\n'
        if trial_id>='N2E':define+='#define RTL8188E_MCU_IO 1\n'
        if trial_id>='N2F':define+='#define RTL8188E_EXIT_IOL 1\n'
        trace_chip_init(w,define+firmware_source)
        if trial_id>='N2B':realtek_efuse(w)
        if trial_id>='N2C':trace_handoff(w,trial_id>='N2D',trial_id>='N2E',trial_id>='N2F')
        if trial_id in ('N2G','N2H','N2I'):quiet_stop(w)
        if trial_id=='N2H':initial_pipes(w)
        if trial_id=='N2I':trace_tx(w)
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
    return files,front,driver,flags

def language(s,driver):
    if s in driver and s.endswith('.c'):return ['-x','c','-std=gnu11']
    return ['-x','c++','-std=gnu++14','-fno-rtti','-fno-exceptions','-nostdinc++']

def trial(w):
    assert 'compare_layouts' in globals() and subprocess.check_output(['/usr/bin/sw_vers','-buildVersion']).strip()==b'25G429'
    fetch_source(w,'zexry619/RTL8188EAirport','1a6941d73d6a2fb36ef92d1141bd7eadeecab823','D1B590528764D5836C8AE8AD6B6EA66424CDDC34499B4CDE35043D4FC7CFC3CA',('src/','upstream/itlwm/','scripts/build-m4.sh'))
    fetch_source(w,'acidanthera/MacKernelSDK','3f750085caa17ec3a7880f11c11bf4f48cd6a164','F028466E8A18CAE2E95724152F915A44AFC6352A8A80AE3D85567C55B6C1D60D',('Headers/','Library/x86_64/libkmod.a'))
    trial_id=sys.argv[1][2:].upper() if len(sys.argv)>1 else None
    files,front,driver,flags=prepare_sources(w,trial_id,globals().get('firmware_source'))
    def run(cmd):
        r=subprocess.run(cmd,cwd=w,env={'PATH':'/usr/bin:/bin','TMPDIR':str(w),'LC_ALL':'C'},capture_output=True,text=True,timeout=60)
        if r.returncode:
            lines=r.stderr.splitlines();print('\n'.join([line for line in lines if 'error:' in line][:18] or lines[-24:]));raise RuntimeError('Build failed: '+str(cmd[-3:]))
        return r.stdout
    objs=[];dumps=[]
    for idx,s in enumerate(files):
        obj=str(idx)+'.o'
        lang=language(s,driver)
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
    if trial_id:
        assert len(objs)==68
        return package_driver(w,objs,run,trial_id)
    run(['/usr/bin/ld','-kext','-arch','x86_64','-undefined','dynamic_lookup','-L','Library/x86_64','-lkmod','-o','sample']+objs)
    compare({'bundle':'RTL8188EAirport-Tahoe-link-sample','legacy':None,'imports':sorted(set(symbols((w/'sample').read_bytes(),0,True)))})

if __name__=='__main__':
    if sys.platform!='darwin' or os.getuid()==0 or not __debug__ or sys.argv[1:] not in ([],['--n1'],['--n2'],['--n2a'],['--n2b'],['--n2c'],['--n2d'],['--n2e'],['--n2f'],['--n2g'],['--n2h'],['--n2i']):raise RuntimeError('Requires unprivileged guest, use Invoke-Build.ps1')
    work=Path(tempfile.mkdtemp(prefix='airport-abi-',dir='/private/tmp'))
    try: trial(work)
    finally:
        if work.resolve()!=work or work.parent!=Path('/private/tmp') or not work.name.startswith('airport-abi-') or work.stat().st_uid!=os.getuid():raise RuntimeError('Invalid temporary directory')
        shutil.rmtree(work);print('Build scratch removed:',not work.exists())
