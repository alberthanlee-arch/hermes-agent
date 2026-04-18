# MASTERSIM Wan2.2 install status

## Current proof
- `mastersim` Tailscale identity exists:
  - host: `MASTERSIM`
  - DNS: `mastersim.tailb92790.ts.net`
  - OS: `windows`
  - Tailscale IP: `100.64.101.72`
- Current live reachability is **not proven** because the host is offline.
- `tailscale status` showed:
  - `100.64.101.72    mastersim    alberthanlee@  windows  active; relay "lax"; offline, last seen 2d ago`
- Direct port probes to `22`, `3389`, `5985`, and `5986` all timed out from this lane.

## Repo truth gathered
- Repo cloned locally for inspection:
  - `https://github.com/Wan-Video/Wan2.2`
- README confirms:
  - base install: `pip install -r requirements.txt`
  - TI2V-5B is the consumer-GPU-friendly model
  - TI2V-5B can run on a 24GB GPU such as RTX 4090
- Key note:
  - `requirements.txt` includes `flash_attn`, which is commonly the fragile step on Windows, so it should be attempted last.

## Prepared artifact
- Ready-to-run PowerShell installer prepared locally:
  - `/Users/lee/.hermes/hermes-agent/tmp_mastersim_install_wan22.ps1`
- It:
  - clones/updates the repo
  - creates a Python 3.12 venv
  - installs CUDA PyTorch first
  - installs all requirements except `flash_attn`
  - attempts `flash_attn` last without failing the entire install
  - downloads `Wan-AI/Wan2.2-TI2V-5B`
  - prints a verification block and example run command

## Blocker
- MASTERSIM is offline, so remote installation cannot be executed from this lane right now.
