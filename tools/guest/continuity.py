"""Tahoe guest: local observations only. Never print raw logs, IDs, names or addresses."""
import collections
import ctypes
import json
import plistlib
import re
import select
import subprocess
import sys
import time


def run(*args, timeout=16):
    try:
        result = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=timeout)
        if result.returncode == 0:
            return result.stdout.decode('utf-8', 'replace')
    except (OSError, subprocess.TimeoutExpired):
        pass
    return None


def counts(text):
    # Limit both the labels and numeric range. Do not include log messages or account fields.
    domains = ('NSURLErrorDomain', 'NSPOSIXErrorDomain', 'AKAuthenticationError',
               'AKAuthenticationErrorDomain', 'IDSRegistrationErrorDomain', 'IDSErrorDomain',
               'IMMessageErrorDomain', 'ACErrorDomain', 'NSOSStatusErrorDomain',
               'IDSIDQueryControllerErrorDomain', 'IDSBAASignerErrorDomain',
               'com.apple.ids.serverbag.contentprovider')
    pattern = r'\b(' + '|'.join(map(re.escape, domains)) + r')\s+Code=(-?\d{1,5})\b'
    return collections.Counter(re.findall(pattern, text))


def local_airplay():
    # kDNSServiceInterfaceIndexLocalOnly: no network search, no instance names returned to the host.
    dns = ctypes.CDLL('/usr/lib/libSystem.B.dylib')
    ptr, uint = ctypes.c_void_p, ctypes.c_uint32
    callback = ctypes.CFUNCTYPE(None, ptr, uint, uint, ctypes.c_int32, ptr, ptr, ptr, ptr)
    registered = False

    @callback
    def receive(ref, flags, index, error, name, kind, domain, context):
        nonlocal registered
        if not error and flags & 2:
            registered = True

    ref = ptr()
    if dns.DNSServiceBrowse(ctypes.byref(ref), 0, uint(0xffffffff), b'_airplay._tcp', b'local.', receive, None):
        return 'unknown'
    try:
        fd = dns.DNSServiceRefSockFD(ref)
        if fd < 0:
            return 'unknown'
        if select.select([fd], [], [], 2)[0] and dns.DNSServiceProcessResult(ref):
            return 'unknown'
        return 'registered' if registered else 'not-seen'
    finally:
        dns.DNSServiceRefDeallocate(ref)


def observe(minutes):
    boot = run('/usr/sbin/sysctl', '-n', 'kern.boottime')
    if not boot:
        raise SystemExit('No guest boot evidence')
    print('arch=' + ('x86_64' if sys.platform == 'darwin' and (run('/usr/bin/uname', '-m') or '').strip() == 'x86_64' else 'other'))
    interfaces = run('/sbin/ifconfig', '-l')
    for name in ('awdl0', 'llw0', 'en0', 'en1'):
        if not interfaces:
            print(name, 'unknown')
        elif name not in interfaces.split():
            print(name, 'absent')
        else:
            detail = run('/sbin/ifconfig', name) or ''
            print(name, 'present', 'active=' + str('status: active' in detail), 'IPv4=' + str('inet ' in detail))
    devices = run('/usr/sbin/ioreg', '-a', '-r', '-c', 'IONetworkInterface', '-d', '1')
    try:
        rows = plistlib.loads((devices or '').encode())
    except (ValueError, plistlib.InvalidFileException):
        rows = []
    for name in ('en0', 'en1'):
        matches = [d for d in rows if d.get('BSD Name') == name]
        builtin = matches[0].get('IOBuiltin') if len(matches) == 1 else None
        print(name + '.IOBuiltin=' + (str(builtin) if type(builtin) is bool else 'unknown'))
    bridge = run('/usr/sbin/system_profiler', '-json', 'SPiBridgeDataType', '-timeout', '8')
    try:
        items = json.loads(bridge or '{}').get('SPiBridgeDataType')
    except ValueError:
        items = None
    print('T2.report=' + ('unknown' if items is None else 'detected' if 'Apple T2' in bridge else 'not-seen'))
    for scope in (['-currentHost'], []):
        val = (run('/usr/bin/defaults', *scope, 'read', 'com.apple.controlcenter', 'AirplayReceiverEnabled') or '').strip()
        print('AirPlay.preference.' + ('host' if scope else 'user') + '=' + (val if val in ('0', '1') else 'unset-or-unknown'))
    listeners = run('/usr/sbin/lsof', '-nP', '-iTCP', '-sTCP:LISTEN', '-Fpcn')
    if listeners is None:
        print('AirPlay.listeners=unknown')
    else:
        control = False
        ports = set()
        for row in listeners.splitlines():
            if row.startswith('c'):
                control = row[1:] in ('ControlCenter', 'AirPlayXPCHelper', 'AirPlayUIAgent')
            if control and row.startswith('n') and row.rsplit(':', 1)[-1] in ('5000', '7000'):
                ports.add(row.rsplit(':', 1)[-1])
        print('AirPlay.localListenerHints=' + (','.join(sorted(ports)) or 'not-seen'))
    print('AirPlay.localBonjour=' + local_airplay())
    membership = run('/usr/sbin/netstat', '-g', '-n')
    if membership:
        print('en1.mdnsIPv4=' + str(bool(re.search(r'(?m)^.*\b224\.0\.0\.251\b.*\ben1\b', membership))))
    predicate = ('(process IN {"identityservicesd", "FaceTime", "imagent", "akd", "callservicesd", '
                 '"avconferenced", "iPhone Mirroring", "ScreenContinuity"}) AND '
                 '(eventMessage CONTAINS "Code=" OR eventMessage CONTAINS[c] "not paired" '
                 'OR eventMessage CONTAINS[c] "Mac is eligible")')
    match = re.search(r'\bsec\s*=\s*(\d+)', boot)
    if not match:
        raise SystemExit('Unrecognized guest boot time')
    since = max(int(match[1]), int(time.time()) - minutes * 60)
    print('boot.seconds=' + match[1])
    messages = run('/usr/bin/log', 'show', '--start', time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(since)),
                   '--info', '--style', 'compact', '--predicate', predicate, timeout=25)
    if messages is None:
        print('service.log=unavailable')
    else:
        summary = counts(messages)
        print('service.errorCodes=' + (','.join('%s:%s(%d)' % (d, n, c) for (d, n), c in summary.most_common(10)) or 'none-observed'))
        mirror = '\n'.join(line.lower() for line in messages.splitlines() if 'iPhone Mirroring[' in line)
        print('mirroring.localEligibilityHint=' + str('mac is eligible' in mirror))
        print('mirroring.unlockPairingHint=' + str(bool(re.search(r'not paired[^\n]*unlock', mirror))))
    if boot != run('/usr/sbin/sysctl', '-n', 'kern.boottime'):
        raise SystemExit('Guest boot changed; discard observations')


if __name__ == '__main__':
    if sys.argv[1:] == ['--self-test']:
        assert counts('NSURLErrorDomain Code=-1001 details omitted\nunknown Code=1\nIDSErrorDomain Code=123456') == {('NSURLErrorDomain', '-1001'): 1}
        assert counts('Domain=IDSBAASignerErrorDomain Code=3') == {('IDSBAASignerErrorDomain', '3'): 1}
        print('PASS: error code allowlist')
    elif sys.platform == 'darwin' and len(sys.argv) == 2 and 1 <= int(sys.argv[1]) <= 120:
        observe(int(sys.argv[1]))
    else:
        raise SystemExit('Run on macOS with log window 1..120 minutes')
