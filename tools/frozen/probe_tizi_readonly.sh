#!/usr/bin/env bash
# Read-only diagnostics for a Comma 3X. Never alters software, configuration,
# firmware, authorized keys, network settings, or repositories.
set -u

read_short_file() {
  if [ -r "$1" ]; then
    head -c 120 "$1" | tr -d '\000\r\n'
  else
    printf 'unavailable'
  fi
}

printf '%s\n' '=== Forester frozen TIZI read-only preflight ==='
arch="$(uname -m)"
os="$(read_short_file /VERSION)"
model="$(read_short_file /sys/firmware/devicetree/base/model)"
printf 'CPU architecture: %s\n' "$arch"
printf 'AGNOS /VERSION: %s\n' "$os"
printf 'Device-tree model: %s\n' "$model"
for marker in /TICI /AGNOS; do
  if [ -e "$marker" ]; then
    printf 'OS family marker %s: present\n' "$marker"
  else
    printf 'OS family marker %s: missing\n' "$marker"
  fi
done

printf '%s\n' '--- Build tools (installed executable path or MISSING) ---'
missing=0
for tool in git git-lfs python3 scons readelf arm-none-eabi-gcc arm-none-eabi-objcopy sha256sum tar; do
  if command -v "$tool" >/dev/null 2>&1; then
    printf '%s: %s\n' "$tool" "$(command -v "$tool")"
  else
    printf '%s: MISSING\n' "$tool"
    missing=$((missing + 1))
  fi
done
if [ -f "$HOME/venv/bin/activate" ]; then
  printf '%s\n' 'Historical Python venv ($HOME/venv): present'
else
  printf '%s\n' 'Historical Python venv ($HOME/venv): MISSING'
  missing=$((missing + 1))
fi
if command -v getconf >/dev/null 2>&1; then
  printf 'GNU libc: %s\n' "$(getconf GNU_LIBC_VERSION 2>/dev/null || printf unavailable)"
fi

printf '%s\n' '--- Available filesystem capacity (KiB) ---'
for path in /data /tmp; do
  if [ -d "$path" ]; then
    df -Pk "$path" | tail -n 1 | awk -v label="$path" '{printf "%s: %s available KiB\n", label, $4}'
  else
    printf '%s: unavailable\n' "$path"
  fi
done

if [ "$arch" = aarch64 ] && [ "$model" = 'comma tizi' ] && [ "$os" = '13.1' ] && [ "$missing" -eq 0 ] && [ -e /TICI ] && [ -e /AGNOS ]; then
  printf '%s\n' 'RESULT: Native TIZI/AGNOS 13.1 baseline prerequisites present. Not a successful compilation.'
else
  printf '%s\n' 'RESULT: Native TIZI/AGNOS 13.1 baseline prerequisites NOT ALL satisfied.'
  printf '%s\n' 'Read-only inspection completed; no device changes were made.'
fi
