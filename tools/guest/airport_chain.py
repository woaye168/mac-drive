"""Local, read-only IOService evidence. No addresses, names of networks or raw dumps."""
import plistlib
import re
import subprocess


def children(node):
    return node.get('IORegistryEntryChildren', [])


def evidence(roots):
    if not isinstance(roots, list) or not roots or not all(isinstance(r, dict) and r.get('IOObjectClass') for r in roots):
        return 'unknown-tree'
    devices = [d for d in roots if d.get('IOObjectClass') == 'IOUSBHostDevice'
               and d.get('idVendor') == 0x0BDA and d.get('idProduct') == 0x8179]
    if len(devices) != 1:
        return 'target-count=' + str(len(devices))
    parent = devices[0]
    for cls in ('IOUSBHostInterface', 'IOPCIEDeviceWrapper', 'AirportItlwm'):
        nodes = [n for n in children(parent) if n.get('IOObjectClass') == cls]
        if cls == 'IOUSBHostInterface':
            nodes = [n for n in nodes if n.get('bConfigurationValue') == 1 and n.get('bInterfaceNumber') == 0]
        if len(nodes) != 1:
            result = 'unconfirmed-at=' + cls
            if cls == 'AirportItlwm' and not nodes and parent.get('CFBundleIdentifier') == 'io.github.zekri.RTL8188EAirport':
                if parent.get('RTL8188E-stage') == 'fail-chip-init':
                    result += ';stage=fail-chip-init'
                    step = parent.get('RTL8188E-init')
                    if step in ('power', 'efuse', 'dma-llt', 'fw-write', 'fw-checksum', 'fw-ready',
                                'fw-io', 'fw-header', 'fw-stale', 'fw-begin', 'efuse-invalid', 'efuse-header', 'efuse-id', 'efuse-io',
                                'fw-bank', 'fw-read', 'fw-block', 'fw-word', 'fw-mcu-io', 'fw-iol', 'mac', 'bb', 'rf', 'config', 'usb-dead'):
                        result += ';init=' + step
                    status = parent.get('RTL8188E-fw-status')
                    if isinstance(status, str) and re.fullmatch(r'[0-9a-f]{2}(/[0-9a-f]{2}){5}', status):
                        result += ';fw=' + status
                    pages = parent.get('RTL8188E-fw-pages')
                    if isinstance(pages, str) and re.fullmatch(r'[0-9a-f]{2}(/[0-9a-f]{2}){4}:[0-9]{1,5}', pages):
                        result += ';pages=' + pages
                    iol = parent.get('RTL8188E-iol')
                    if iol in ('cleared', 'unclear', 'off', 'unknown'):
                        result += ';iol=' + iol
            return result
        parent = nodes[0]
    pending = list(children(parent))
    interfaces = set()
    while pending:
        node = pending.pop()
        if node.get('IOObjectClass') in ('IOUSBHostDevice', 'IOUSBHostInterface'):
            continue
        name = node.get('BSD Name')
        if isinstance(name, str) and re.fullmatch(r'en[1-9][0-9]*', name):
            interfaces.add(name)
        pending.extend(children(node))
    if len(interfaces) != 1:
        return 'driver-observed;bsd-count=' + str(len(interfaces))
    return '0bda:8179/1:0>IOPCIEDeviceWrapper>AirportItlwm>' + interfaces.pop()


if __name__ == '__main__':
    try:
        raw = subprocess.check_output(['/usr/sbin/ioreg', '-a', '-p', 'IOService', '-r', '-c', 'IOUSBHostDevice', '-l', '-w', '0'], timeout=12)
        result = evidence(plistlib.loads(raw))
    except (OSError, subprocess.SubprocessError, ValueError, plistlib.InvalidFileException, AttributeError, TypeError):
        result = 'unknown-collection-failed'
    print('airport.chain=' + result)
