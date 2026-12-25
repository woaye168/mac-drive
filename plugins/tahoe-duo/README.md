# Tahoe 双 USB 直通 0.2.0（测试版）

适配本机 Reims-Go 0.3.2-dev-3b1ec62、Windows x64 和 .NET 10。仅连接 macos-tahoe 的 xhci.0。原生进程通过本地 QMP 控制 USB，要求人工确认权限。无驱动安装或联网下载。

1. 先完成当前实验，避免在测试中途切换。导入 Tahoe-Duo-0.2.0.zip，核对 local.tahoe-duo 和版本后启用，不必卸载旧版。不要同时使用其他直通插件。
2. 蓝牙固定端口 6，Wi-Fi 固定端口 5，旧路由不会强制迁移。可分别连接、释放或一起操作。确认 Windows 无需目标设备后再连接。不会挤占已有端口。
   启动重连逐台勾选，默认关闭，仅响应 Reims-Go 发出的 vm.afterStart，不保证早于 OpenCore，也不是设备插入监听。手动释放不清除偏好。面板每五秒刷新；连接时间仅记录本插件进程观察到的新连接，不推测旧会话。若启动时设备缺失或 QMP 未及时就绪，请稍后手动连接。
3. 在 macOS 的「系统信息 → USB」核对 0A5C:21E2 与 0BDA:8179。QEMU 挂接不保证 macOS 有驱动。请在关机、拔出、禁用或卸载前点「释放两台设备」，刷新核实。连接期间不要换插相同型号设备，按 VID:PID 匹配的路由可能重新捕获同型号设备。
4. 若 QEMU 未发现蓝牙，请先在 Windows 设备管理器查看外接蓝牙的代码 31。不要改动 0A5C:4500 集线器、4502/4503 输入设备或内置蓝牙。网卡可见但接管失败可能是 Windows 功能驱动占用或 libusb 不兼容。插件不自动更换驱动。超时或中断后重新刷新并释放；如 QMP 无响应请正常关闭客户机。

源码包在独立目录解压后，用 PowerShell 在根目录运行（需 .NET 10 SDK，将 $app 设为 Reims-Go 程序完整路径）：

```powershell
dotnet publish src -c Release -o stage020 --no-self-contained -r win-x64 -p:PublishSingleFile=true -p:EnableSingleFileAnalyzer=false
Copy-Item package\plugin.json,package\panel stage020 -Recurse -Force
dotnet run --project tests
& $app plugin pack --out Tahoe-Duo-0.2.0.zip stage020
& $app plugin doctor --json Tahoe-Duo-0.2.0.zip
```

协议参考：https://github.com/Nwflower/reims-go/blob/3b1ec62/pkg/pluginsdk/sdk.go
