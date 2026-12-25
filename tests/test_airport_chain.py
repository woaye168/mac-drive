"""Synthetic fixtures, no ioreg, VM, network or physical adapter."""
import copy
import runpy
import unittest
from pathlib import Path

evidence = runpy.run_path(str(Path(__file__).resolve().parents[1]/'tools/guest/airport_chain.py'))['evidence']
kids = 'IORegistryEntryChildren'
dev = {'IOObjectClass': 'IOUSBHostDevice', 'idVendor': 3034, 'idProduct': 33145}
iface = {'IOObjectClass': 'IOUSBHostInterface', 'bConfigurationValue': 1, 'bInterfaceNumber': 0}
wrapper = {'IOObjectClass': 'IOPCIEDeviceWrapper'}
driver = {'IOObjectClass': 'AirportItlwm'}
dev[kids] = [iface]
iface[kids] = [wrapper]
wrapper[kids] = [driver]
driver[kids] = [{'BSD Name': 'en3'}]


class Chain(unittest.TestCase):
    def test_native(self):
        self.assertEqual(evidence([dev]), '0bda:8179/1:0>IOPCIEDeviceWrapper>AirportItlwm>en3')

    def test_unconfirmed(self):
        for roots in ([], [{}], [dev, dev], [dict(dev, idVendor=2652)], [dict(dev, idProduct=8674)]):
            self.assertNotIn('>', evidence(roots))

    def test_no_cross_branch_or_ethernet(self):
        for depth, field, value in [(1,'bConfigurationValue',2),(1,'bInterfaceNumber',1),
                                    (2,'IOObjectClass','RtWlanU'),(3,'IOObjectClass','Other'),
                                    (4,'BSD Name','en0'),(3,kids,[{'BSD Name':'en3'},{'BSD Name':'en4'}])]:
            root = copy.deepcopy(dev)
            target = root
            for _ in range(depth):target=target[kids][0]
            target[field] = value
            self.assertNotIn('>', evidence([root, dict(dev, idVendor=1)]))


if __name__ == '__main__':unittest.main()
