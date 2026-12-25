# 技术决策与重新评估条件

|决策|依据和影响|何时重新检查|
|---|---|---|
|使用实验副本，不改生产|引导和首次设备初始化可能造成不可启动；磁盘回退不能撤销云端副作用|生产迁移需独立决策和最新数据备份|
|保留 T3b|[实际蓝牙音频](experiments/bluetooth-T3b.md) 比仅枚举 USB 更强；蓝牙必须在引导前就有实际挂接证据|更换硬件、升级系统或联合引导时复验|
|只走原生 AirPort|[W1](experiments/wifi-W1.md) 创建以太网式接口，CoreWLAN 不识别。仅有 `en1` 不是目标|只能由需求改变重新定义，不因开发困难改验收条件|
|不恢复旧无线框架|[旧 USB 发行物](https://github.com/kodeaqua/AirPort-RTW-USB/releases/tag/v1.0.0) 依赖 IO80211FamilyLegacy，25G429 缺失。不能用同名设备或 PCIe 驱动替代|上游若出现兼容现有安全设置和框架的新原生版本再评估|
|选用 [RTL8188EAirport](https://github.com/zexry619/RTL8188EAirport/releases/tag/v0.9.10) 源码|匹配 0BDA:8179，使用系统 IO80211Family、IOSkywalkFamily。原发行包面向 Sequoia，不能原样视为 Tahoe 版本。详见 [N0](experiments/airport-N0.md)|系统构建、SDK、物理网卡、源码或工具链变化后重新评估，不能直接扩大内核范围|
|先无卡再接硬件|隔离引导问题与硬件初始化问题；[N1](experiments/airport-N1.md) 不是功能验收|观察到实际匹配和稳定运行后再单独做连接、共存及部署评估|
