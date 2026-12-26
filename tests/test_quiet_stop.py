"""Exercise the generated link worker with a deterministic scheduler, no guest or USB."""
from pathlib import Path
import os
import runpy
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKER = runpy.run_path(str(ROOT/'drivers/rtl8188eu-airport/build.py'))['link_worker']()

STUBS = r'''
#include <cassert>
#include <cstdint>
using thread_call_param_t = void *;
using IOReturn = int;
const int kIOReturnSuccess = 0;
struct OSObject {};
using Action = int (*)(OSObject *, void *, void *, void *, void *);
struct Queue {
    bool held = false;
    void (*beforeGate)() = nullptr;
    bool inGate() { return held; }
    void runAction(Action fn, OSObject *obj, void *a, void *b, void *c, void *d) {
        assert(!held);
        if (beforeGate) { auto cb = beforeGate; beforeGate = nullptr; cb(); }
        held = true;
        fn(obj, a, b, c, d);
        held = false;
    }
};
struct Call { bool pending = false; void *state = nullptr; };
bool thread_call_enter1(Call *p, void *state) {
    bool old = p->pending;
    p->pending = true; p->state = state; return old;
}
bool thread_call_cancel(Call *p) {
    bool old = p->pending; p->pending = false; return old;
}
struct AirportItlwm : OSObject {
    int refs = 1, notifications = 0;
    Queue queue;
    Queue *linkQueue = &queue;
    Call call;
    Call *linkStateThreadCall = &call;
    void retain() { assert(refs > 0); ++refs; }
    void release() { assert(refs > 0); --refs; }
    bool stoppingLinks = false;
    bool linksStopping() const { return __atomic_load_n(&stoppingLinks, __ATOMIC_ACQUIRE); }
    void stopLinkUpdates();
    void deferLinkUpdate(void *);
    static int setLinkStateGated(OSObject *o, void *, void *, void *, void *) {
        auto self = static_cast<AirportItlwm *>(o);
        assert(self->refs && self->queue.held);
        if (!self->linksStopping()) ++self->notifications;
        return 0;
    }
};
'''

CASES = r'''
AirportItlwm *active;
void teardown() {
    active->queue.held = true;
    active->stopLinkUpdates();
    active->deferLinkUpdate(nullptr); // synchronous HAL disable re-entry
    active->stopLinkUpdates();       // releaseAll follows stop
    active->release();               // provider drops its reference
    active->queue.held = false;
}
int main() {
    for (int scenario = 0; scenario < 5; ++scenario) {
        AirportItlwm obj; active = &obj;
        obj.deferLinkUpdate(&obj);
        obj.deferLinkUpdate(nullptr);
        assert(obj.refs == 2 && obj.call.pending && !obj.call.state);
        if (scenario == 0) { obj.stopLinkUpdates(); obj.release(); }
        else {
            obj.call.pending = false; // dispatcher dequeued; owner still retained
            if (scenario == 1) teardown();
            if (scenario == 2) obj.queue.beforeGate = teardown;
            if (scenario == 3) { obj.deferLinkUpdate(&obj); teardown(); }
            handleLinkStateThread(&obj, nullptr);
            if (scenario == 4) teardown();
        }
        assert(!obj.call.pending && obj.refs == 0);
        assert(obj.notifications == (scenario == 4 ? 1 : 0));
    }
}
'''


class QuietStop(unittest.TestCase):
    def test_generated_worker(self):
        with tempfile.TemporaryDirectory() as temp:
            w = Path(temp)
            (w/'model.cpp').write_text(STUBS + WORKER + CASES, encoding='utf-8')
            exe = w/('model.exe' if os.name == 'nt' else 'model')
            subprocess.run(['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', 'model.cpp', '-o', str(exe)], cwd=w, check=True, timeout=30)
            subprocess.run([str(exe)], cwd=w, check=True, timeout=5)


if __name__ == '__main__':
    unittest.main()
