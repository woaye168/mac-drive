"""One-shot Tahoe measurement, not a connection manager. No raw network data leaves the guest."""
import http.client
import ipaddress
import os
import re
import socket
import ssl
import subprocess
import sys
from typing import NamedTuple


HOST = 'www.apple.com'
PATH = '/library/test/success.html'
BOUND_IF = getattr(socket, 'IP_BOUND_IF', 25)  # Darwin netinet/in.h


class Inconclusive(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise Inconclusive(reason)


def command(*args):
    return subprocess.run(args, check=True, capture_output=True, timeout=10,
                          env={'PATH': '/usr/bin:/bin:/usr/sbin:/sbin', 'LC_ALL': 'C'}
                          ).stdout.decode('utf-8', 'replace').strip()


def counters(text):
    lines = [line.split() for line in text.splitlines() if line.strip()]
    require(lines and lines[0][:3] == ['Name', 'Mtu', 'Network'], 'counter-header')
    rows = [r for r in lines[1:] if len(r) >= 3 and r[0] == 'en1' and r[2].startswith('<Link#')]
    require(len(rows) == 1 and len(rows[0]) == len(lines[0]), 'counter-row')
    fields = dict(zip(lines[0], rows[0]))
    values = [fields.get(key, '') for key in ('Ibytes', 'Obytes')]
    require(all(v.isascii() and v.isdigit() for v in values), 'counter-value')
    return tuple(map(int, values))


def route(expected, *args):
    text = command('/sbin/route', '-n', 'get', *args)
    require(re.findall(r'^\s*interface:\s*(\S+)', text, re.M) == [expected], 'route')
    gateways = re.findall(r'^\s*gateway:\s*(\S+)', text, re.M)
    require(len(gateways) == 1, 'gateway')
    return gateways[0]


class Snapshot(NamedTuple):
    boot: str
    index: int
    source: str
    default: str
    scoped: str
    counts: tuple


def snapshot(boot, peer='default'):
    stamp = command('/usr/sbin/sysctl', '-n', 'kern.boottime')
    require(re.match(r'^\{ sec = ' + re.escape(boot) + r', usec = \d+ \}', stamp), 'boot')
    index = socket.if_nametoindex('en1')
    require(index > 0 and index != socket.if_nametoindex('en0'), 'index')
    source = command('/usr/sbin/ipconfig', 'getifaddr', 'en1')
    ip = ipaddress.IPv4Address(source)
    require(any(ip in ipaddress.ip_network(n) for n in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16')),
            'hotspot-address')
    require(source != command('/usr/sbin/ipconfig', 'getifaddr', 'en0'), 'ambiguous-source')
    require(re.search(r'^\s*dhcp_message_type\b[^\n]*\bACK\b',
                      command('/usr/sbin/ipconfig', 'getpacket', 'en1'), re.M), 'dhcp')
    default = route('en0', 'default')
    scoped = route('en1', '-ifscope', 'en1', peer)
    state = command('/usr/bin/osascript', '-l', 'JavaScript', '-e',
                    'ObjC.import("CoreWLAN");var w=$.CWWiFiClient.sharedWiFiClient.interfaceWithName("en1");'
                    '[String(w.powerOn),String(ObjC.unwrap(w.interfaceState)), '
                    'String(ObjC.unwrap(w.wlanChannel.channelNumber))].join(":")')
    require(re.fullmatch(r'true:4:([1-9]|1[0-4])', state), 'association-or-channel')
    counts = counters(command('/usr/sbin/netstat', '-I', 'en1', '-ibn'))
    return Snapshot(stamp, index, source, default, scoped, counts)


def check_socket(sock, before, peer):
    require(sock.getsockopt(socket.IPPROTO_IP, BOUND_IF) == before.index, 'binding')
    require(sock.getsockname()[0] == before.source, 'source')
    require(sock.getpeername() == (peer, 443), 'destination')


def fetch(before, peer):
    context = ssl.create_default_context()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as raw:
        raw.settimeout(10)
        raw.setsockopt(socket.IPPROTO_IP, BOUND_IF, before.index)
        require(raw.getsockopt(socket.IPPROTO_IP, BOUND_IF) == before.index, 'binding')
        raw.bind((before.source, 0))
        raw.connect((peer, 443))
        check_socket(raw, before, peer)
        with context.wrap_socket(raw, server_hostname=HOST) as tls:
            check_socket(tls, before, peer)
            tls.sendall(f'GET {PATH} HTTP/1.1\r\nHost: {HOST}\r\nConnection: close\r\n\r\n'.encode('ascii'))
            with http.client.HTTPResponse(tls) as response:
                response.begin()
                require(response.status == 200, 'https-status')
                body = response.read(4097)
                require(len(body) <= 4096 and b'<body>success</body>' in body.lower(), 'https-content')
                return len(body)


def wifi_peer(initial):
    # The default resolver can return addresses reachable only from en0. Never
    # change the system resolver or count DNS traffic toward the HTTPS proof.
    dns = command('/usr/sbin/ipconfig', 'getoption', 'en1', 'domain_name_server').split()
    require(dns, 'wifi-dns-missing')
    server = ipaddress.IPv4Address(dns[0])
    require(not (server.is_unspecified or server.is_loopback or server.is_multicast
                 or server.is_reserved or server.is_link_local), 'wifi-dns-invalid')
    path = command('/sbin/route', '-n', 'get', '-ifscope', 'en1', str(server))
    require(re.findall(r'^\s*interface:\s*(\S+)', path, re.M) == ['en1'], 'wifi-dns-route')
    answer = command('/usr/bin/dig', '-4', '-b', initial.source, '@'+str(server),
                     '+short', '+time=3', '+tries=2', HOST, 'A')
    for line in answer.splitlines():
        if re.fullmatch(r'[0-9.]+', line):
            address = ipaddress.IPv4Address(line)
            if address.is_global and not address.is_multicast:
                return str(address)
    raise Inconclusive('wifi-dns-no-public-answer')


def measure(boot, confirmed=False):
    require(confirmed is True, 'hotspot-not-confirmed')
    initial = snapshot(boot)
    peer = wifi_peer(initial)
    before = snapshot(boot, peer)
    require(initial[:-1] == before[:-1], 'preflight-changed')
    size = fetch(before, peer)
    after = snapshot(boot, peer)
    require(before[:-1] == after[:-1], 'path-changed')
    rx, tx = (b - a for a, b in zip(before.counts, after.counts))
    require(rx >= size > 0 and tx > 0, 'counter-delta')
    return f'PASS en1 bound=1 source=matched scoped=en1 default=en0 https=200 rx_delta={rx} tx_delta={tx}'


if __name__ == '__main__':
    try:
        require(sys.platform == 'darwin' and os.getuid() != 0 and len(sys.argv) == 3
                and re.fullmatch('[0-9]{10}', sys.argv[1]), 'invocation')
        require(command('/usr/bin/sw_vers', '-buildVersion') == '25G429', 'build')
        print(measure(sys.argv[1], sys.argv[2] == '--confirmed-hotspot'))
    except Inconclusive as error:
        sys.exit('INCONCLUSIVE ' + str(error))
    except subprocess.CalledProcessError as error:
        sys.exit('INCONCLUSIVE collection-' + os.path.basename(error.cmd[0]))
    except (socket.timeout, subprocess.TimeoutExpired):
        sys.exit('INCONCLUSIVE timeout')
    except Exception:
        sys.exit('INCONCLUSIVE collection-or-transport')
