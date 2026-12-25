# macos-tahoe 维护入口（Windows 端）

目标：先蓝牙扫描/连接，再验证 RTL8188EU 联网。触控板是未来需求，不主动接管。用户希望尽量少干预、及时清理测试文件。不要记录密码、令牌或密钥；登录、实物配对和系统授权由用户本人完成。不关闭安全机制，不强停、不在原机上试驱动、不同时启动同身份副本。

- 生产根：`D:\Data\reims-go`。已有 `verify.ps1` 固定指向生产，不用于实验机。原插件 0.2.0 的启动重连默认关，启动事件不等于固件前接入。
- 只读基线：`D:\Reims-Lab\Backup\B0-20261226-0135`，离线 684 文件校验与还原通过。只用于恢复，不直接启动。此后生产盘若变化，不用旧基线覆盖。恢复说明和 SHA256.csv 在该目录。
- 工作副本：`D:\Reims-Lab\P1a\root`。实验共享在该根下的 `shared\macos-tahoe`，不是原机共享。首次启动为原始扩展基线，未添加第三方驱动。仅一套工作副本，结束后核实路径、进程和需要保留的数据再回收，严禁删 B0。独立根不隔离云端写入。
- 每次先用 `pwsh -File .\LabStatus.ps1` 查实际进程和 QMP，不依赖旧 PID、时间戳或 USB 地址。实验 GUI 使用独立 REIMS_GO_DATA_ROOT、REIMS_GO_LOCATION_FILE、XDG 三目录、WebView2 数据目录和临时目录。启动实际引用须全部位于实验根内。不要复制生产插件自动接入。保持 VirtIO en0、Reims 显卡、键鼠和 Guest Tools。
- 蓝牙 0A5C:21E2 固定 xhci.0 端口 6；Wi-Fi 0BDA:8179 固定端口 5。WinUSB 已配置。原 T0：蓝牙 HCI 接口存在但 Mac 选 UART/H4BC；Wi-Fi 配置 1 接口 0 已发布，没有功能驱动。无盘 -S 预演：VID/PID 自动匹配在 prelaunch 未挂接；双重核对唯一设备后按该次 hostbus/hostaddr 直接打开成功，地址绝不能写死。尚未证明实际 macOS 选用 USB HCI。
- 不存储虚拟机密码；优先 SSH 仅宿主回环、限定账号和密钥、验证主机指纹，未配置前不得宣称可用。不要复制个人私钥、保存密码或使用开放的 WebDAV 命令通道。登录自动化不是 SSH 前提。不能证明控制与回退路径时暂停。
- 实验机 SSH：默认状态查询只读。QEMU 进程重建后，如需恢复已获用户授权的临时转发，用 `pwsh -File .\LabStatus.ps1 -EnsureLoopback`。同时比对本机 TCP 监听 PID、地址及 QEMU 转发目标，冲突不覆盖。没有开机任务，不修改防火墙。`True` 仅表示转发存在，不证明登录成功。首次登录由用户在实验 Mac 本地终端核对所选主机公钥指纹，在 Windows 本人终端输入密码；不要禁用主机验证。若重建后指纹变化，先核实实际目标。
- B0 OpenCore.efi 与官方 1.0.8 X64 RELEASE SHA-256 相同；基线检查使用 `Inspect-B0.py`，不针对运行盘。实验端只读摘要工具 `Tahoe-Check.sh` 已在实验机验证。
- 技术交接见生产共享的 Windows-Plan-0101-v2.md、Mac-Review-0101.md、Mac-WiFi-0052.md。蓝牙不猜固件，WiFiBar 不用日常网络密码。常规工作不来回交叉审查。
- 2026-12-26 实验副本 P1a：SSH 别名 `aye-local-mac` 已经严格验证，可用 `pwsh -File .\LabGuest.ps1 -Report bluetooth` 获取脱敏报告；调用前先核实回环端口与主机身份。用户已主动关闭实验机 FileVault、开启自动登录，勿更改。B0 不包含实验机新增的 SSH 授权，不能覆盖工作系统盘。保护实验目录，勿泄露未加密数据。
- T0′：客体 02:50:30.723 枚举 BCM920702，随后仍反复选择 UART/H4BC、地址缺失、BLTH 打开失败。网络 en0 和三项图形扩展正常。`LabStatus.ps1 -AttachBluetooth` 仅从无直通设备状态添加唯一蓝牙；若准备 T1，必须首先确认由独立 `-S` 启动且从未恢复，检查确认端口、VID/PID、QOM、时间后才用 `-ContinueWithBluetooth`。普通查询永不恢复或修改路由。
- T1 提前挂接仍选 UART；T2 加 Lilu 1.7.2 和 BlueToolFixup 2.7.2 后枚举早于 UART 2.577 秒，仍然串口超时。T3 仅追加 `-btlfxboardid`。实验原引导和配套变量保存在 P1a/T2/rollback，T2 引导留在 P1a/T2，T3 前变量在 P1a/T3/pre-T3-vars.fd；不得自动覆盖变量或重置 NVRAM。
- 仅在用户已保存工作、目标和启动周期均核实后请求 macOS 正常关机。请求成功不代表已退出，必须确认 QEMU 和实验 GUI 退出、无残留套接字及 PID 后才能操作引导盘。结束预启动试验要离线运行 `LabPause.py restore` 并复核，避免普通启动一直暂停。
- T3 自动登录和 SSH 成功。USB 传输生效，但连续 130 次读到 21E2 后仍选内部控制器。T3b 在确认缺失后只向 OpenCore NVRAM Add 的 7C436110-AB2A-4BBB-A880-FE41995C9F82 新增 bluetoothExternalDongleFailed（1 字节零）和 bluetoothInternalControllerInfo（14 字节零）。原 WriteFlash 为真，切回旧引导不等于移除已写入的变量。不要重置或覆盖变量。切换前变量留在 P1a/T3b/pre-T3b-vars.fd。
- T3b 固定摘要的离线启动入口 `Start-LabBluetooth.ps1 -Trial T3b` 仅用于已设置 -S 的实验机。再依次运行 LabStatus.ps1（确认 prelaunch）、-AttachBluetooth（确认单设备）、-ContinueWithBluetooth、运行态 -EnsureLoopback，最后 LabGuest.ps1 -Report bluetooth。目标：external-selected、USB、地址有效。2026-12-26 03:34 首次达成，固件 v8718 c4252，蓝牙面板 ScanStarted BT_SUCCESS。扫描启动不等于发现目标或配对成功。未安装固件；勿猜用其他 PID 的固件。
- T3b 已实测音箱连接，A2DP 双声道 44100 Hz，用户确认哔哩哔哩视频声音正常。切入 W1 前已还原临时 -S，T3b 引导留存，配套变量保存在 P1a/W1/pre-W1-vars.fd。不要主动覆盖变量。
- 用户已限定只走原生 AirPort。W1 为历史反例：RtWlanU 1.1.3 创建 en1，但 CoreWLAN 不识别。停止非原生路线，不装管理应用、不做独立连接工具，不把 W1 与 AirPortRTW 同时加载。只读检查 `LabGuest.ps1 -Report airport`。原生验收须确认 0BDA:8179 绑定 AirPortRTW、CoreWLAN 与系统 Wi-Fi 硬件端口对应，苹果菜单可扫描、关联，指定无线接口实际联网且默认 en0、图形和安全状态正常。
- USB 版 v1.0.0 发布包 SHA256 6f0594ffecda669da1d644ca44743f6d8451ed3022ae07d42c399ebdcdded710；内含 AirPortRTW 1.0.2，依赖 IO80211FamilyLegacy 12.0。基础项目 v1.3.1 属 PCIe，不能替代 USB 版。当前未验证保留系统保护的部署方式，不替换系统框架或放宽安全策略。
- 2026-12-26：原生 USB 版所需的 97 个 IO80211 相关导入名在本机 25G429 只有 31 个匹配；启动和系统内核集合复查仍缺 66 个不同名称。不能靠更换依赖名适配。
- W1 正常关机、QEMU 和 Reims-Go 全部退出后，只对唯一 0BDA:8179 发起一次 4 字节 SYS_CFG 读取，结果 Cut 3（D）、非测试芯片，与上游实测修订一致。未写寄存器或下载固件。已离线切回 T3b 引导，OVMF 变量摘要未变，vm.toml 为原始无 -S，实验机保持关机。再次做蓝牙预接入须先按上文离线 arm。
- 后续 04:00 已重新 arm 并启动 T3b 做只读框架验证。原生新候选 zexry619/RTL8188EAirport v0.9.10（提交 1a6941d73d6a2fb36ef92d1141bd7eadeecab823）声明系统 IO80211Family、IOSkywalkFamily 和目标 0BDA:8179。Sequoia 发布包在 25G429 缺 3 个链接名称，不能直接加载。`AirPort-BuildCheck.py` 为临时编译检查，选用 __MAC_26_0 后 68 个编译单元、950 个导入名称均通过静态比对；三处 setLinkState 的第五参数仍为编译占位，禁止部署样本。没有验证运行时 ABI、对象布局、签名、扫描或联网。实验结束仍须离线恢复 -S。
- 后续修正：WCL.cpp 两处四参数调用仅用于 Sequoia，已撤回对它们的临时改动。仅在 AirportItlwm.cpp 的 Tahoe 路径追加第五参数 0，参考 WTLWireless、real88、AirportQCA 同类调用。再次编译通过，950 项匹配。编译器给出 InfraInterface 大小 304 字节，三个关键虚函数含表头的序号 408/463/464 与 25G416 参考头相符。参考项目对 createLinkQualityMonitor 和 setLinkStateInternal 返回类型声明不同；不能等同 25G429 ABI 已验证，仍禁止直接加载。

