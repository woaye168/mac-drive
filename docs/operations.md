# P1a 运行手册

这是工具说明，不授权操作。以[交接页](../HANDOVER.md)判断暂停与事故状态，以[环境地图](architecture.md)区分生产、封存和实验环境。关机失败、配置未还原或实例不明时，直接看[恢复手册](recovery.md)，不要走启动流程。

## 按需查询

在项目根目录使用 PowerShell 7。Windows Python 3.13 仅借用本机已有解释器，不安装、不改生产目录，不用 `-O`。

```powershell
$py='D:\Data\reims-go\plugins\data\reimscommunity.usb-redir\kit-258986204\Windows-USB\deps\python\python.exe'
```

- 只检查仓库：`./tools/Check-Workspace.ps1`，不加 `-Lab`，不连接实验机。无需为文档修改启动虚拟机。
- 获准核实实验现场后：`./tools/lab/LabStatus.ps1` **不带开关**，读取 QMP 状态。`Offline` 仅表示没找到对应 QEMU，不能代替进程、端口、设备和介质锁检查。其他参数可能改变运行状态。转发存在不代表 SSH 已就绪，握手超时也不等于启动失败；先只读核对原进程和启动周期，不另开实例。
- 客体身份：[GuestIdentity.ps1](../tools/lab/GuestIdentity.ps1) 核对本机 `local/guest.pin`、Windows `known_hosts` 唯一 Ed25519 记录和本机环回端口归属。仅用 `Get-LabGuestIdentity` 返回的选项连接；不自动接受新指纹、复制私钥或改用密码。需要核实变更时，先在已确认的实验 Mac 本地核对主机公钥指纹。
- [LabGuest.ps1](../tools/lab/LabGuest.ps1) 的 `-Report baseline` 查基础状态，`bluetooth` 查控制器、枚举与发现，`airport` 查无线设备链，`n1` 仅用于零实体设备。按实际启动周期取证；客体可能校时，时间变化时核对启动历史或在客体内比较启动会话，不输出身份材料。
- `./tools/lab/LabGuest.ps1 -Report continuity -Minutes 10` 通过同一身份校验读取 [连续互通摘要](../tools/guest/continuity.py)。只查客体本地接口、内建标记、桥接硬件、隔空播放监听及本地 Bonjour 注册，不浏览局域网设备。日志不早于本次启动，只返回固定域名的错误码计数及状态提示，不登录、不输出设备名或原始日志。提示不等同于故障归因；本地注册不代表跨设备可见。

## N5 双设备顺序（仅在获准新实验时）

蓝牙控制器在引导早期选择，Wi-Fi 则需先排除桌面和蓝牙自身故障。因此这几步有顺序依赖，不是每次检查都要执行的固定流程。

1. 已完成[离线检查](recovery.md)，确认活动引导与目标版本相同，无其他实例、残留锁或配置中断；物理可用内存和提交余量均至少 78 GiB。确认两只目标 WinUSB 唯一且正常。不重复隔离、切换、重建恢复点，不从生产 GUI 启动实验目录。
2. 正常配置下用 `& $py -B ./tools/lab/LabPause.py arm` 添加本次临时 `-S`，再用 [Start-Lab.ps1](../tools/lab/Start-Lab.ps1) 的 `-Trial` 指定**已核实的活动版本**。该入口不切换引导。失败保留现场，不重复 arm。
3. 用 [LabStatus.ps1](../tools/lab/LabStatus.ps1) 检查唯一 P1a、`prelaunch`、五介质均在实验根且无后备、零 usb-host、VirtIO 存在。只用 `-AttachBluetooth` 接端口 6；复核唯一外置蓝牙、物理关联、attached 和端口匹配。暂停时尚未分配 USB 地址可能正常。核实后才可 `-ContinueWithBluetooth` 首次恢复 CPU。
4. `running` 后用 `-EnsureLoopback` 建立 `127.0.0.1:22222` 到客体 SSH 的转发；不替换冲突监听。等待桌面，核实 25G429、Darwin 25.6.0、Guest Tools、Reims 三扩展、Metal、en0、安全状态和新增崩溃记录。蓝牙需外置 USB、电源开、地址有效且无异常重枚举。若仅做[原生构建](../drivers/rtl8188eu-airport/README.md)，保持无线网卡未接入。
5. 双设备条件齐备时，使用 `-AttachWifiAfterBluetoothPid` 传入刚核实的 QEMU PID，单次接端口 5。`-AttachWifi` 是单设备入口，不能混用。请求成功不等于已经枚举；只读复查两条路由、attached、portMatch、addressAssigned，等待枚举而非重复接卡。异常停止新操作，不热拔、不强停。

## 证据与退出

- 无线：同一次启动核对 `0bda:8179/1:0 → IOPCIEDeviceWrapper → AirportItlwm → en1`、已加载驱动、Wi-Fi 硬件端口与 CoreWLAN。通过苹果界面扫描、选网，不在聊天、脚本或日志中记录密码或网络身份。
- 流量：仅对已确认获准的网络使用 [Test-WifiPath.ps1](../tools/lab/Test-WifiPath.ps1) 的 `-HotspotConfirmed -BootSeconds <本次实际启动秒数>`。开关是调用者的声明，工具不核验网络归属；仅凭信道、私网地址或自动关联不足以确认，无法确认时不发包。工具只测量，不选网，不改默认路由或系统 DNS；区分首次、恢复后及蓝牙并发时的结果。`INCONCLUSIVE timeout` 不说明具体失败阶段，也不是 USB 停滞证据。
- 蓝牙：区分控制器选中、设备发现、音箱连接、默认输出和播放期间实际输出。历史结果见[双设备对照](experiments/native-duo.md)。
- 退出：确认工作已保存和目标正确，再发一次正常关机请求。等待实际退出，不跳过保存提示；若超时或自动重启，不继续操作。无论结果如何，按[恢复手册](recovery.md)区分保留现场与离线收尾。
