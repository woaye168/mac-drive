# mac-drive

Reims-Go macOS Tahoe 虚拟机的可恢复外设实验工程。

## 当前目标

在保留 Reims vGPU、Guest Tools、VirtIO `en0`、Windows 宿主和安全保护的前提下，为 RTL8188EU `0BDA:8179` 实现苹果原生 AirPort Wi-Fi。验收必须包括 Apple Wi-Fi 框架识别、菜单扫描、关联和独立流量；模拟以太网、第三方 Wi-Fi 管理应用和独立连接工具不算完成。

Broadcom BCM920702 蓝牙已完成原生扫描、音箱连接和网页视频音频播放验证。

## 从哪里开始

1. 阅读 [`AGENTS.md`](AGENTS.md) 了解项目边界。
2. 阅读 [`HANDOVER.md`](HANDOVER.md) 了解唯一当前状态和下一阶段。
3. 按需阅读 [`docs/architecture.md`](docs/architecture.md)、[`docs/decisions.md`](docs/decisions.md)、[`docs/recovery.md`](docs/recovery.md) 和实验报告。
4. 只读核对真实环境；不要把旧 PID、旧端口或历史报告当成当前状态。

## 目录

- `docs/`：架构、决策、运行手册、实验报告。
- `drivers/rtl8188eu-airport/`：固定上游版本、源码构建入口和 ABI 检查。
- `tools/lab/`：实验 VM 状态、客体诊断、生命周期入口。
- `tools/opencore/`：B0 检查和独立 OpenCore 构建。
- `tools/isolation/`：N1 磁盘隔离及模拟演练。
- `plugins/tahoe-duo/`：Windows USB 直通插件源码和测试。
- `archive/`：历史维护记录和退役路线；不作为当前入口。
- `local/`：本机私有验证材料，永不提交。

## 运行与构建原则

常规脚本默认只读或只在实验目录操作。涉及关机、磁盘替换、USB 接入、固件变量和引导写入时，必须先核对真实目标、离线状态和恢复底本。构建成功、驱动加载、设备枚举和网页可达分别是不同证据，不能互相替代。

本地 Git 只管理工程源码与文档，不含 VM 磁盘、固件变量、设备唯一标识、私钥、日志和下载包；没有配置远程仓库。

迁移前源码标签 `pre-v3`；纯移动提交 `37285f5`。本机完整的 29 项迁移映射和原始文件摘要在 `local/before-v3/migration.json`。新机器不能只靠 Git 恢复 VM 或 SSH 身份。历史插件归档和受保护资产见 [环境地图](docs/architecture.md)。

只检查工程：`pwsh -NoProfile -File ./tools/Check-Workspace.ps1`。非本机可用 `-Python` 指定可信 Python 3.13 的完整路径。`-Lab` 另要求本机离线 N1 环境，仅对照少量元数据，不能代替[回退底本验证](docs/recovery.md)。
