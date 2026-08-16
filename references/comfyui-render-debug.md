# ComfyUI render debugging + LAN exposure (verified 2026-08-15)

Session evidence: standing up ComfyUI + Flux fp8 for character-bible images on
the GB10, debugging a dead server mid-render, and reviewing a LAN-expose script
for the H3 workflow. All facts verified against the live install.

## Environment notes (GB10, aarch64)

- `comfy-cli` installs via `uv tool install comfy-cli` (no pipx on this box).
- `comfy install --nvidia` on aarch64 works; server launches on :8188.
- The skill's `hardware_check.py` verdict can say `cloud` on GB10 (it misses
  the aarch64 CUDA GPU) — WRONG for this box. The server itself finds the GPU:
  `GET /system_stats` reports `cuda:0 NVIDIA GB10 : cudaMallocAsync`.
- PyTorch cu128 wheels ARE available for aarch64 (`pip index versions torch
  --index-url https://download.pytorch.org/whl/cu128` → 2.11.0+cu128 etc).

## Flux fp8 checkpoint: the VAE is EMBEDDED

`Comfy-Org/flux1-dev flux1-dev-fp8.safetensors` (17.2GB) contains the VAE:
244 tensors under `vae.*` keys. Verify before hunting a separate `ae.safetensors`:

```bash
# use ComfyUI's own venv (has safetensors)
~/comfy/ComfyUI/.venv/bin/python -c "
from safetensors import safe_open
with safe_open('~/comfy/ComfyUI/models/checkpoints/flux1-dev-fp8.safetensors', framework='numpy') as m:
    keys = list(m.keys())
print('total:', len(keys), '| vae keys:', sum(k.startswith(('decoder','encoder','first_stage','vae.')) for k in keys))
"
```

Consequence: use **`CheckpointLoaderSimple`** (model+clip+vae from one file),
NOT UNETLoader+VAELoader. The server exposes it under
`CheckpointLoaderSimple.ckpt_name`, not `UNETLoader.unet_name` (that list is
empty). `check_deps.py` may report false "missing" because it probes
`models/vae` / `models/unet` folders while the file lives in
`models/checkpoints` — trust `GET /object_info`, not check_deps, for
checkpoint-format files.

## Workflow JSON gotcha: `_comment` breaks the validator

A top-level `_comment` key in the API-format workflow JSON crashes
`POST /prompt` with a 500:

```
execution.py validate_prompt: node_title = node_data.get('_meta', {}).get('title')
AttributeError: 'str' object has no attribute 'get'
```

The validator iterates EVERY top-level key as a node; a string value fails.
The shipped example workflows include `_comment` — **strip it before
submitting** (`wf.pop('_comment', None)`). This affects both direct curl
POSTs and the skill's `run_workflow.py` (inject via a python-built workflow
file, not `--args` with nested quotes, which mangles the JSON).

## GB10/sm_121: silent server death at first diffusion step

Flux fp8 render on GB10: model loaded fine (log: `Flux prepared for dynamic
VRAM loading. 11350MB Staged`), sampler printed `0%| 0/20`, then the server
process vanished — no traceback, no OOM in dmesg, `GET /system_stats` → 000.
Same failure family as the vLLM AutoTuner crashes on sm_121. Per user
directive (2026-08-15) diffusion/video-gen does NOT run on GB10 — render on
the RTX 5090 box. Cleanup after such a death: `comfy stop`, then
`pkill -f "ComfyUI/main.py"` (the pgrep self-match trap: your own shell
contains the pattern string).

## LAN exposure: the Expose-ComfyUI-OnLAN.ps1 pattern (reviewed, sound)

ComfyUI has NO authentication (all CLI flags checked in cli_args.py;
`--multi-user` is per-user storage only). The firewall rule IS the access
control. The validated script pattern (from a bridge agent) does the right
things — reuse this shape:

1. Write `Start-ComfyUI-LAN.cmd` next to the normal launcher with
   `--listen 0.0.0.0 --port 8188` (original launcher untouched → survives
   updates, keeps localhost-only option).
2. ONE inbound firewall rule scoped to the Linux box's IP, Private/Domain
   profiles only:
   `New-NetFirewallRule -RemoteAddress <linux-ip> -LocalPort 8188 -Profile Private,Domain`
3. `-Undo` removes rule + launcher cleanly.
4. Checks: network profile must be Private (Public profile → rule silently
   inert), same-subnet sanity check, port-in-use warning.

Verify from the Linux side BEFORE opening a browser:
`curl -s -o /dev/null -w '%{http_code}\n' http://<windows-ip>:8188/system_stats`
(200 = good; hang = firewall or profile). Tighter alternative: SSH tunnel
`ssh -L 8188:127.0.0.1:8188 user@<windows-ip>` (no firewall rule, ComfyUI
stays localhost) — needs Windows OpenSSH Server.
