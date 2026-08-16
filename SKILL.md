---
name: ai-video-movie-production
description: "Use when making chained AI video movies."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [video, movie, minimax-h3, chaining, character-consistency, comfyui, storyboard]
    category: creative
    related_skills: [comfyui]
---

# AI Video Movie Production (chained segments, consistent characters)

Class-level workflow for building LONG AI-generated videos (minutes) from
chained short segments (15s max per generation), with characters and style
kept consistent across every segment. The core insight: generation models cap
out around 4-15s of coherent output, so a 5-minute movie = 20 chained segments
where each segment re-grounds the world from the same anchors.

## When to use

- User wants a multi-minute AI video/movie/short (anything past ~15s).
- User needs the SAME characters/models across multiple generated clips.
- User mentions Minimax H3, MiniMax-H3, Hailuo, or "string small videos together".
- Planning a video pipeline that renders segments on a remote GPU box
  (ComfyUI over the network).

## The core model: Minimax H3 (verified from official docs 2026-08-15)

H3 is omni-modal: text/image/video/audio in -> video + stereo audio out.
Output: 4-15s, up to 2K, 24fps, 32kHz stereo audio, 11 dialogue languages.
This is why "15s segments" is the standard unit — it is the model's ceiling.

TWO VARIANTS = the chaining mechanisms (the whole trick):
- **H3-Base-FL2VA** — first/last-frame mode: 0 images = text-to-video,
  1 image = first-frame-to-video OR **last-frame-to-video**,
  2 images = first+last pinning. The back-to-back chain: feed segment N's
  final frame as the start of segment N+1.
- **H3-Base-Ref2VA** — omni-reference mode: up to 3 video clips (2-15s each)
  + up to 9 images + up to 3 audio clips as references. The model WATCHES
  prior segments (motion-aware continuity — better than a still frame for
  character consistency) and re-grounds from canonical reference images.

Three-module system: H3-Context-IR (hosted preprocessing, NOT open-source,
API-only, quality-critical) -> H3-Base (768p, open) -> H3-Regenerate-2K.
If Context-IR is not available locally, either use the official API for the
prompt-preprocessing step or build your own prompt-builder following their
"Prompting Guidance" — the structured prompt format IS the consistency recipe.

Deployment: official serve is SGLang 4-GPU Ulysses (not single-GPU). The
practical single-GPU path is the Comfy-Org port (`Comfy-Org/MiniMax-H3`,
12.8M downloads): int8_convrot + pruned + fp8 quants, single-file safetensors,
workflow templates `video_minimax_h3_r2v.json` (reference) / `t2v.json`.
Remote access: expose ComfyUI on the LAN with `--listen 0.0.0.0 --port 8188`
(Windows Firewall: `netsh advfirewall firewall add rule name="ComfyUI"
dir=in action=allow protocol=TCP localport=8188`), then drive the REST API
(`POST /prompt`, poll `/history/{prompt_id}`, `GET /system_stats`,
`GET /object_info`). See `references/minimax-h3-remote.md` and
`references/native-h3-nodes-comfyui.md`.

**ComfyUI 0.30.0 ships H3 as NATIVE nodes — no custom pack needed.**
`MiniMaxH3ReferenceToVideo` (ref2va), `MiniMaxH3ImageToVideo` (fl2va),
`MiniMaxH3SigmaShift`, `EmptyMiniMaxH3LatentAV` are all built in. The
Director packs just wrap them. Ready-to-submit 11-node ref2va workflow:
`templates/h3_r2v_segment.json` (strip `_comment` before POSTing).

