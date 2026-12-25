# 当前检查点：N1 结束，N2 未授权

最后核验：2026-12-26 04:50（UTC+8），Windows `D:\dev_project\dsh\mac-drive`。**已正常关机，恢复工作不等于立即开机。** 这是一条带时间的观察，重开后以只读检查为准。这里是唯一当前状态；旧报告和清单只记录历史。

## 现在能确定什么

- [T3b 蓝牙](docs/experiments/bluetooth-T3b.md)：系统识别外置控制器、扫描、连接音箱；用户确认播放哔哩哔哩视频有正常声音。成功引导和配套盘保留，**不是当前引导**。
- [N1](docs/experiments/airport-N1.md)：在独立副本上，用含 `io.github.zekri.RTL8188EAirport` 0.9.10 的候选镜像，无外置 USB 启动成功。macOS 26.7.4 / 25G429 / Darwin 25.6.0；自动登录、Guest Tools、Metal 3、en0 HTTPS 200 正常。N1 不含蓝牙扩展。
- **未证明**驱动注入、匹配注册或加载：已加载清单为 0；普通用户目录查询返回 0x1；CoreWLAN 无接口。不是已证实失败，也不能说一定等待插卡。实体 RTL8188EU Cut D 未在 N1 接入；原生扫描、关联、联网、双设备共存均未验收。
- 04:49 N1 正常关机，QEMU、实验 GUI 和 22222 监听退出。两只外置 WinUSB 状态 OK，内置 WLAN Up、蓝牙 OK。N1 两个 QCOW2 离线检查通过、无 backing；`vm.toml` 已恢复无 `-S`。B0 684 项及 `N1/before` 三件套通过校验。

## 从哪里继续

1. 在项目根目录运行 `pwsh -NoProfile -File ./tools/Check-Workspace.ps1` 和 `pwsh -NoProfile -File ./tools/lab/LabStatus.ps1`。仅为初筛。确认关机后按 [恢复手册](docs/recovery.md) 核对 `-Lab` 小文件、`--verify` 三件套、双盘 `info` 与 `check` 及内存余量，不能用初筛代替。不要重新 `--stage`，不调用旧生产脚本。
2. **N1 的授权仅覆盖已经结束的无卡实验。下一步 N2 需要用户明确同意接入实体网卡。** 未获同意只做盘点。生产部署、恢复写入、清除底本均未授权。没有需要用户立即准备的热点或密码。
3. 授权后按 [运行手册](docs/operations.md) 从当前 N1 复启，先复核无卡健康，再仅接 `0BDA:8179` 至 `xhci.0:5`。在同一启动周期核实 USB → 原生驱动匹配 → Apple 无线接口；出现卡死、崩溃、显卡或默认路由回归就停止，不强杀。N3 菜单扫描、N4 热点和无线独立流量、N5 与蓝牙共存、N6 正式部署是后续目标。

## 资产与证据

实验根 `D:\Reims-Lab\P1a`，活动实例在 `root`；`N1\before` 是唯一与 N1 隔离前数据配套的恢复底本，约 41.25 GiB，**不是缓存**。B0 没有实验 SSH 授权，不能覆盖实验盘。目录、SSH 前提及边界见 [架构](docs/architecture.md)。[构建与补丁](drivers/rtl8188eu-airport/README.md) · [技术决策](docs/decisions.md) · [不可变摘要](manifests/artifacts.json)。

下一次改变阶段时替换本页的当前事实、时间、未决项和授权状态；历史结果写入独立实验记录，禁止把预计结果写成完成。

**可接手不等于仅靠 Git 就能接管机器。** 请另核实 E、B0、工具链、本机 `local/guest.pin`、SSH 授权及实物。历史 N1 ZIP 已清理，仍能用留存引导在内存重放逻辑盘；没有再次在线重编、实盘整套回退、N2 真实设备树或 N4 无线流量验证。参见 [交接验收](docs/handoff-audit.md)。