## 2026-12-26 N1（当前阶段，禁止自动进入 N2）

- 本机对照六个基类及四个前端派生类；修复两个编译单元误用上游 Intel 同名头文件的问题，保留信号换算。仅 `--n1` 构建模式打包本地 ad-hoc 签名候选（不等于 Apple 认证），校正模块版本 0.9.10，USB 仅匹配 0BDA:8179 / 配置 1 / 接口 0。固定包摘要 d8887da3616010809528c3bd3ae9062e7bb4686b0a42fad4dd6e3bf96166cb02；重编译可能产生不同摘要，应重新审查。临时构建内容已清理，包内容保留在 N1 引导中。
- 独立引导 `D:\Reims-Lab\P1a\N1\OpenCore-N1.qcow2`（SHA-256 713b802e922b9575d06803e89d49108fe4cc85532423d843e2f61d8de6e537f6）只比 B0 增加 RTL8188EAirport，MinKernel=MaxKernel=25.6.0。无蓝牙注入，无 -S。旧 W1 入口已移除。首次无外置设备运行使用 `Start-LabBluetooth.ps1 -Trial N1`，监测 `LabStatus.ps1` 与 `LabGuest.ps1 -Report n1`。
- **N1/before 不可当作临时目录清理。** 此处是隔离前实验系统盘、配套 OVMF_VARS.fd、T3b 引导及 checksums.json。当前活动实验盘为独立副本，非后备链。隔离只覆盖三个文件，不隔离网络、云同步或共享目录。不在试验中保存重要新数据。
- 如需整套撤回：先核对实际状态、保存新增用户数据，正常关机且 GUI 和 QEMU 已退出；在引导未改变时可执行 `N1-Isolate.py --verify` 核验底本，不重复 `--stage`。发现哈希不符、占用或残留套接字时停止。经用户确认后才在离线状态逐项留存试验文件，再将原实验三件套作为一致集恢复，不覆盖、不混搭、不重置变量，不用 B0 替代实验系统盘。
- 本次启动 04:30:35，自动登录和 Guest Tools 正常，Metal 3、1920×1080、en0 HTTPS 200。`kmutil showloaded` 未列出新驱动；普通用户 IOKit 目录查询返回 0x1，没有确认匹配规则登记，也不能推断注入失败。N1 仅证明无网卡启动正常，不代表网卡驱动已经加载。N2 需用户明确继续。
