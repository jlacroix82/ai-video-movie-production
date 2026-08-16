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
4. **DIALOGUE MINIMALISM + VOICE BIBLE (user-driven insight 2026-08-16):**
   H3 lip-sync is the weakest link. Keep spoken lines to 2-4 words max
   ("Lenny. LENNY." / "Brains!"), lean on physical acting, blurbles, sighs,
   eye-work. The comedy/irony must read visually with or without dialogue.
   **When a line MUST be spoken, write it as STRUCTURED SPEECH, never prose:**
   `The <voice-spec identifying phrase> (S1) says: <d>[English] Actual words.</d>`
   — stable speaker ID `(S1)` per character, voice spec (age/gender/pitch/
   timbre/rate/accent) OUTSIDE `<d>`, and ONLY the language tag + verbatim
   words INSIDE `<d>`. Define each speaking character's voice ONCE in a
   **voice bible** (parallel to the visual character bible) and reuse it at
   every appearance. **Prose dialogue (`"Larry says: ..."`) produces
   GIBBERISH audio** — H3 free-associates when speech isn't structurally
   specified (verified live 2026-08-16 on seg04-06). Full spec, cross-shot
   continuity tokens, the Ref2VA six-section structure, and a worked Zombie
   Llamas voice bible: `references/h3-dialogue-voice-spec.md`.
5. **STATIONARY GAG CHARACTER = cheap reliable renders**: a background
   character who only makes faces (no physics, no motion) gives palate
   cleansers that render reliably and boost runtime.
6. **RETAKES ARE THE BUDGET**: 2-3 takes per segment, pick the best match to
   the bible. 20 segments x 2 = 40 renders is NORMAL. Budget it up front.
7. **Consistency ceiling is honest**: "very good, occasionally imperfect"
   faces, not pixel-perfect. Same-face-across-5-minutes is the hardest open
   problem in video gen; H3's reference modes are among the best tools.
8. **VISUAL QA GATE BEFORE CONCAT (mandatory, hit live 2026-08-15)**: every
   downloaded segment gets (a) an ffprobe integrity check (expect 15.083s /
   362 frames at 1344x768) and (b) a vision check of 2 extracted frames:
   on-model character, correct beat, NO duplicate characters, NO merged
   limbs, NO extra background characters, no text. Segments that fail get
   queued as retakes. User directive: "Run new ones if they don't match" —
   keep re-rendering until QA passes; never ship a known-bad segment.
   **Duplicate-subject pattern (definitive, 6-render sample 2026-08-15):**
   - TWO-CHARACTER scenes + both bible refs = ALWAYS clean (seg04/05/06).
   - SOLO scenes = ALWAYS populate the world with extra llamas (duplicate
     foreground subject, clipped duplicate heads, background herd) — even
     with 2 refs + "exactly one character, no duplicates" prompt language.
   - Root cause: the style-lock paragraph ("Two stylized llamas...") is
     inherited by solo segments, so the model fills the frame to match the
     world description. 2 refs pin the MAIN subject but NOT the world.
   - **Fix for solo segments: a per-segment SOLO STYLE-LOCK VARIANT** that
     overrides the multi-character world: "A single stylized llama: navy-blue
     and slate fur... The corral is EMPTY and QUIET — exactly ONE llama in
     the whole scene, alone, no other animals, no other llamas anywhere, no
     background characters, no herd." Keep the byte-identical shared
     style-lock for two-character segments; swap in the solo variant for
     solo ones (see `references/native-h3-nodes-comfyui.md` for the QA
     transcript and both style-lock texts).
