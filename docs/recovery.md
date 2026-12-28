# 恢复手册：先识别受影响资产

> **2026-12-28 更新：** P1a、各阶段恢复集和 `Wireless-Prep` 已删除。下文依赖 E、V 或原机无线回退原件的步骤仅供查阅，不能执行。B0 保持封存，不可替代这些回退集。先查[当前交接状态](../HANDOVER.md)。

下文 E、V 见 [环境地图](architecture.md)。本页说明恢复决策，不授权恢复写入。先保留当前数据并确认目标；不强制关机、不在运行中写盘、不用旧快照覆盖新数据。

## 关机失败或状态不明

以[交接页](../HANDOVER.md)确认是否允许继续。恢复工作后先用不带开关的 [LabStatus.ps1](../tools/lab/LabStatus.ps1) 和宿主进程路径、启动时间核对身份。QEMU 进程不变不等于客体没有重启。在线或不明时不执行离线命令，不另启副本，不强停、热拔、删锁或反复关机。

正常关机失败由用户决定处置；此前其他事故的许可不沿用。若明确批准先关无线方案，确认工作已保存，用苹果原生界面关闭 Wi-Fi。仅在同一启动内复核电源 Off、CoreWLAN `false:0`、en1 inactive 且无 IPv4、默认 en0 后，尝试一次正常关机。新异常或保存提示立即停下，不绕过提示。已关机则跳过请求。

## 离线复查与暂停参数收尾

确认 QEMU 已退出，按完整路径核实并正常关闭对应实验 GUI。确认 Reims/QEMU 进程、22222 监听、`qmp.sock`、`qemu.pid` 和介质锁已释放，两只设备已回到宿主。异常先调查，不手删标记。

**配置还原是写操作。** 完全离线后，按[运行手册](operations.md)设置 `$py`，运行 `& $py -B ./tools/lab/LabPause.py check`。`-S` 控制下次启动时的 CPU 暂停，`E\t1-original.toml` 是还原前的原始配置备份。`check` 只识别配置内容，不保证收尾完成：

| 观察 | 处理 |
|---|---|
| `normal`，无备份和临时文件 | 不执行 `restore`，可以进入只读核验。 |
| `armed`，备份独立可信，且差异仅 `-S` | 不重复 `arm`。仅在已授权本次离线收尾时执行同一入口的 `restore`，复核 `normal` 和备份已正常移除。 |
| `normal` 但备份仍在，或 `V\vm.toml.t1-new` 残留 | 可能中断，优先停止并比对来源与摘要，不重试、不手删。 |
| 配置不明、缺少所需备份、检查报错或存在其他矛盾 | 保留现场，不写入、不启动。 |

残留、不明或矛盾优先于其他判断。`-Lab` 对照原始配置摘要，不能在 `armed` 时用于判断磁盘损坏。

**以下仅只读，不启动或修复。** 先用 `-Lab` 识别固定摘要对应的活动版本，再按实际版本选择核验模式，禁止猜测。下例适用于已登记的 N5 系列，其他系列不要套用：

```powershell
$py='D:\Data\reims-go\plugins\data\reimscommunity.usb-redir\kit-258986204\Windows-USB\deps\python\python.exe'
$ErrorActionPreference = 'Stop'
$result = @(& ./tools/Check-Workspace.ps1 -Lab)
$result
$found = @($result -cmatch '^Offline N5[A-Z] metadata OK;')
if ($found.Count -ne 1) { throw '活动版本不明确，停止' }
$mode = '--verify-' + $found[0].Split(' ')[1].ToLowerInvariant()
& $py -B -X utf8 ./tools/isolation/N1-Isolate.py $mode
if ($LASTEXITCODE) { throw '恢复链未通过，禁止重新 stage 或 switch' }
$root='D:\Reims-Lab\P1a\root'
$v="$root\data\reims-ctl\vms\macos-tahoe"
$q="$root\runtimes\b179047\qemu\bin\qemu-img.exe"
foreach ($name in 'disk.qcow2','opencore.qcow2') {
  $path = Join-Path $v $name
  $json = & $q info --output=json --backing-chain $path
  if ($LASTEXITCODE) { throw "无法读取 $name" }
  $chain = @(ConvertFrom-Json -InputObject ($json -join "`n"))
  if ($chain.Count -ne 1) { throw "$name 不是独立单盘" }
  $disk = $chain[0]
  if ($disk.format -ne 'qcow2' -or $disk.filename -ne $path -or
      $disk.'backing-filename' -or $disk.'full-backing-filename' -or
      $disk.snapshots -or $disk.'dirty-flag' -or $disk.'format-specific'.data.'data-file') {
    throw "$name 路径、格式或存储状态异常"
  }
  & $q check -q -f qcow2 $path; if ($LASTEXITCODE) { throw "检查失败：$name" }
}
```

`info` 的退出码只说明查询是否成功；上例另查两盘的结构。预期 `Cold rollback set verified`、两盘各只有一个独立镜像、检查退出码 0；异常即停，不加修复或共享写锁参数。`--verify` 无后缀仅对应 N1。`-Lab` 只查环境和小文件；还原哪个配套集就须另核该集[清单摘要](../manifests/artifacts.json)和全部内容，不改摘要凑通过。完成后更新交接，不自动开机。

## 回退选择（不是收尾默认动作）

- [配套关系](architecture.md)：`E\N5A\before` 可用于恢复 N2G 无线环境，`E\N2\before` 对应 N1。各 `previous.qcow2` 只保存上一引导，不会还原系统盘、蓝牙持久变量或用户数据。
- 需要退到 N1 无卡：核实 N1 配套恢复集及新数据影响；恢复后不接任何物理设备，仅有用户授权时重新试启动，不用 W1 替代。
- 需要退到蓝牙成功环境：`E\N1\before` 下的 `disk.qcow2`、`opencore.qcow2`、`OVMF_VARS.fd` 是同一时间点的配套原件。**不是** `E\T3b\pre-T3b-vars.fd`，后者是 T3b 之前的历史变量。单独 `E\T3b\OpenCore-T3b.qcow2` 只提供引导，无法恢复系统状态。
- 获得整套回退授权后，在另一私有空目录准备三件套的独立副本，保留原件。核对空间、哈希、非链接、无 backing、设备和用户数据变化。离线将 V 内同名活动文件保留至新的隔离目录，不覆盖；再切入核验过的副本。逐项记录原路径与去向；中断时禁止启动混搭集合。回到 [T3b](experiments/bluetooth-T3b.md) 时只验证蓝牙，使用对应版本的启动保护，不套用 N5 验证或接无线。未验证回退和新增用户数据前不删任何一套。演练只证明模拟盘流程，不代表真实回退已执行。

## 生产与 B0

生产无损时不做恢复。B0 `D:\Reims-Lab\Backup\B0-20261226-0135` 仅作生产早期恢复点：684 文件、46,925,682,054 字节，清单和同目录 `恢复说明.md` 为原始依据。含敏感数据，非完整宿主备份，不含实验机后来 SSH 授权、Windows 驱动或云端、共享状态。需要时先验证清单哈希、长度及全量内容，恢复到新的私有空目录重新验证相对路径、链接、介质链和校验；不得直接启动 B0 或自动覆盖生产。Windows 驱动恢复需另批，找 `local/windows/` 原始记录；不要猜设备或改 RZ717。
