# mac-drive

Reims-Go macOS Tahoe 原生 USB Wi-Fi 与蓝牙实验工程，面向 RTL8188EU 和 BCM920702。这里是可恢复的实验源码，不是正式安装包。

## 从哪里开始

[当前状态与接手入口](HANDOVER.md) · [边界与交付标准](AGENTS.md) · [环境地图](docs/architecture.md) · [技术决策](docs/decisions.md) · [运行](docs/operations.md) · [恢复](docs/recovery.md) · [双设备实测](docs/experiments/native-duo.md)

## 目录

- `docs/`：架构、决策、运行手册、实验报告。
- [无线驱动](drivers/rtl8188eu-airport/README.md)：固定上游版本、源码构建入口和 ABI 检查。
- `tools/lab/`：实验 VM 状态、客体诊断、生命周期入口。
- `tools/opencore/`：固定归档只读检查和独立 OpenCore 构建。
- `tools/isolation/`：离线隔离、引导切换及恢复链核验。
- [Tahoe-Duo](plugins/tahoe-duo/README.md)：Windows USB 直通插件源码和测试。
- `archive/`：历史维护记录和退役路线；不作为当前入口。
- `local/`：本机私有验证材料，永不提交。

## 本地使用

Git 不包含 VM 介质、固件变量、SSH 身份、下载包或本机恢复副本。仅克隆仓库不能接管实验机。

只检查工程：`pwsh -NoProfile -File ./tools/Check-Workspace.ps1`。非本机可用 `-Python` 指定可信 Python 3.13 的完整路径。`-Lab` 仅在本机实验环境完全离线、暂停配置已还原后使用；它不代替[完整恢复链和磁盘验证](docs/recovery.md)。
