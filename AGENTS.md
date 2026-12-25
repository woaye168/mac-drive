# Agent entry rules

## Project purpose

This repository maintains the Reims-Go macOS Tahoe lab and its recoverable external-device experiments. The current Wi-Fi requirement is **native Apple AirPort integration** for RTL8188EU USB `0BDA:8179`; an Ethernet-shaped interface, a third-party Wi-Fi bar, or a custom connection helper is not an acceptable result. Broadcom BCM920702 Bluetooth audio is already verified and must remain recoverable.

## Entry points

- `HANDOVER.md` is the only current-status entry.
- `README.md` is the project overview.
- `docs/` contains architecture, decisions, runbooks and evidence.
- `drivers/rtl8188eu-airport/` contains the fixed source/build/check path.
- `tools/lab/` contains lab-only lifecycle and guest diagnostics.
- `tools/opencore/` and `tools/isolation/` contain guarded offline image operations.
- `plugins/tahoe-duo/` is the Windows USB passthrough plugin.

Read only the documents relevant to the requested work, then inspect the real environment. Historical reports are evidence of past observations, not current state.

## Engineering boundaries

Production `D:\Data\reims-go`, B0, and P1a are distinct assets. Never boot B0, point an experiment at production, run same-identity copies concurrently, force-kill a VM, reset NVRAM, change SMBIOS, disable SIP/AMFI/Gatekeeper/Authenticated Root, or replace the system network framework without a separate explicit decision.

A write operation needs a checked target, offline ownership, an independent recovery path, and a reason to write. Do not delete `N1/before`, `T3b`, B0, or any recovery manifest as cleanup. Do not place credentials, private keys, passwords, tokens, personal data, or device identity material in Git, logs, or public/shared paths.

## Acceptance criteria

- Compile/static ABI evidence is not runtime evidence.
- Runtime driver load is not hardware initialization.
- Hardware enumeration is not CoreWLAN recognition.
- A Wi-Fi-looking interface is not native AirPort.
- A web page reachable through `en0` is not USB Wi-Fi networking.

Native Wi-Fi is complete only after the system registers `0BDA:8179` through an AirPort driver, CoreWLAN and Apple Wi-Fi UI can scan and associate, traffic is independently proven to use the USB adapter, and existing graphics, Guest Tools, `en0`, Bluetooth and security state remain healthy.

## Maintenance invariants

Keep the current status and evidence in `HANDOVER.md`; record historical facts in `docs/experiments/` and reasons in `docs/decisions.md`. Keep build inputs pinned and explain changed artifacts; do not force a hash merely to make a check pass. Prefer general, inspectable tools, but retain narrow guards when they prevent a dangerous target or irreversible action.
