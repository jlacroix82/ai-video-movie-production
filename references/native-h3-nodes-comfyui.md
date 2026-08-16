# Native MiniMax H3 nodes in ComfyUI (verified live 2026-08-15 on RTX 5090)

Everything below was verified by actually driving a remote ComfyUI 0.30.0
(Windows, RTX 5090, ComfyUI-H3 portable install) over the LAN REST API and
rendering a real segment. ComfyUI 0.30.0 ships H3 as NATIVE nodes — no
custom-node pack required (the AIMixer/ComfyUI_MiniMaxH3_Director pack wraps
these; its `director_r2v.json` is an editor-format example of the same chain).

## THE duration fix (the "5s vs 15s" bug)

H3 node duration is NOT set by the prompt's storyboard text — it is the
node's `length` INT param (frame count at 24 fps):

- default `length: 124` = **~5s** ← the trap (your first render came out 5s)
- trained range **124–362** = 5–15s (top of range = the movie's 15s segments)
- frames snap UP to the model's `17k+5` grid (`align_frame_count`): 124, 141,
  158, ... 362 (362/24 = 15.08s). Step=17 in the UI.
- max allowed is 3600 but beyond 362 is "untested" per the node tooltip —
  keep 15s segments at exactly `length: 362`.

## Native node inventory (comfy_extras/nodes_minimax_h3.py)

| Node | Role |
|---|---|
| `MiniMaxH3ImageToVideo` | t2va/fl2va: prompt + optional first/last keyframes |
| `MiniMaxH3ReferenceToVideo` | ref2va: ref images (≤9) / videos (≤3) / audio (≤3) |
| `MiniMaxH3AddGuide` | anchor image/audio at an arbitrary pixel frame |
| `MiniMaxH3SigmaShift` | model patch: `shift_video` 12.0, `shift_audio` 3.0 (defaults) |
| `EmptyMiniMaxH3LatentAV` | joint video+audio latent (NestedTensor) |

ReferenceToVideo inputs: `clip`, `vae` (video VAE), `audio_vae` (audio VAE),
`prompt`, `width` (default 1344), `height` (768), `length` (default 124!),
`ref_image_size` ("match"|"max"), autogrow `ref_images` / `ref_videos` /
`ref_video_audios` / `ref_audios`. Outputs: conditioning (positive) + latent.
`ref_image_size "max"` uses the 2048px-short-edge reference pipeline for best
identity fidelity but is several× slower — use `"match"` unless identity is
struggling.

## Prompt tags for references (ref2va)

References enter in FIXED order: images, then videos (each soundtrack's
`<Audio j>` right before its `<Video k>`), then standalone audio. Ordinals
are 1-based per type. Reference them in the prompt as:

```
<Picture 1>  <Picture 2> ...   # ref images
<Video 1>    <Video 2> ...     # ref videos (2-15s, 24fps frames)
<Audio 1>    <Audio 2> ...     # standalone ref audio
```

Character bible workflow: bible image = `<Picture 1>`; prior segment MP4 =
`<Video 1>` + its soundtrack via `ref_video_audios`.

## The full working chain (verified, 11 nodes)

```
UNETLoader        minimax_h3_ref2va_pruned_int8_convrot.safetensors
CLIPLoader        qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors  (type: minimax)
VAELoader         minimax_h3_video_vae_fp16.safetensors
VAELoader         minimax_h3_audio_vae_fp32.safetensors
LoadImage         bible_larry.png (uploaded via API)
MiniMaxH3ReferenceToVideo  -> [positive cond, latent]   (length: 362, ref_images -> ["5",0])
MiniMaxH3SigmaShift        -> model                      (shift_video 12.0, shift_audio 3.0)
KSampler          (model=sigma-shift, positive, latent, seed, steps ~20,
                   cfg 1.0, sampler euler, scheduler simple)
VAEDecode         (samples -> IMAGE)                    # video VAE
CreateVideo       (images -> VIDEO, fps 24)  ← REQUIRED BRIDGE
SaveVideo         (video -> mp4, format "mp4")
```

**Gotcha (hit live):** `VAEDecode` outputs `IMAGE`, but `SaveVideo` wants
`VIDEO` → validator: `return_type_mismatch: received_type(IMAGE) mismatch
input_type(VIDEO)`. Insert `CreateVideo` (fps 24) between them. Rebuild the
workflow JSON from the PATCHED file before resubmitting — a stale /tmp copy
silently re-sends the old graph.

## Driving a remote ComfyUI (LAN, no SSH needed)

The expose script (Windows side) writes `Start-ComfyUI-LAN.cmd` with
`--listen 0.0.0.0 --port 8188` + one single-IP firewall rule. From Linux:

```bash
# health + GPU
curl -s http://<win-ip>:8188/system_stats            # 200 = reachable
# model registry (what loaders know about)
curl -s http://<win-ip>:8188/object_info/UNETLoader  # .unet_name list
curl -s http://<win-ip>:8188/object_info/MiniMaxH3ReferenceToVideo
# upload reference images (character bible) — ComfyUI reads LOCAL files
curl -s -X POST http://<win-ip>:8188/upload/image \
  -F "image=@bible_larry.png" -F "type=input" -F "overwrite=true"
# submit workflow JSON (API format; strip _comment first)
curl -s -X POST http://<win-ip>:8188/prompt \
  -H "Content-Type: application/json" \
  -d "{\"prompt\": $(cat workflow.json)}"
#   -> {"prompt_id": "...", "number": N} or {"node_errors": {...}} (precise!)
# poll
curl -s http://<win-ip>:8188/history/<prompt_id>
# download output: GET /view?filename=...&subfolder=...&type=output
```

Validation is a GATE: submit, read `node_errors` (precise per-node
messages like `return_type_mismatch`, `value_not_in_list`), fix, resubmit —
no blind guessing. Model files live under the folders the loaders list
(`/object_info` is authoritative — e.g. fp8 checkpoint appears under
`CheckpointLoaderSimple.ckpt_name`, not `UNETLoader.unet_name`).

15s ref2va on a 5090 (INT8 convrot, 1344x768, 20 steps) = several minutes
first pass (cold model load). Poll with a background loop; don't block.

**Shared-box reality (hit live 2026-08-15):** the remote ComfyUI is a SHARED
render box. Your job can sit `pending` behind another user's render — `/queue`
shows `queue_running` + `queue_pending` arrays. A `/history/{id}` poll returns
`{}` until the job actually STARTS — empty history ≠ failure, it means queued.
Check `/queue` first, then poll history. The ready-to-submit 11-node workflow
JSON lives at `../templates/h3_r2v_segment.json` (strip `_comment` before
POSTing; swap prompt / ref image / seed per segment).
