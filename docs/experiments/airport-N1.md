# N1 · 无网卡引导，2026-12-26 UTC+8

目标是启动安全性，不是设备功能。OpenCore 1.0.8 基于 B0，仅新增一个 Kernel/Add，限制 x86_64 和 Darwin 25.6.0（构建时另核 25G429）。独立提取：77 个非配置文件未变，配置仅追加一项，3 个新增文件与本机编译包逐字节相同；ocvalidate、qemu-img check/compare 通过。候选为本地 ad-hoc 签名，不是 Apple 认可的签名。未加载 T3b 蓝牙组件、旧网络驱动或 Legacy 框架。

04:30:35 客体启动至 04:48:33 仍为同一启动，USB 物理直通数 0；用户桌面、SSH、Guest Tools、Graft/ReimsGraphics/RgfxGate、AMD Radeon 8060S、Metal 3、1920×1080 正常。en0 为默认，绑定 en0 的 Apple HTTPS 检查为 200。SIP、Authenticated Root、Gatekeeper 开启。无挂接的蓝牙此时显示 UART/无地址，不表示 T3b 回归。

`kmutil showloaded` 未列出新驱动，普通用户 IOKit 目录查询 0x1，目标相关日志无记录，CoreWLAN 无接口。**无法区分未注入与等待匹配**。只读检查不足以推断网卡初始化，禁止把这一阶段称为 Wi-Fi 成功。

04:49 正常关机退出，22222 无监听，两个外置 WinUSB 正常，RZ717 WLAN Up、内置蓝牙 OK。Windows 可用内存从约 68.6 GiB 变为 89.1 GiB；据进程退出确认 VM 结束，不声称实际空闲必增 64 GiB。04:50 完成 B0 684 文件长度、只读属性与 SHA-256 检查；N1 两盘无后备链，隔离前一致集校验通过。摘要见 [清单](../../manifests/artifacts.json)。
