"""Synthetic evidence only. No guest, DNS, USB or network access."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch, MagicMock

spec = importlib.util.spec_from_file_location('proof', Path(__file__).resolve().parents[1]/'tools/guest/wifi_proof.py')
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)
START = p.Snapshot('boot', 7, 'source', 'normal', 'wireless', (100, 200))
END = START._replace(counts=(700, 500))


class WifiProof(unittest.TestCase):
    def run_case(self, after=END, before=START):
        with patch.object(p, 'wifi_peer', return_value='1.1.1.1'), \
             patch.object(p, 'snapshot', side_effect=[START, before, after]), \
             patch.object(p, 'fetch', return_value=68) as fetch:
            self.fetch = fetch
            return p.measure('boot', True)

    def test_confirmation_before_collection(self):
        with patch.object(p, 'snapshot') as snapshot:
            with self.assertRaises(p.Inconclusive):
                p.measure('boot')
            snapshot.assert_not_called()

    def test_wifi_dhcp_dns_not_default(self):
        with patch.object(p, 'command', side_effect=['10.0.1.1', 'interface: en1',
                                                    'cdn.example.\n1.1.1.1']) as cmd:
            self.assertEqual(p.wifi_peer(START), '1.1.1.1')
            self.assertEqual(cmd.call_args_list[0].args[1:], ('getoption','en1','domain_name_server'))
            self.assertEqual(cmd.call_args.args[:5], ('/usr/bin/dig','-4','-b',START.source,'@10.0.1.1'))

    def test_dns_fail_closed(self):
        for answers in ([''], ['127.0.0.1'], ['10.0.1.1', 'interface: en0'],
                        ['10.0.1.1', 'interface: en1', '10.0.1.2\n224.0.0.1']):
            with self.subTest(answers=answers), patch.object(p, 'command', side_effect=answers), \
                 self.assertRaises(p.Inconclusive):
                p.wifi_peer(START)

    def test_consistent(self):
        report = self.run_case()
        self.assertIn('rx_delta=600 tx_delta=300', report)
        self.assertNotIn('1.1.1.1', report)
        self.assertNotIn('wireless', report)

    def test_path_change_and_stale_counters(self):
        for key in START._fields[:-1]:
            with self.subTest(key=key), self.assertRaises(p.Inconclusive):
                self.run_case(END._replace(**{key: 'changed'}))
        for counts in ((100, 300), (101, 300), (99, 300), (700, 200), (700, 0)):
            with self.subTest(counts=counts), self.assertRaises(p.Inconclusive):
                self.run_case(END._replace(counts=counts))
        with self.assertRaises(p.Inconclusive):
            self.run_case(before=START._replace(scoped='normal'))
        self.fetch.assert_not_called()

    def test_link_row_only(self):
        header = 'Name Mtu Network Address Ipkts Ierrs Ibytes Opkts Oerrs Obytes Coll\n'
        row = 'en1 1500 <Link#7> local 10 0 500 20 0 600 0\n'
        self.assertEqual(p.counters(header + row + 'en1 1500 subnet local 2 0 6 4 0 8 0'), (500, 600))
        for wrong in (row*2, row.replace('en1', 'en0'), row.replace('500', '-'), ''):
            with self.assertRaises(p.Inconclusive):
                p.counters(header + wrong)

    def test_binding_mismatch_prevents_connect(self):
        with patch.object(p.socket, 'socket') as make, patch.object(p.ssl, 'create_default_context'):
            raw = make.return_value.__enter__.return_value
            raw.getsockopt.return_value = 8
            with self.assertRaises(p.Inconclusive):
                p.fetch(START, 'peer')
            raw.connect.assert_not_called()

    def test_https_exchange(self):
        with patch.object(p.socket, 'socket') as make, patch.object(p.ssl, 'create_default_context') as context, \
             patch.object(p.http.client, 'HTTPResponse') as response:
            raw = make.return_value.__enter__.return_value
            wrap = context.return_value.wrap_socket
            tls = wrap.return_value.__enter__.return_value
            for sock in (raw, tls):
                sock.getsockopt.return_value = START.index
                sock.getsockname.return_value = (START.source, 1234)
                sock.getpeername.return_value = ('peer', 443)
            reply = response.return_value.__enter__.return_value
            body = b'<HTML><BODY>Success</BODY></HTML>'
            reply.status = 200
            reply.read.return_value = body
            self.assertEqual(p.fetch(START, 'peer'), len(body))
            raw.setsockopt.assert_called_once_with(p.socket.IPPROTO_IP, p.BOUND_IF, START.index)
            raw.bind.assert_called_once_with((START.source, 0))
            raw.connect.assert_called_once_with(('peer', 443))
            wrap.assert_called_once_with(raw, server_hostname=p.HOST)
            response.assert_called_once_with(tls)
            for status, data in ((302, body), (200, b'<body>Login</body>'), (200, body + b'x'*4096)):
                reply.status = status
                reply.read.return_value = data
                with self.subTest(status=status, length=len(data)), self.assertRaises(p.Inconclusive):
                    p.fetch(START, 'peer')
            tls.sendall.reset_mock()
            wrap.side_effect = p.ssl.SSLCertVerificationError()
            with self.assertRaises(p.ssl.SSLCertVerificationError):
                p.fetch(START, 'peer')
            tls.sendall.assert_not_called()

    def test_scoped_route_rejects_fallback(self):
        with patch.object(p, 'command', return_value='gateway: test\n  interface: en0'):
            with self.assertRaises(p.Inconclusive):
                p.route('en1', '-ifscope', 'en1', 'default')

    def test_snapshot_uses_current_boot_and_association(self):
        def collect(*args):
            name = args[0].split('/')[-1]
            if name == 'ipconfig':
                if args[1] == 'getpacket':
                    return 'dhcp_message_type (uint8): ACK 0x5'
                return '10.0.1.2' if args[2] == 'en1' else '10.0.2.2'
            if name == 'route':
                interface = 'en1' if '-ifscope' in args else 'en0'
                return 'gateway: test\n  interface: ' + interface
            return {'sysctl': '{ sec = 1234567890, usec = 67 } test', 'osascript': self.state,
                    'netstat': 'Name Mtu Network Address Ibytes Obytes\nen1 1500 <Link#7> local 100 200'}[name]
        with patch.object(p, 'command', side_effect=collect), \
             patch.object(p.socket, 'if_nametoindex', side_effect={'en0': 2, 'en1': 7}.__getitem__):
            self.state = 'true:4:6'
            self.assertEqual(p.snapshot('1234567890').counts, (100, 200))
            with self.assertRaises(p.Inconclusive):
                p.snapshot('1234567891')
            for self.state in ('false:0:6', 'true:2:6', 'true:4:36'):
                with self.assertRaises(p.Inconclusive):
                    p.snapshot('1234567890')

    def test_wrong_egress_or_peer(self):
        sock = MagicMock()
        sock.getsockopt.return_value = 7
        sock.getsockname.return_value = ('source', 1234)
        sock.getpeername.return_value = ('peer', 443)
        p.check_socket(sock, START, 'peer')
        for method, value in [('getsockname', ('other', 1234)), ('getpeername', ('other', 443)), ('getsockopt', 9)]:
            with patch.object(sock, method, return_value=value), self.assertRaises(p.Inconclusive):
                p.check_socket(sock, START, 'peer')
