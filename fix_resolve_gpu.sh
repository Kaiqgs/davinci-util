#!/usr/bin/env bash
#
# Fix DaVinci Resolve "Unsupported GPU Processing Mode" without a reboot.
#
# Symptom: nvidia-smi + OpenGL work, but Resolve's GPUDetect finds no GPU.
# Root cause: stale nvidia_uvm kernel module -> CUDA cuInit() returns 999
# (CUDA_ERROR_UNKNOWN). Reloading just nvidia_uvm restores the compute stack.
#
# Usage: ./fix_resolve_gpu.sh      (self-elevates with sudo when needed)
#
set -euo pipefail

# Exit 0 if CUDA initializes cleanly, non-zero otherwise. Reused before & after.
cuda_ok() {
    python3 - <<'PY'
import ctypes, sys
try:
    cuda = ctypes.CDLL("libcuda.so.1")
except OSError:
    sys.exit(2)            # driver lib missing
sys.exit(0 if cuda.cuInit(0) == 0 else 1)
PY
}

# Skip everything (and the sudo prompt) when CUDA is already healthy.
if cuda_ok; then
    echo "CUDA already healthy — nothing to do."
    exit 0
fi

# rmmod/modprobe need root; re-exec under sudo.
if [ "$(id -u)" -ne 0 ]; then
    echo "CUDA init failing (stale nvidia_uvm). Elevating to reload module ..."
    exec sudo "$0" "$@"
fi

# Unload uvm. If something still holds it (nautilus thumbnailer, a running
# Resolve, a CUDA process), kill those holders and retry. Holders of the
# compute node only — Xorg/gnome-shell hold nvidia0, not nvidia-uvm, so the
# desktop is untouched.
if ! rmmod nvidia_uvm 2>/dev/null; then
    echo "nvidia_uvm busy — killing holders:"
    fuser -kv /dev/nvidia-uvm /dev/nvidia-uvm-tools 2>/dev/null || true
    sleep 1
    rmmod nvidia_uvm
fi

modprobe nvidia_uvm
nvidia-modprobe -u -c=0 2>/dev/null || true   # recreate /dev/nvidia-uvm* + perms

if cuda_ok; then
    echo "Fixed — CUDA init OK. (Re)start DaVinci Resolve."
else
    echo "Still failing after reload — a full reboot may be required." >&2
    exit 1
fi
