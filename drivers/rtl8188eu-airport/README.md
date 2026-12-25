# RTL8188EAirport · P1a 原生候选构建

上游 [RTL8188EAirport v0.9.10](https://github.com/zexry619/RTL8188EAirport/tree/1a6941d73d6a2fb36ef92d1141bd7eadeecab823) 与 [MacKernelSDK](https://github.com/acidanthera/MacKernelSDK/tree/3f750085caa17ec3a7880f11c11bf4f48cd6a164) 的提交、codeload ZIP 的 SHA-256 和工具链见 [锁定清单](upstream.lock.json)。遵守上游许可和固件分发限制，不打包第三方源码树或向外分发二进制。此目录仅处理原生驱动，不含常驻应用。

从项目根目录，Windows pwsh 7：

```powershell
$d='./drivers/rtl8188eu-airport'
& "$d/Invoke-Build.ps1" -Mode Plan
# 可选：用 Python 3.13 在 Windows 端联网对照固定源补丁（不编译）。
$py='D:\Data\reims-go\plugins\data\reimscommunity.usb-redir\kit-258986204\Windows-USB\deps\python\python.exe'
& $py -B "$d/checks/patch_review.py"
```

`Plan` 只在内存按 `checks/imports.py` → `checks/layout.py` → `build.py` 组合，不连接虚拟机。三个模块是一个程序，不要把最后一个当作独立脚本运行。`patch_review.py` 把锁定源应用 `adapt()` 前后的差异与 [审阅补丁](patches/n1.patch) 比对。补丁用于审计，不要重复应用。变换限 Tahoe 链路五参数调用、USB 前端本地头文件引用、保留 -100 信号换算、打包时修正模块版本。Info.plist 的设备过滤和版本描述由 `package_n1()` 处理，非补丁部分。

### 只有已获构建授权、已验证的在线 P1a 上才运行

需要 [SSH 与回环](../../docs/operations.md)、普通用户 aye、目标构建 25G429、x86_64、Apple Command Line Tools、Python 3、curl、可用的 GitHub 出口、未接目标无线网卡。禁用 Python 优化。入口不会开机、装驱动或修改引导。

```powershell
& "$d/Invoke-Build.ps1" -Mode Check
# 需要候选包时，Package 自带编译与检查，不要求重复 Check：
& "$d/Invoke-Build.ps1" -Mode Package
```

`Check` 编译可抛弃样本。`Package` 用 `__IO80211_TARGET=__MAC_26_0`、AIRPORT_WCL、IO80211FAMILY_V2、x86_64、C++14/C11 与 MacKernelSDK 生成候选，校验布局、链接、加载名称与本地临时签名，仅保留 NetworkController 和配置 1 接口 0 的 0BDA:8179。通过 SSH 传回 ZIP 与 SHA-256，复核后只写 `.work/N1-<SHA256>.zip`，拒绝覆盖。客体临时目录创建在 `/private/tmp`，完成时验证清理；中断应核查遗留，不按通配符批删。已观察 68 个单元、950 个导入名相符，但这不是运行保证。新入口在关机收尾时仅做离线检查，未用它再次上线重编。

### 从候选到独立 OpenCore 镜像

**首选离线复验（已实测）**：`& $py -B ./tools/opencore/Build-OpenCore.py --replay-n1`。它校验封存 B0 和留存 N1 候选的文件及逻辑盘摘要，在内存中读回 N1 的三份驱动文件，使用 B0 重建整个逻辑盘并逐字节比对。预期 `PASS` 和 `2340178dfdaba465ca7eef758aa156d1c22fb3209f8457c5d61fc51ae1b515d8`。不需要原 ZIP、网络或启动 VM，也不写镜像。此测试验证镜像装配，不等于重新编译源码，更不能证明驱动已加载。

现成的 N1 引导足够下次实验，不必重建。历史 ZIP 已清理；原摘要在 [产物记录](../../manifests/artifacts.json)。新 ZIP 可能因时间、链接或签名不同而改变，默认拒绝。只有复核源码、补丁、目标版本、签名、依赖、二进制与配置差异后才能为新版本增设独立候选和新摘要。禁止直接改历史摘要或把新包称为已验收。

仅重建**同一已核验输入**时，准备不存在的私有空目录 `D:\Reims-Lab\P1a\N1\work`，放入完全匹配原摘要的 `N1.zip` 和锁定的 `OpenCore.zip`。用 `& $py -B ./tools/opencore/Build-OpenCore.py N1`，它只读取固定 B0，生成 `N1.raw`、两份 plist 和校验器；不会生成或切换活动盘。随后在该工作目录内使用下列命令，每步确认退出码 0，输出路径必须全新：

```powershell
.\ocvalidate.exe .\B0.plist
.\ocvalidate.exe .\N1.plist
7z t .\N1.raw
$q='D:\Reims-Lab\P1a\root\runtimes\b179047\qemu\bin\qemu-img.exe'
if (Test-Path .\candidate.qcow2) { throw '已存在' }
& $q convert -f raw -O qcow2 .\N1.raw .\candidate.qcow2
& $q check -f qcow2 .\candidate.qcow2
& $q compare -f raw -F qcow2 .\N1.raw .\candidate.qcow2
```

还需独立提取基线与候选 EFI，验证 77 个非配置文件相同，只有一个 Kernel/Add（25.6.0），三份新增文件与 ZIP 逐字节一致。记录版本和差异，人工确定是否进入新的隔离实验。不要上传或启动二进制来代替这些校验。
