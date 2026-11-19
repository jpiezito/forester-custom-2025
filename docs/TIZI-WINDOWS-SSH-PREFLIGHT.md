# Windows-to-Comma 3X (TIZI) read-only preflight

**Scope:** inspect Comma 3X without installing, deleting, flashing or modifying Sunnypilot staging. This is not an installation guide. Do not run a GitHub self-hosted runner or flash script during this check.

## Connect from Windows

Official comma instructions: https://docs.comma.ai/how-to/connect-to-comma/

1. Connect Windows and Comma 3X to the same network. Obtain the device's IP in Settings, or use an already-working SSH connection.
2. Enable SSH in comma settings and enter your GitHub username to load your registered public SSH key. The matching private key remains on Windows; never share it.
3. From PowerShell connect with `ssh comma@DEVICE_IP` (replace `DEVICE_IP`). For a nondefault key: `ssh -i "$HOME\.ssh\YOUR_KEY" comma@DEVICE_IP`.

At the comma shell prompt, run this **read-only** command:

```sh
printf 'AGNOS: '; cat /VERSION; printf '\nMODEL: '; tr -d '\000' </sys/firmware/devicetree/base/model; printf '\nARCH: '; uname -m; printf 'SCONS: '; command -v scons || echo MISSING; printf 'PANDA GCC: '; command -v arm-none-eabi-gcc || echo MISSING
```

This reports the underlying OS version independently of Sunnypilot app version `2026.003.000 staging f94831f`. The frozen native workflow currently demands actual `comma tizi` and AGNOS `13.1`.

## Expanded diagnostic

A detailed read-only script exists in `forester-frozen-candidate` at `tools/frozen/probe_tizi_readonly.sh`. It reports CPU, OS, device-tree identity, runtime markers, native build tools and available space, without printing device identifiers, IP addresses, SSH keys or tokens. Run only from a trusted local copy or via an already authenticated SSH session; do not put private GitHub tokens on the device merely for diagnostics.

## Verification still required before a device change

- Confirm actual hardware/OS and tool availability from SSH output.
- Verify the complete historical AGNOS 13.1 image downloads, hashes, and supported recovery procedure.
- Compile and audit real TIZI AArch64 apps and Panda H7 firmware; run Subaru SnG safety tests.
- Prove private authenticated installation and recovery before uninstalling staging.

No AGNOS/Panda flashing is authorized by this document. The separate Comma 4 MICI port is unaffected.
