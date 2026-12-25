# N0 · 25G429 静态适配证据

2026-12-26。旧 AirPortRTW USB 的 97 个 IO80211 相关导入名只有 31 个匹配。新 RTL8188EAirport v0.9.10 原发行物 949 个导入名缺 3 个，集中在 `IO80211InfraInterface` 的 `setLinkState`、`setLinkStateInternal`、`createLinkQualityMonitor`。采用原仓库的 Tahoe 头，实际只修一处五参数调用。两处 Sequoia 路径保持不变。

本机启动内核集合中三项含表头的槽位 463、464、408，与编译结果相符。六个基类表长相符；四个派生类 51 处按名匹配、212 处对应纯虚槽、8 个析构项单列。发现两个编译单元混用 Intel 同名头导致 stop 定义不一致，统一为 USB 头后消失。68 个编译单元、950 个导入名通过核对。不同参考头对两项返回类型有分歧，候选自身 src 未直接引用；纯虚槽位置不是签名证明，符号匹配也不证明运行时对象布局、硬件或休眠唤醒安全。

依据：[构建与源码变换](../../drivers/rtl8188eu-airport/README.md)。仅在新环境复验后才可产生新候选。
