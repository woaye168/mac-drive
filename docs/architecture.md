# 环境地图

Windows x64 → Reims-Go `0.3.2-dev-3b1ec62` → runtime `b179047`，QEMU/WHPX、16 vCPU、64 GiB → macOS Tahoe x86_64。生产与实验都叫 `macos-tahoe`，名字不能证明目标。只允许一个同身份实例。下文路径是本机约定；移动环境前逐项评审，不批量替换前缀。

|用途|本机位置|边界|
|---|---|---|
|工程|`D:\dev_project\dsh\mac-drive`|源码、文档和本地 Git；不存系统盘|
|生产|`D:\Data\reims-go`|不做实验。`shared\macos-tahoe` 中的旧计划和 Mac 报告只作历史参考，不是授权|
|封存 B0|`D:\Reims-Lab\Backup\B0-20261226-0135`|`root`、`SHA256.csv`、`恢复说明.md`，禁止直接启动|
|实验 E|`D:\Reims-Lab\P1a`|`root` 为独立数据根；`local`、`roaming`、`webview`、`tmp` 为 GUI 环境，勿批量清理|
|活动 V|`D:\Reims-Lab\P1a\root\data\reims-ctl\vms\macos-tahoe`|系统盘、引导、固件、配置、运行时 QMP；共享在 `E\root\shared\macos-tahoe`|
|实验回退|`E\N1\before`|系统盘、T3b 引导、配套变量、一致集清单。与 `E\T3b` 的单独引导盘用途不同|
|候选与历史|`E\N1`、`E\T3b`、`E\T2`、`E\T3`、`E\W1`|仅参考已核验版本；保留回退材料，不能用目录名推断正在运行的版本|

E、V 是上述路径缩写，不是盘符。B0 与实验盘同在 D 盘，不是异盘容灾。系统盘独立不代表网络、Apple ID、iCloud、配对及共享写入隔离。实验副本由用户关闭了 FileVault 并启用自动登录，按私密未加密数据保护，勿改变。SSH 别名及私钥由 Windows 用户管理，验签材料见 [运行手册](operations.md)。

USB：虚拟键盘、平板、工具盘分别为 xhci.0 端口 1/2/3；Wi-Fi `0BDA:8179` 端口 5，蓝牙 `0A5C:21E2` 端口 6。外接两设备为 WinUSB，**不要动内置 RZ717**。Reims-GO 插件源码在 [插件工程](../plugins/tahoe-duo/README.md)，生产插件的 `afterStart` 不等于蓝牙 prelaunch。实验不导入生产插件。

版本管理只涵盖工程。`local/windows/` 存本机原始适配器清单、设备绑定的 C 源码和恢复程序；具有驱动写入能力，不能当诊断工具。`local/before-v3/` 为迁移清单和含本机数据的旧源码。`local/releases/` 为插件 0.2.0 发行包，旧 ZIP 在 `archive/superseded-releases/`（[版本与摘要](../manifests/plugin-archives.json)）。它们不随 Git 克隆转移，换机需重新核验授权，不可复用设备唯一标识。`archive/` 中说明与脚本已退役，尤其生产验证脚本会连接生产 QMP，禁止执行。
