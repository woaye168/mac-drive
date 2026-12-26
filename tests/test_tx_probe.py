"""Exercise the injected N2I sampler with mock register reads and two USB pipes."""
from pathlib import Path
import os
import runpy
import subprocess
import tempfile
import unittest


build = runpy.run_path(str(Path(__file__).resolve().parents[1]/'drivers/rtl8188eu-airport/build.py'))

MODEL = r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <map>
#include <string>
// PROBE
enum {R92C_FIFOPAGE=0x204, R92C_RQPN_NPQ=0x214, R92C_TXPAUSE=0x522, R92C_TXDMA_STATUS=0x210};
struct USB {
    LabTxProbe labTx;
    int depth=0, pipes=2;
    bool dead=false, alive=true;
    int txInFlight(){return depth;}
    int txPipeCount(){return pipes;}
    bool isControlDead(){return dead;}
    bool isDeviceAlive(){return alive;}
};
struct Driver {
    struct {USB usb;} fChip;
    int reads=0, failAt=0;
    bool unavailable=false;
    std::map<std::string,std::string> diag;
    void setDiag(const char *key,const char *msg){diag[key]=msg;}
};
int halRead(Driver *d, int reg, uint8_t *out, unsigned len){
    if (++d->reads==d->failAt) return -1;
    const uint8_t fifo[]={12,0,144,0}, npq[]={13,11,0,0}, dma[]={1,2,3,4};
    assert(len==(reg==R92C_TXPAUSE?1:4));
    switch(reg){
    case R92C_FIFOPAGE: if(d->unavailable)std::memset(out,0xea,4);else std::memcpy(out,fifo,4);break;
    case R92C_RQPN_NPQ: std::memcpy(out,npq,4);break;
    case R92C_TXPAUSE: *out=0;break;
    case R92C_TXDMA_STATUS: std::memcpy(out,dma,4);break;
    default: assert(false);
    }
    return 0;
}
void watchdog(Driver *me){
    // SNAPSHOT
}
int main(){
    Driver d; auto &usb=d.fChip.usb;auto &p=usb.labTx;
    p.opened();usb.dead=true;watchdog(&d);usb.dead=false;usb.alive=false;watchdog(&d);
    usb.alive=true;usb.pipes=1;watchdog(&d);assert(!d.reads && d.diag.empty());usb.pipes=2;
    p.submit(0);p.complete(0,true);p.submit(1);p.complete(1,false);p.submit(3);p.complete(3,true);
    watchdog(&d);assert(d.diag["RTL8188E-tx-usb"]=="epoch=1 depth=0 p0=1/1/0 p1=1/0/1");
    assert(d.diag["RTL8188E-tx-first"]=="epoch=1 depth=0 free=12/0/11/144 pause=00 dma=04030201");
    usb.depth=10;
    for(int i=0;i<20;++i){p.complete(1,true);watchdog(&d);}
    assert(d.reads==4);watchdog(&d);assert(d.reads==4);watchdog(&d);assert(d.reads==8);
    for(int i=0;i<100;++i)watchdog(&d);
    assert(d.reads==8);auto saved=d.diag.at("RTL8188E-tx-blocked");
    usb.depth=0;p.opened();watchdog(&d);assert(d.reads==12 && d.diag.at("RTL8188E-tx-blocked")==saved);
    assert(d.diag.at("RTL8188E-tx-reopen").find("epoch=2 depth=0")==0);
    for(int n=1;n<=4;++n){Driver bad;bad.failAt=n;bad.fChip.usb.labTx.opened();watchdog(&bad);watchdog(&bad);
        assert(bad.reads==n && bad.diag.at("RTL8188E-tx-first")=="epoch=1 unavailable");}
    Driver invalid;invalid.unavailable=true;invalid.fChip.usb.labTx.opened();watchdog(&invalid);
    assert(invalid.reads==1 && invalid.diag.at("RTL8188E-tx-first")=="epoch=1 unavailable");
}
'''


class TxProbe(unittest.TestCase):
    def test_actual_sampler(self):
        snapshot=build['tx_snapshot_source']()
        self.assertNotIn('halWrite',snapshot)
        self.assertNotIn('halRead',build['tx_probe_source']())
        src=MODEL.replace('// PROBE',build['tx_probe_source']()).replace('// SNAPSHOT',snapshot)
        with tempfile.TemporaryDirectory() as tmp:
            w=Path(tmp)
            (w/'probe.cpp').write_text(src,encoding='utf-8')
            exe=w/('probe.exe' if os.name=='nt' else 'probe')
            subprocess.run(['g++','-std=c++14','-Wall','-Wextra','-Werror','probe.cpp','-o',str(exe)],
                           cwd=w,timeout=30,check=True)
            subprocess.run([str(exe)],cwd=w,timeout=5,check=True)