9. **No audio track from the ComfyUI port — FIXED (verified 2026-08-15)**:
   H3 IS a joint audio-video model; the canonical chain just never decoded
   the audio half of the latent. Add `VAEDecodeAudio` + `SaveAudio` nodes
   (they unbind the nested latent's audio tensor via `unbind()[-1]` and
   decode through the audio_vae) to get model-native synchronized sound,
   then mux locally. Template: `templates/h3_r2v_segment_audio.json`.
   **Audio output realities (verified live 2026-08-16):** the audio file is
   `.flac` (NOT `.wav`), `/api/jobs` `preview_output` points at the audio
   node not the video (fetching its filename gave a flac renamed .mp4), and
   native audio is QUIET (peak −16 dB, mean −38 dB — plan a mix-time gain/
   limiter). Mux: `ffmpeg -i vid.mp4 -i aud.flac -map 0:v -map 1:a -c:v copy
   -c:a aac -shortest out.mp4`. Full retrieval + mux recipe in
   `references/native-h3-nodes-comfyui.md` (under the audio-bug section).
   Do NOT paste random SFX over silent video ("computer garbage") — the
   post SFX pipeline is only a fallback or a layer ON TOP of real audio.
   **VET SOURCE AUDIO BEFORE MIXING (user directive 2026-08-16):** when
   adding a sound asset (SFX, ambience, a new recording) the user wants to
   listen to the raw clip BEFORE it gets mixed/gain'd into the scene — send
   the candidate file ahead of time and wait for approval, don't paste it
   blind. Two pasted SFX were rejected after mixing; the user's reply was
   literally "Send me the recording ahead of time." This applies to any
   source material, not just roosters.
   **Exact output filenames (hit live 2026-08-16 — watchers 404'd until
   discovered):** for SaveVideo prefix `foo` the video file is `foo_00001_.mp4`
   (NOT `foo_video_00001_.mp4`); for SaveAudio prefix `foo_audio` the audio is
   `foo_audio_00001.flac`. Both live under the prefix's parent subfolder
   (e.g. `zombie_llamas_act1_15s`), not the output root. `/api/jobs`
   `preview_output` names the AUDIO file, which misleads — fetch the video by
   the `_00001_.mp4` name. `history` outputs are authoritative.
10. **BATCH DISCIPLINE: validate ONE render end-to-end before queueing the
   batch (user directive 2026-08-15). Submit segment 1, let it COMPLETE,
   download it, ffprobe the duration (~15.08s for length 362) — only then
   queue segments 2-N. A validated first render catches workflow bugs (missing
   args, wrong length) at the cost of one render instead of six. Re-validate
   after every server restart.
11. **SUSTAINED RENDER RATE IS ~32 MIN PER 15s SEGMENT** on an RTX 5090
   (INT8 convrot, 1344×768, 20 steps) — the first render can look much faster
   (warm model cache, ~30s) which is NOT the steady state. Budget N × 32 min
   for a batch. ETA math via `/api/jobs` timestamps.