**DURATION IS THE NODE'S `length` PARAM, NOT THE PROMPT.** The 15s
storyboard text does not set the clip length. `length` = frames at 24fps:
default **124 = ~5s** (the trap — renders come out 5s), trained range
**124–362**, so a movie's 15s segments are exactly **`length: 362`**
(362/24 = 15.08s, snaps to the model's 17k+5 frame grid). Full native chain
(11 nodes incl. the CreateVideo IMAGE→VIDEO bridge, ref2va `<Picture i>`
prompt tags, API image upload, validation-gate debugging):
`references/native-h3-nodes-comfyui.md`.

## The movie bible (write this FIRST, before any rendering)

A production bible has four parts, in this order:

1. **STYLE-LOCK PARAGRAPH** — one prose paragraph (2-4 sentences) pinning the
   world's look: art style ("Pixar-style 3D, squash-and-stretch, warm
   golden-hour"), palette, lighting, tone, negatives ("no text, no subtitles,
   no logos, no horror, no live-action"). This block is **byte-identical in
   every segment prompt** — it is the #1 anti-drift anchor. Treat it as a
   constant, never rewrite per segment.

2. **CHARACTER BIBLE** — per character: name, 1-2 sentence appearance
   description (the model-facing definition that stays consistent), and
   personality. Ground it in any real reference art the user provides
   (colors, markings, props). These descriptions are cited verbatim in every
   segment where the character appears.

3. **BEAT SHEET** — the movie split into N segments of 15s (5 min = 20).
   Per segment, in the H3 plain-text format: Scene (location + who),
   timestamped Storyboard (`[0-2s] Shot 1: ...` breaking the 15s into
   2-4s micro-beats), Camera, Audio, plus the shared style-lock + character
   refs. Only the Scene/Storyboard/Camera/Audio change per segment.

4. **RENDER NOTES** — segment count x 15s = total, the chaining mode
   (FL2VA last-frame vs Ref2VA reference), retake budget (2-3 takes/segment,
   pick best match to bible = ~40 renders for a 5-min movie), post-production
   steps (title cards, concat).

Review the bible WITH the user before rendering anything — they will have
creative direction (title, character names, kid-appropriateness) that must
land before credits burn.

## Chaining recipe (20-segment movie)

```
STEP 1: character bible images first — 3-6 reference frames per character
        (front/side/3-4/expressions). These are the canonical "who is this
        person"; every segment re-cites them (never rely on model memory).
STEP 2: 20 beat-sheet prompts, each = style-lock + character defs + that
        segment's timestamped storyboard.
STEP 3: Segment 1 = text-to-video (or image-to-video from a bible frame).
        Segment N+1 = Ref2VA[bible images + prior segment as reference video]
        (or FL2VA last-frame if reference mode is unavailable). Every
        segment: `length: 362` for 15s on the native nodes (see
        references/native-h3-nodes-comfyui.md for the full node chain).
STEP 4: ffmpeg concat — segments carry native audio, so it's a straight
        concat, then overlay title cards in post.
```

## Production rules (hard-won — treat as hard constraints)

0. **RENDER ON THE DEDICATED GPU BOX, NOT THE GB10 FLEET (user directive 2026-08-15).**
   An operator explicitly stopped image/video generation on the local serving box ("Don't do this on
   GB10 anymore"). The GB10s serve models (qwen3.8-27b, gemma, vLLM) — that's
   their job. Diffusions/video renders go to the RTX 5090 gaming PC
   (ComfyUI-H3). Evidence: Flux fp8 on GB10/sm_121 loaded fine then **silently
   killed the ComfyUI server at the first diffusion step** (log frozen at
   `0/20`, process gone, no OOM trace) — same crash family as the vLLM
   AutoTuner deaths. Don't re-attempt diffusion on GB10.
1. **ACTION DENSITY**: no segment exceeds 2-3 physical actions. Multi-step
   builds (stacking, climbing, constructing) morph the character into the
   prop. Imply construction with a quick cut-in of the finished state; focus
   the prompt on wobble -> collapse -> emerge. Montages cap at 3 gags.
2. **OBJECT PERMANENCE**: props that TOUCH characters (blankets, clothes,
   held objects) melt into fur/cloth. Prompt them as solid simplified shapes
   ("a heavy thick solid red quilt" with clean edges), keep them in frame as
   a solid mass.
3. **NO TEXT IN RENDERS**: AI text = typos ("ZOMBE LLAMS"). Render scenes
   text-free; add title cards/taglines in POST with ffmpeg drawtext (local,
   scriptable, no typos) — no paid editor needed.
4. **DIALOGUE MINIMALISM**: H3 lip-sync is the weakest link. Keep spoken
   lines to 2-4 words max ("Lenny. LENNY." / "Brains!"), lean on physical
   acting, blurbles, sighs, eye-work. The comedy/irony must read visually
   with or without dialogue. Use the `<d>[English] Line.</d>` token format
   for lines that must be spoken.
5. **STATIONARY GAG CHARACTER = cheap reliable renders**: a background
   character who only makes faces (no physics, no motion) gives palate
   cleansers that render reliably and boost runtime.
6. **RETAKES ARE THE BUDGET**: 2-3 takes per segment, pick the best match to
   the bible. 20 segments x 2 = 40 renders is NORMAL. Budget it up front.
7. **Consistency ceiling is honest**: "very good, occasionally imperfect"
   faces, not pixel-perfect. Same-face-across-5-minutes is the hardest open
   problem in video gen; H3's reference modes are among the best tools.

## Character bible generation (no GPU needed)

Use `scripts/gen_character.py` — generates character images via **OpenRouter
image models** (Gemini Nano Banana 2 = `google/gemini-3.1-flash-image`) using
the existing `OPENROUTER_API_KEY` in `~/.hermes/.env`. No FAL key, no local
GPU, no ComfyUI. Verify each render with vision_analyze (anatomy, style) and
re-roll on artifacts. API details + gotchas (image arrives in
`message.images[]`, not `content`): `references/openrouter-image-gen.md`.

## Example

`references/zombie-llamas-bible.md` — the full working example (20-segment
bible for a Pixar-style kid's short, "Zombie Llamas: Just Tired") showing the
style-lock paragraph, character bible, per-segment format, and how a review
(Gemini's) hardened the production rules above.

`references/comfyui-render-debug.md` — ComfyUI execution debugging + LAN
exposure: fp8-embedded-VAE check, the `_comment`-key validator crash, GB10
sm_121 silent server death, and the verified single-IP firewall expose
pattern (ComfyUI has no auth — the firewall IS the ACL).

## Post-production audio (zero-key)

H3's audio VAE output is **near-silent** in practice (~−50 dB mean on the
ComfyUI port) — never plan on usable diegetic sound from renders. Build the
soundtrack in post with the fully-local, no-API-key pipeline: ffmpeg-
synthesized cartoon SFX (`aevalsrc` recipes), archive.org public-domain
ambience (keyless search+download), Hermes TTS lines pitch-shifted into
character voices, all mixed per segment by one spec-driven ffmpeg command.
Full recipes, ffmpeg expression gotchas (comma escaping, `if(lt())` instead
of `<`, aecho on short inputs), and the mixer architecture:
`references/zero-key-audio-post.md`. Working code:
`~/dev/zombie-llamas/audio/` (make_sfx.py, get_ambience.py,
make_voices.py, mix_segment.py).

## Pitfalls

- Don't skip the movie bible review — creative direction (titles, character
  names, age-appropriateness) must land BEFORE rendering.
- Don't let a "blocked" remote GPU stop the research — the workflow design,
  API surface, and chaining mechanics are all documentable without the box.
- Don't render text in-model; always post-process title cards.
- **Segment duration is the node's `length` param, NOT the prompt.** A
  15s storyboard with default `length: 124` yields a 5s clip. Set
  `length: 362` for 15s on every segment (trained range 124–362).
- **`VAEDecode` outputs IMAGE but `SaveVideo` wants VIDEO** — insert a
  `CreateVideo` (fps 24) node between them, or the validator fails with
  `return_type_mismatch`. Rebuild the submitted JSON from the patched
  workflow file (a stale /tmp copy silently re-sends the old graph).
- Don't write multi-action 15s prompts (morph risk); split or imply.
- Don't reuse a past video's subject when the user wants a NEW one — the
  FORMAT transfers, the content does not. Ask for the new topic explicitly.
- **ComfyUI has NO authentication (verified 0.30.x cli_args.py).** No
  password, no token; `--multi-user` is per-user storage, not a login.
  Anyone who can reach the port can queue jobs, browse models/outputs, and
  run code via custom nodes. The firewall rule IS the access control: scope
  to a single IP, Private/Domain profiles only, never port-forward.
- **Workflow JSON gotchas (verified on ComfyUI 0.33/GB10):** a top-level
  `_comment` key breaks the validator (500, `AttributeError: 'str' object
  has no attribute 'get'` — it iterates all top-level keys as nodes). Strip
  `_comment` before POSTing. Single-file fp8 checkpoints EMBED the VAE
  (check via safetensors keys `vae.*`); use `CheckpointLoaderSimple`, not
  UNETLoader+VAELoader (the server lists them under `ckpt_name`, not `unet`).
  Full debugging transcript in `references/comfyui-render-debug.md`.
- **Verify the model is in the server's registry before blaming the
  workflow:** `GET /object_info` shows the real folder/loader mapping
  (e.g. fp8 checkpoint appears under `CheckpointLoaderSimple.ckpt_name`).
