# Agent entry rules

## Goal and acceptance

Use macOS Tahoe's own Wi-Fi and Bluetooth UI with RTL8188EU USB `0BDA:8179` (native AirPort) and Broadcom BCM920702 `0A5C:21E2`. No Ethernet substitute, third-party Wi-Fi menu or connection helper. Preserve graphics, Guest Tools, VirtIO `en0`, security and existing user functionality.

The delivery candidate must start from the normal Reims-Go UI without lab SSH, scripts or manual USB attachment, and still boot with devices absent. Prove first association without watchdog recovery, native scanning and selection, independent USB Wi-Fi traffic during Bluetooth audio playback, and repeatable shutdown/restart. Keep evidence tied to the actual build and boot; compilation, enumeration and post-recovery success are not substitutes.

## Handoff and authority

`HANDOVER.md` is the only current-status entry. Consult `README.md` and other documents as needed. Keep unresolved incidents visible until there is evidence of resolution. Historical PIDs, previous approvals and handoff notes do not authorize resuming paused work.

Preserve local work. Do not stage or commit unless explicitly requested for that change. When asked to continue, choose the approach and handle routine verification independently. The user performs final acceptance; a failed shutdown needs a disposition decision and production changes require separate approval.

## Engineering boundaries

Production `D:\Data\reims-go`, B0, and P1a are distinct assets. Never boot B0, point an experiment at production, run same-identity copies concurrently, force-kill a VM, reset NVRAM, change SMBIOS, disable SIP/AMFI/Gatekeeper/Authenticated Root, or replace the system network framework without a separate explicit decision.

Writing VM media or configuration needs a checked target, offline ownership, an independent recovery path, and a reason to write. Preserve all `before` sets, previous boot images, T3b, B0 and recovery manifests. Do not place credentials, private keys, passwords, tokens, personal data, or device identity material in Git, logs, or public/shared paths.

Keep historical evidence in `docs/experiments/` and decisions in `docs/decisions.md`. Pin build inputs; never change a digest just to pass a check. Prefer general tools and keep guards that prevent wrong-target or irreversible operations.
