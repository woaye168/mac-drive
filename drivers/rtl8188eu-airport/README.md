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

`Plan` 仅在内存拼接 `checks/imports.py`、`checks/layout.py`、`build.py`，不连接虚拟机。`patch_review.py` 与[审阅补丁](patches/n1.patch)仅覆盖基础 `adapt()`，不要重复应用。其余变换见 [prepare_sources 和 package_driver](build.py)。[交叉检查](checks/crosscheck.py)的 `--tx-probe` 从固定来源取材，在宿主对照 N2G 与 N2I，不安装、也不代替原生构建和实测。

### 只有已获构建授权、已验证的在线 P1a 上才运行

需要 [SSH 与回环](../../docs/operations.md)、普通用户 aye、目标构建 25G429、x86_64、Apple Command Line Tools、Python 3、curl、可用的 GitHub 出口、未接目标无线网卡。禁用 Python 优化。入口不会开机、装驱动或修改引导。

```powershell
& "$d/Invoke-Build.ps1" -Mode Check
# 需要候选包时，Package 自带编译与检查，不要求重复 Check：
& "$d/Invoke-Build.ps1" -Mode Package
```

`Check` 编译可抛弃样本。`Package` 仅对应历史 N1。`QuietStop`、`InitialPipes`、`TxProbe` 分别生成 N2G、N2H、N2I；N2I 从 N2G 增加采样，不继承 N2H 的首次端点清理。入口检查布局、链接、导入和本地临时签名，仅保留 NetworkController 和配置 1 接口 0 的 0BDA:8179。通过 SSH 传回 ZIP 与 SHA-256，复核后只写 `.work/<驱动版本>-<SHA256>.zip`，拒绝覆盖。客体临时目录在 `/private/tmp`；中断先核查，不按通配符批删。

### 独立 OpenCore 镜像

双设备候选由[构建工具](../../tools/opencore/Build-OpenCore.py)从已核验 T3b 存档组合固定无线包。引导版本与驱动包版本不同；参考[实验对照](../../docs/experiments/native-duo.md)。现有候选不重复生成或切换。新候选需在独立空目录校验驱动、签名资源、配置差异、原有扩展、镜像内容及恢复路径；不能直接覆盖历史摘要或部署。

### 历史 N1 重放（非日常启动步骤）

`& $py -B ./tools/opencore/Build-OpenCore.py --replay-n1` 使用固定 B0 与 N1 存档中嵌入的驱动，在内存中逐字节复核逻辑盘。原 ZIP 已清理，[摘要](../../manifests/artifacts.json)仍保留。重放只证明镜像装配一致，不等于重新编译、加载或硬件验收。历史背景见 [N1 实验记录](../../docs/experiments/airport-N1.md)。