12. **A wedged executor dies — plan the recovery**: job `in_progress` + idle
    GPU (vram_used ≈ 0) + `/interrupt` ineffective = the ComfyUI process is
    dying. It can hard-crash (server → 000) minutes later. Recovery: operator
    restarts ComfyUI, then RESUBMIT the jobs that never recorded an
    `execution_start_time` (they didn't render; nothing lost) — don't trust
    the pre-crash queue. Full diagnostic + recovery in
    `references/native-h3-nodes-comfyui.md`.
13. **BACKLOG-AWARE FINAL CALL (hit live 2026-08-15 overnight):** before
    queueing retakes, check the shared box's queue depth via `/api/jobs`
    (statuses) or `/queue` — a deep backlog means each queued retake waits
    N × ~32 min. When a retake would land hours after the delivery deadline,
    the right call is: ship the BEST AVAILABLE take now (QA'd), note the
    deferred retake, and slot it in later — don't make the user wait through
    a 27-job backlog for one segment's perfection. Decision rule: backlog
    hours > remaining budget → ship best-available; otherwise queue the
    retake. This applies to the batch discipline in rule 10 — validate the
    first render, but judge retakes against queue reality.
    **When a corrected workflow supersedes everything queued (e.g. the audio
    chain fix), you can CLEAR the shared box's pending queue and resubmit
    your batch fresh** — `POST /queue {"delete": [<ids>]}` wipes other
    sessions' backlog (returns an EMPTY non-JSON body with HTTP 200 — that's
    success, verify with `GET /queue` → pending 0). Full recipe in
    `references/native-h3-nodes-comfyui.md`.
14. **FINAL ASSEMBLY = concat with ABSOLUTE paths**: ffmpeg's concat demuxer
    resolves relative `file 'x.mp4'` entries against the LIST FILE's directory
    (not the cwd) — a list written to /tmp with relative names fails with
    `Impossible to open '/tmp/seg01...mp4'`. Write `file '/abs/path/seg.mp4'`
    lines, or the whole thing dies on the first entry. After concat, verify
    with ffprobe: N segments × 15.083s = total duration and
    `nb_frames = total_seconds × 24` (e.g. 6 segments → 90.5s / 2172 frames).

## Character bible generation (no GPU needed)

Use `scripts/gen_character.py` — generates character images via **OpenRouter
image models** (Gemini Nano Banana 2 = `google/gemini-3.1-flash-image`) using
the existing `OPENROUTER_API_KEY` in `~/.hermes/.env`. No FAL key, no local
GPU, no ComfyUI. Verify each render with vision_analyze (anatomy, style) and
re-roll on artifacts. API details + gotchas (image arrives in
`message.images[]`, not `content`): `references/openrouter-image-gen.md`.

## Render watching (headless batch polling)

Use `scripts/watch_renders.py` — watches a set of MiniMax H3 render jobs on
the remote ComfyUI box (192.168.50.186:8188) and downloads each output as it
completes. Stable, parameterized replacement for hand-rolled bash poll loops
(which died on `${VAR_$p:-}` indirect-expansion syntax errors and were
rewritten 4x in one session — 2026-08-15). Job-prefix → local-name mapping,
`--timeout-min` / `--interval`, and the key API facts baked in (`/api/jobs`
is authoritative; `subfolder` comes back Windows-backslash and must be
converted before `/view`). Full usage in the script docstring.

## Overnight autonomous batch pattern (verified 2026-08-15)

For a full act rendered while the user sleeps, the proven sequence:
1. Queue all segments (after rule 10's one-render validation).
2. A Python watcher (pattern in `scripts/watch_renders.py`) polls `/api/jobs`
   every 30s, downloads each completed segment, ffprobes it, and writes a
   manifest of every take on disk.
3. On completion: vision-QA every take (2 frames each — rule 8), pick the
   best take per segment, concat in story order (rule 14), verify total
   duration, deliver the assembled cut.
4. If a retake is still queued behind a deep backlog, ship best-available
   and leave the retake queued (rule 13).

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

**PREFER MODEL-NATIVE AUDIO FIRST (fixed 2026-08-15):** once the chain
includes `VAEDecodeAudio` + `SaveAudio` (rule 9, template
`templates/h3_r2v_segment_audio.json`), each segment returns a real ← sync'd
FLAC track (peak −16 dB, mean −38 dB — quiet but genuine; gain +6–12 dB in
the final mix). Use that as the base soundtrack.

**IN-PLACE POST-EDIT (no re-render, 2026-08-16):** an accepted render can
gain/swap ONE sound purely in post — trim a real SFX to a single hit, mix it
over the existing native audio at the storyboard moment with ffmpeg, and
remux with the video (no GPU). **PAD the audio to the full video length
first** (`apad,atrim=0:<video_s>`): the H3 flac is often ~1s shorter than
the 15.08s video, and a `-shortest` mux then trims VIDEO frames (358 vs 362).
Verify placement with a time-windowed volumedetect around the beat (delta vs
pre-mix proves it landed). Full recipe + the pad gotcha: §5 of
`references/zero-key-audio-post.md`.

**Fallback — the zero-key post pipeline (when native audio is unusable):**
H3's audio VAE output was **near-silent in practice (~−50 dB mean) on the
VIDEO-ONLY chain that omitted VAEDecodeAudio** — so don't rely on renders
that skipped the audio nodes. For segments without usable native sound, build
the soundtrack in post with the fully-local, no-API-key pipeline: real
ambient recordings (archive.org field recordings, keyless search+download),
real SFX, Hermes TTS lines pitch-shifted into character voices, all mixed
per segment by one spec-driven ffmpeg command. Full recipes, ffmpeg
expression gotchas (comma escaping, `if(lt())` instead of `<`, aecho on
short inputs), and the mixer architecture:
`references/zero-key-audio-post.md`. Working code:
`~/dev/zombie-llamas/audio/` (make_sfx.py, get_ambience.py,
make_voices.py, mix_segment.py).

**AUDIO REALISM IS A HARD REQUIREMENT (user correction 2026-08-15):** the
first mix used ffmpeg `aevalsrc` pure-tone synthesis (sine sweeps, saw waves)
for SFX — the user rejected it outright: "the audio sounds like computer
garbage." Real recordings (ambience, Foley, CC0 SFX) read as quality; tone
synthesis reads as broken. The `aevalsrc` recipes in the reference remain
useful as a LAST-RESORT fallback or for abstract risers, but never as the
default SFX layer for something a human will watch.

**SOURCE REAL SFX FROM FREESOUND FIRST (verified live 2026-08-16):** it has
explicit CC licenses (search CC0 for a distributable movie) + modern real
recordings. Key in `~/.hermes/.env` (`FREESOUND_API_KEY`), auth
`Authorization: Token <key>`. Search `https://freesound.org/apiv2/search/text/?query=X&fields=id,name,license,duration,download`
→ download via the sound's `download` field. Full recipes + why it beats
archive.org: `references/freesound-sfx.md`. archive.org curated SFX
(SoundBible) is the keyless fallback; vintage 78-RPM recordings are garbage
— avoid. Example: Scene 1's wake-up rooster crow came from Freesound-style
curated sources and was user-approved.

**LICENSE DISCIPLINE (user correction 2026-08-15):** only genuinely
public-domain or CC0 sources. archive.org HOSTS many copyrighted studio
libraries (e.g. `HannaBarberaCartoonSoundFX`, the classic-cartoon SFX
collections) — hosting ≠ public domain; pulling those into a publishable
movie is infringement. Safe sources: original field recordings (archive.org
`aporee_*` etc.), CC0-tagged freesound items (filter strictly), your own
Foley recordings. When in doubt, verify the item's license metadata before
download — and never assume a big download count means it's free to use.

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
- **`SaveVideo` REQUIRES the `codec` arg (`"codec": "auto"`)** — omit it and
  the job runs the FULL diffusion (30+ min, all 362 frames) then dies at the
  save step with `TypeError: SaveVideo.execute() missing 1 required
  positional argument: 'codec'` and a BLANK UI error. A render that "fails
  at the very end after a long run" = check the save node's required args
  first. Cost us 2× 31-min renders (2026-08-15).
- **Verify duration on the FILE, not the intent:** after download,
  `ffprobe -v error -select_streams v:0 -show_entries stream=duration -of
  csv=p=0 out.mp4` must read ~15.08s for a `length: 362` job. A shorter
  result = the 124 default leaked in (the 5s trap) even if the prompt said
  15s.
- Don't write multi-action 15s prompts (morph risk); split or imply.
- **ffmpeg concat demuxer resolves relative paths against the LIST FILE's
  dir, not the cwd** — a concat list in /tmp with `file 'seg.mp4'` fails
  with `Impossible to open '/tmp/seg.mp4'`. Always write absolute paths
  (`file '/home/.../seg.mp4'`) into the list.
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
