# 恢复手册：先识别受影响资产

下文 E、V 见 [环境地图](architecture.md)。本页说明恢复决策，不授权恢复写入。先保留当前数据并确认目标；不强制关机、不在运行中写盘、不用旧快照覆盖新数据。

## 只读离线复查

关闭所有 Reims/QEMU，确认无残留 PID、套接字、链接别名或未保存工作。先运行 `pwsh -NoProfile -File ./tools/Check-Workspace.ps1 -Lab`（仅核对小文件和环境），再在同一 PowerShell 中执行：

```powershell
$py='D:\Data\reims-go\plugins\data\reimscommunity.usb-redir\kit-258986204\Windows-USB\deps\python\python.exe'
& $py -B ./tools/isolation/N1-Isolate.py --verify
if ($LASTEXITCODE) { throw '停下核实当前配置与底本，禁止重新 stage' }
$root='D:\Reims-Lab\P1a\root'
$v="$root\data\reims-ctl\vms\macos-tahoe"
$q="$root\runtimes\b179047\qemu\bin\qemu-img.exe"
foreach ($name in 'disk.qcow2','opencore.qcow2') {
  & $q info --backing-chain -f qcow2 "$v\$name"; if ($LASTEXITCODE) { throw 'info' }
  & $q check -q -f qcow2 "$v\$name"; if ($LASTEXITCODE) { throw 'check' }
}
```

预期 `Cold rollback set verified`；活动盘无后备链、检查退出码 0。不使用修复、共享写锁或强制读取参数。`--verify` 还核对 N1 活动引导与原配置；若已经更换引导，它可能按设计拒绝，不能据此判定底本损坏。对照 [独立清单](../manifests/artifacts.json) 先校验 `E\N1\before\checksums.json` 本身，再逐项比较底本。不要修订哈希使检查通过。

## N2 异常时

- 只有 USB 运行异常：不继续发起连接或重复插拔。保留启动周期、错误类别、接口状态等脱敏信息；优先正常关机后确认释放。若无法正常关机，请用户决定处置方式，不能强停。
- 需要退到 N1 无卡：先核实未改 N1 引导、N1 活动系统盘和变量健康；不接任何物理设备。仅有用户授权时重新试启动；不要用 W1 替代。
- 需要退到蓝牙成功环境：`E\N1\before` 下的 `disk.qcow2`、`opencore.qcow2`、`OVMF_VARS.fd` 是同一时间点的配套原件。**不是** `E\T3b\pre-T3b-vars.fd`，后者是 T3b 之前的历史变量。单独 `E\T3b\OpenCore-T3b.qcow2` 只提供引导，无法恢复系统状态。
- 获得整套回退授权后，在另一私有空目录准备三件套的独立副本，保留原件。核对空间、哈希、非链接、无 backing、设备和用户数据变化。离线将 V 内同名活动文件保留至新的隔离目录，不覆盖；再切入核验过的副本。逐项记录原路径与去向；中断时禁止启动混搭集合。核实配置和摘要后按 [T3b 入口](operations.md) 验证。未验证回退和新增用户数据前不删任何一套。演练只证明模拟盘流程，不代表真实回退已执行。

## 生产与 B0

生产无损时不做恢复。B0 `D:\Reims-Lab\Backup\B0-20261226-0135` 仅作生产早期恢复点：684 文件、46,925,682,054 字节，清单和同目录 `恢复说明.md` 为原始依据。含敏感数据，非完整宿主备份，不含实验机后来 SSH 授权、Windows 驱动或云端、共享状态。需要时先验证清单哈希、长度及全量内容，恢复到新的私有空目录重新验证相对路径、链接、介质链和校验；不得直接启动 B0 或自动覆盖生产。Windows 驱动恢复需另批，找 `local/windows/` 原始记录；不要猜设备或改 RZ717。
