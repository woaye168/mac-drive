# T3b · 2026-12-26，实验副本实测成功

Broadcom BCM920702 `0A5C:21E2`。T0′ 热插、T1 提前挂接均走 UART；T2 加 Lilu 1.7.2 和 BlueToolFixup 2.7.2 后枚举已早于 UART 2.577 秒，仍然失败。T3 增加 `-btlfxboardid` 后改走 USB，却持续选择内部控制器。T3b 确认两项此前缺失后，只在 OpenCore `NVRAM/Add/7C436110-AB2A-4BBB-A880-FE41995C9F82` 补入 Data：`bluetoothExternalDongleFailed` 1 字节零、`bluetoothInternalControllerInfo` 14 字节零。原 WriteFlash 为真，更换引导不等于撤回持久值。不要清空或覆盖现有变量，不猜用其他 PID 固件。

保留 Graft → ReimsGraphics → RgfxGate 顺序，再加载上述两扩展；SMBIOS 未变。先 `-S`，端口 6 实挂后再首次恢复 CPU。03:34:03 客体选 external，地址有效，电源 On，USB，固件 v8718 c4252。发现带 RSSI 的回调；有一次配对错误记录，随后系统报告音箱连接、A2DP、双声道 44.1 kHz，用户确认哔哩哔哩视频播放正常。非自动重连或长期共存证明。

可用资产：`E\T3b\OpenCore-T3b.qcow2` 与 `E\N1\before` 中的隔离前一致集。T2 构建脚本不能直接重建 T3b。蓝牙配置来自实测，并非对其他硬件的通用建议。
