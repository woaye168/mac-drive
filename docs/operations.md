# 实验机运行手册

从项目根目录用 Windows PowerShell 7 (`pwsh`)。工程检查默认只读。动态状态不从旧记录推断。路径简称见 [架构](architecture.md)，实际阶段和授权见 [交接](../HANDOVER.md)。

## 可在关机时使用的只读入口

```powershell
pwsh -NoProfile -File ./tools/Check-Workspace.ps1
./tools/lab/LabStatus.ps1
$py='D:\Data\reims-go\plugins\data\reimscommunity.usb-redir\kit-258986204\Windows-USB\deps\python\python.exe'
& $py -B ./tools/lab/LabPause.py check
```

`Offline` 仅表示没找到对应 QEMU，不代表 GUI、其他进程或锁已释放。核对 `Get-Process *qemu*,*reims* -ErrorAction Ignore`、实验 V 下的 `qmp.sock`/`qemu.pid`，有残留先调查，不删锁。任何外部实例、身份不明、路径指向生产/B0、备份异常、内存不足均停止。Python 是既有 Windows 3.13 解释器，只借用程序，不写生产目录；不存在时先核实替代环境和脚本路径，不运行安装脚本。禁止 `-O`。

## 仅在下一阶段授权后使用

1. 离线按 [恢复手册](recovery.md) 核验 N1 三件套与活动引导；确认可用物理内存至少 78 GiB。不要重复隔离。用 `./tools/lab/Start-Lab.ps1 -Trial N1` 启动，入口固定独立根、工作目录、QEMU、缓存和 WebView 数据，预览拒绝物理转发，N1 不用 `-S`。不要从生产 GUI 打开实验目录。
2. `./tools/lab/LabStatus.ps1` 应为唯一实验实例，五个介质在实验根、无 backing、零 usb-host、VirtIO 存在。仅当 running 后 `./tools/lab/LabStatus.ps1 -EnsureLoopback` 使该 QEMU 绑定 `127.0.0.1:22222` → `10.0.2.15:22`。端口冲突不替换；退出进程时自动消失。不是 Windows 直连 10.0.2.15。
3. `./tools/lab/LabGuest.ps1 -Report n1` 仅用于无卡状态。SSH 未就绪不等于驱动失败。核对 25G429、25.6.0、自动登录、Guest Tools、Reims 三扩展、Metal、en0、SIP、认证根和系统评估。若启动轮次异常或状态不符，先停止实验，保留脱敏证据。
4. **有 N2 硬件授权且前置条件满足时**，仅一次 `./tools/lab/LabStatus.ps1 -AttachWifi`。该命令只请求接入；随后重新查状态，要求唯一 WinUSB `0BDA:8179`、`xhci.0:5`、attached、portMatch、addressAssigned 均成立，无蓝牙。不要重插同型号设备或连续重试。使用 `./tools/lab/LabGuest.ps1 -Report airport`，不是 `n1`。核对实际 USB 树中的设备 → 接口 0 → IOPCIEDeviceWrapper → AirportItlwm 和对应接口；再对照 `kmutil showloaded`、硬件端口和 CoreWLAN。只出现 `en1` 或 Wi-Fi 图标不算成功。N2 不包含连接真实网络。
5. 后续单独验证苹果菜单扫描、用户本人输入隔离 2.4 GHz WPA2 临时热点密码，再验证目标接口的作用域路由、本地源地址、收发增量和受控 HTTPS 结果。不要删除或替换 en0 默认路由。出现内核崩溃、启动循环、黑屏、网络或工具回归，停止新操作；不要强杀或自动恢复固件。

## 读懂 N2 的只读证据

`-Report n1` 和 `-Report airport` 均输出 `kern.boottime` 和内核版本。不要跨启动拼接。`airport.chain` 只读 IOService 的设备树，按 USB 数值、配置 1、接口 0、包装器、驱动及唯一非 en0 的 BSD 接口逐层匹配，不输出 SSID 或地址。将结果与 `RTL8188EAirport=1`、`airport.hardware-port`、`airport.CoreWLAN` 中同名接口交叉核实。若为空、`unknown`、`unconfirmed`、数量不唯一或系统实际层级有别，记录缺口，不能把推断写成成功。此解析只做过合成测试。`airport` 不发包，不证明联网；N4 的目标接口流量测试需另行设计和授权。

## SSH、关机和 T3b

别名 `aye-local-mac`，用户 `aye`，Windows OpenSSH 与用户现有 Ed25519 密钥。`local/guest.pin` 是只在本机的预核实主机指纹；与 Windows 用户的 `known_hosts` 中 `[127.0.0.1]:22222` 唯一 Ed25519 条目对照，再严格校验连接。若缺失或变化，先在确认的实验 Mac 本地以 `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` 核对，经本人确认才更新本地材料。不得自动信任网络返回值，绝不复制私钥。

关机先保存工作、确认目标和本次启动，再用苹果菜单正常关机，或在已验证会话请求 macOS 正常关机。不要关闭未保存提示。等 QEMU 退出，再按实验 GUI 的完整程序路径核实后正常退出；检测 22222 监听、进程、USB 路由及锁。不能正常退出就保留现场。

T3b 仅在已恢复该套引导且需要蓝牙实验时使用。离线 `LabPause.py arm` → `Start-Lab.ps1 -Trial T3b` → `LabStatus.ps1` 确认 `prelaunch` → `-AttachBluetooth` → 核对唯一蓝牙、attached、端口 6 和 VirtIO → `-ContinueWithBluetooth` → running 后 `-EnsureLoopback` → `LabGuest.ps1 -Report bluetooth`。不得写死物理地址。结束后仅关机且仍为 armed 时 `LabPause.py restore`。这不是 N1/N2 启动流程。
