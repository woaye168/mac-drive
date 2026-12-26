# 环境地图

Windows x64 → Reims-Go `0.3.2-dev-3b1ec62` → runtime `b179047`，QEMU/WHPX、16 vCPU、64 GiB → macOS Tahoe x86_64。生产与实验都叫 `macos-tahoe`，名字不能证明目标。只允许一个同身份实例。下文路径是本机约定；移动环境前逐项评审，不批量替换前缀。

|用途|本机位置|边界|
|---|---|---|
|工程|`D:\dev_project\dsh\mac-drive`|源码、文档和本地 Git；不存系统盘|
|生产|`D:\Data\reims-go`|不做实验。`shared\macos-tahoe` 中的旧计划和 Mac 报告只作历史参考，不是授权|
|封存 B0|`D:\Reims-Lab\Backup\B0-20261226-0135`|`root`、`SHA256.csv`、`恢复说明.md`，禁止直接启动|
|实验 E|`D:\Reims-Lab\P1a`|`root` 为独立数据根；`local`、`roaming`、`webview`、`tmp` 为 GUI 环境，勿批量清理|
|活动 V|`D:\Reims-Lab\P1a\root\data\reims-ctl\vms\macos-tahoe`|系统盘、引导、固件、配置、运行时 QMP；共享在 `E\root\shared\macos-tahoe`|
|配套恢复集|`E\N1\before`、`E\N2\before`、`E\N5A\before`|分别保存 T3b、N1、N2G 的系统盘、引导、固件变量及清单；目录名表示下一阶段，不是其中的版本|
|引导归档|`E\<版本>\OpenCore-<版本>.qcow2`、`previous.qcow2`|前者是候选，后者若存在仅为切换前的引导；两者都不能单独还原系统与变量。摘要见[产物清单](../manifests/artifacts.json)|
|临时启动保护|`E\t1-original.toml`|仅供离线核验与还原 `-S`。不能当缓存清理。中断处置见[恢复手册](recovery.md)|

E、V 是上述路径缩写，不是盘符。B0 与实验盘同在 D 盘，不是异盘容灾。任何恢复集只反映保存时的数据，不含后续用户变更；正式迁移另需最新的生产恢复点。系统盘独立不代表网络、Apple ID、iCloud、配对及共享写入隔离。实验副本由用户关闭了 FileVault 并启用自动登录，按私密未加密数据保护，勿改变。SSH 别名及私钥由 Windows 用户管理，验签材料见[运行手册](operations.md)。

## 实验版本和 USB 接入

P1a 是实例，T3b 是蓝牙成功基线，N2G/H/I 是无线包，N5 系列是组合引导。[构建入口](../tools/opencore/Build-OpenCore.py)定义组合；版本号不代表成熟度，结果见[同次启动证据](experiments/native-duo.md)。

| 引导 | 组合 | 用途 |
|---|---|---|
| N5A | T3b + N2G | 双设备共存基线 |
| N5B | T3b + N2H | 初次打开 USB 端点的对照 |
| N5C | T3b + N2I | 发送完成及芯片状态诊断 |

虚拟键盘、平板、工具盘分别使用 xhci.0 端口 1/2/3；Wi-Fi `0BDA:8179` 端口 5，蓝牙 `0A5C:21E2` 端口 6。外置两设备为 WinUSB，**不要动内置 RZ717**。实验在首次恢复 CPU 前挂蓝牙、桌面就绪后接无线；Windows [Tahoe-Duo 插件](../plugins/tahoe-duo/README.md)的 `vm.afterStart` 不保证这个顺序。实验不导入生产插件，实验 SSH 不是正式产品依赖。

## 不随 Git 转移的材料

`.work` 保存本机构建包和参考源码。`duo-13.ps1` 是某轮启停、身份与介质检查的临时封装，`duo-watch-12.py` 是匿名队列采样参考；不要直接沿用旧执行参数。正式入口见[运行手册](operations.md)，公开输入与工具链见[构建说明](../drivers/rtl8188eu-airport/README.md)。迁移前标签 `pre-v3`，纯移动提交 `37285f5`，本机映射在 `local/before-v3/migration.json`。

版本管理只涵盖工程。`local/windows/` 存本机原始适配器清单、设备绑定的 C 源码和恢复程序；具有驱动写入能力，不能当诊断工具。`local/before-v3/` 为迁移清单和含本机数据的旧源码。`local/releases/` 为插件 0.2.0 发行包，旧 ZIP 在 `archive/superseded-releases/`（[版本与摘要](../manifests/plugin-archives.json)）。它们不随 Git 克隆转移，换机需重新核验授权，不可复用设备唯一标识。`archive/` 中说明与脚本已退役，尤其生产验证脚本会连接生产 QMP，禁止执行。
