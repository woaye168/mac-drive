// Host-only model. The test driver supplies the actual generated controller methods.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#define AIRPORT_WCL 1
#define __PRIVATE_SPI__ 1
#define __IO80211_TARGET 26
#define __MAC_26_0 26
#define OSDynamicCast(T,x) static_cast<T *>(x)
#define OSSafeReleaseNULL(x) ((x)=nullptr)
#define XYLog(...) ((void)0)
using UInt32=uint32_t; using UInt64=uint64_t; using IOReturn=int;
using thread_call_param_t=void *;
enum IO80211LinkState { kIO80211NetworkLinkDown, kIO80211NetworkLinkUp };
enum { kIOReturnSuccess, kIOReturnNotReady, kIONetworkLinkValid=2,
       kIONetworkLinkActive=4, kIONetworkLinkNoNetworkChange=8,
       IEEE80211_NODE_HT=1, IEEE80211_NODE_HT_SGI20=2, IEEE80211_NODE_HT_SGI40=4,
       IEEE80211_CHAN_WIDTH_40=40, APPLE80211_M_LINK_CHANGED,
       APPLE80211_M_BSSID_CHANGED, APPLE80211_M_SSID_CHANGED };
struct OSObject {};
struct IOService : OSObject {};
struct IONetworkMedium {};
struct OSData {};
struct _ifnet { int if_snd; };
struct ieee80211_node { int ni_flags, ni_chw; };
struct ieee80211com {
    struct { _ifnet ac_if; } ic_ac;
    ieee80211_node *ic_bss=nullptr;
    int ic_mgtq=0, ic_deauth_reason=0;
};
struct IOSkywalkNetworkInterface { struct RegistrationInfo {}; };
struct IOSkywalkEthernetInterface { struct RegistrationInfo {}; };
struct Registration { void *fRegistrationInfo=this; };
static int late, updates, freed, disabled, detached, released;
static void IOFree(void *p, unsigned) { assert(p); ++freed; }
static void ether_ifdetach(_ifnet *) {}
static void ifq_flush(int *) {}
static void mq_purge(int *) {}
static bool thread_call_enter1(void *,void *) { assert(false); return false; }
static bool thread_call_cancel(void *) { return false; }
struct Timer { void cancelTimeout() {} void disable() {} };
struct IONetworkInterface {
    void startOutputThread() {} void stopOutputThread() {} void flushOutputQueue() {}
    void setLinkState(IO80211LinkState) {}
};
struct AirportItlwmSkywalkInterface {
    Registration a,b;
    Registration *mExpansionData=&a,*mExpansionData2=&b;
    bool stopped=false;
    void stopWCL() { stopped=true; }
    void setLinkState(IO80211LinkState,int,bool,int,int) {
        ++updates;
        if (stopped || !a.fRegistrationInfo || !b.fRegistrationInfo) ++late;
    }
    void handleWCLLink(bool) {} void setRunningState(bool) {}
    void postMessage(int,void *,int,bool) {}
};
struct AirportItlwm;
struct Hal {
    ieee80211com ic{};
    AirportItlwm *controller;
    ieee80211com *get80211Controller() { return &ic; }
    void disable(IONetworkInterface *);
    void detach(void *) { assert(disabled==1); ++detached; }
};
using Action=IOReturn (*)(OSObject *,void *,void *,void *,void *);
struct Gate {
    OSObject *owner;
    bool onThread() const { return false; }
    bool inGate() const { return false; }
    void runAction(Action action,void *a,void *b) { action(owner,a,b,nullptr,nullptr); }
    void runAction(Action action,OSObject *target,void *a,void *b,void *c,void *d) {
        action(target,a,b,c,d);
    }
};
struct Base : IOService {
    void stop(IOService *) {}
    bool setLinkStatus(UInt32,const IONetworkMedium *,UInt64,OSData *) { return true; }
};
struct AirportItlwm : Base {
    using super=Base;
    Gate gate{this}; Hal hal{{},this}; IONetworkInterface bsd;
    AirportItlwmSkywalkInterface net;
    AirportItlwmSkywalkInterface *fNetIf=&net;
    IONetworkInterface *bsdInterface=&bsd;
    Hal *fHalService=&hal;
    Timer timer,*scanSource=&timer,*watchdogTimer=&timer;
    Gate *linkQueue=&gate;
    void *linkStateThreadCall=nullptr,*pciNub=nullptr;
    UInt32 currentStatus=0;
    bool stoppingLinks=false;
    bool linksStopping() const { return __atomic_load_n(&stoppingLinks,__ATOMIC_ACQUIRE); }
    void retain() { assert(false); } void release() { assert(false); }
    void stopLinkUpdates(); void deferLinkUpdate(void *);
    Gate *getCommandGate() { return &gate; }
    Gate *getWorkQueue() { return &gate; }
    void stop(IOService *);
    void disableAdapter(IONetworkInterface *);
    void detachInterface(AirportItlwmSkywalkInterface *,bool) {}
    void releaseAll() { assert(detached==1); ++released; }
    bool setLinkStatus(UInt32,const IONetworkMedium * = nullptr,UInt64 = 0,OSData * = nullptr);
    static int setLinkStateGated(OSObject *,void *,void *,void *,void *);
};
void Hal::disable(IONetworkInterface *) {
    ++disabled;
    // The synchronous net80211 link-down callback seen in the guest panic.
    controller->setLinkStatus(kIONetworkLinkValid);
}
#include "controller_methods.inc"
int main() {
    for (bool connected : {false,true}) {
        AirportItlwm controller;
        late=updates=freed=disabled=detached=released=0;
        assert(controller.setLinkStatus(kIONetworkLinkValid | kIONetworkLinkActive));
        assert(controller.setLinkStatus(kIONetworkLinkValid));
        assert(updates==2 && !late);
        if (connected) controller.setLinkStatus(kIONetworkLinkValid | kIONetworkLinkActive);
        const int before=updates;
        controller.stop(nullptr);
        assert(freed==2 && disabled==1 && detached==1 && released==1);
        const int expected=connected && !FIXED ? 1 : 0;
        assert(late==expected && updates-before==expected);
        std::printf("%s connected=%d late link publications=%d\n",FIXED?"N2G":"N2F",connected,late);
    }
}
