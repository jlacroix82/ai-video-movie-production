# Minimax H3 — remote deployment + driving notes (verified 2026-08-15)

Sources: official `MiniMaxAI/MiniMax-H3` card + GitHub README, Comfy-Org port,
NVIDIA forum thread 372662.

## Model facts
- Omni-modal: text/image/video/audio in -> video + stereo audio out.
- Output: 4-15s, up to 2K (2K via H3-Regenerate-2K), 24fps, 32kHz stereo,
  11 dialogue languages, wide aspect ratios (21:9 .. 9:16), 768p shorter side
  by default.
- Variants: H3-Base-FL2VA (text/first/last-frame) and H3-Base-Ref2VA
  (reference mode: <=3 video clips 2-15s, <=9 images, <=3 audio clips,
  <=12 total files).
- 3 modules: H3-Context-IR (HOSTED, not OSS, API-only, quality-critical) ->
  H3-Base (open, 768p) -> H3-Regenerate-2K.
- Encoder = Qwen3-VL-32B hidden states -> HEAVY (32B-class multimodal).

## Local deployment
- Official serve: SGLang 4-GPU Ulysses (`--num-gpus 4 --ulysses-degree 4
  --model-variant fl2va|ref2va`) — NOT single-GPU.
- Single-GPU path: **Comfy-Org/MiniMax-H3** (12.8M downloads) — repackaged
  single-file safetensors: `minimax_h3_fl2va_int8_convrot.safetensors`,
  `pruned_*`, `fp8_scaled`; Qwen3-VL-32B encoder as `nvfp4_awq` quant
  ("does not require Blackwell"); prefer int8_convrot with cu130.
  Workflow templates: `video_minimax_h3_r2v.json` (R2V reference mode),
  `video_minimax_h3_t2v.json`. Comfy tutorial: docs.comfy.org/tutorials/
  video/minimax/minimax-h3.
- Install in ComfyUI: models/diffusion_models/, models/text_encoders/,
  models/vae/, custom_nodes per the Comfy-Org README.

## Exposing ComfyUI to the agent (remote render box)
- Start with `--listen 0.0.0.0 --port 8188` (default binds 127.0.0.1 only).
- Windows Firewall inbound rule:
  `netsh advfirewall firewall add rule name="ComfyUI" dir=in action=allow
  protocol=TCP localport=8188`
- Confirm IP with `ipconfig | findstr /i "IPv4"`; agent verifies with
  `curl http://<ip>:8188/system_stats` (GPU seen?) and
  `/object_info` (H3 nodes loaded?).
- Drive the API: POST workflow JSON to `/prompt`, poll `/history/{prompt_id}`
  until done, download output. Queue back-to-back segments = the movie chain.
- Security: LAN-exposed ComfyUI accepts jobs from any device on the network.
  Fine at home; add `--enable-cors-header` + reverse proxy if it matters.

## The prompt format (the consistency recipe)
Official "Full 2K Workflow" prompt has structured sections:
`integrated_multimodal_description`, `overall_soundscape`,
`non_diegetic_music`; character consistency uses `subject_definitions`
("<Subject 1> is the young man with...") and `retention_analysis`
("<Subject 1>: fully_preserved").
IMPORTANT: the ComfyUI nodes take a PLAIN-TEXT cinematic prompt (style-lock +
scene + timestamped storyboard + camera + audio + negatives) with reference
media attached as node inputs — the structured JSON format is for the hosted
API path. See the ai-video-movie-production SKILL.md for the plain-text
anatomy and the production rules (action density, object permanence, no text
in renders, dialogue minimalism).

## Chaining (the movie mechanism)
- FL2VA: feed segment N's last frame -> segment N+1 starts there (still-frame
  continuity).
- Ref2VA: pass prior 1-3 segments as reference VIDEO + canonical character
  bible images (<=9) -> motion-aware continuity, the best anti-drift tool.
- Character bible images must be re-cited EVERY segment; subject definitions
  byte-identical across all prompts.
- Retakes are normal: 2-3 takes/segment, pick best match to bible.
