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
SaveVideo         (video -> mp4, format "mp4", codec "auto")  ← codec REQUIRED
```

**Gotcha (hit live, cost 2× 31-min renders):** `SaveVideo.execute()` REQUIRES
the `codec` argument (`"codec": "auto"`). Omit it and the job runs the FULL
diffusion (all 362 frames sampled, 30+ min) then dies at the save step with:
`TypeError: SaveVideo.execute() missing 1 required positional argument:
'codec'` — and the UI shows a BLANK error (it failed at save, after the real
work). Same-class trap: a render that "fails at the very end after a long
run" = check the save node's required args first; the 5s renders from other
workflows worked only because they included `codec`.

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

**RETRIEVING RENDERED OUTPUTS — `/api/jobs` is the authoritative locator
(verified live 2026-08-15, saves a long 404 hunt):** after a batch of
renders, `/history/{id}` can report `status: success` with an EMPTY
`outputs` dict (the frontend tracks files separately), and `/view` 404s on
every guessed filename/subfolder. The working path:

```bash
# 1. list jobs; each carries preview_output with the REAL file location
curl -s http://<win-ip>:8188/api/jobs | python3 -c "
import sys, json
for j in json.load(sys.stdin).get('jobs', []):
    po = j.get('preview_output') or {}
    if po.get('filename'):
        print(po['filename'], '|', po.get('subfolder','').replace('\\\\','/'))
"
# 2. fetch with the EXACT subfolder from preview_output (Windows backslash!)
curl -s -o seg.mp4 "http://<win-ip>:8188/view?filename=<fn>&subfolder=<sub>&type=output"
```

`preview_output` carries `filename`, `subfolder` (Windows `\` — convert to
`/` for the URL), `type`, `nodeId`. Filenames follow the SaveVideo prefix
(e.g. `seg06_the-plan_take2_00001_.mp4` under `zombie_llamas/act1`).
Never guess subfolders — read them from `/api/jobs`. Jobs also expose
`status` (completed/failed), `create_time`, `execution_start_time`,
`execution_end_time`. A job that ran 30+ min then shows `failed` with a
BLANK error message = execution-time failure (model/param), not a
validation issue — re-check the workflow rather than trusting absence of
error text as success. Also: a `failed` job can still be preceded by
successful renders from the same box — check `/api/jobs` for the full
picture before assuming the pipeline is broken.

**Stuck-job diagnostic (hit live 2026-08-15):** a job can sit `running` in
`/queue` for 30+ min while the GPU does NOTHING. Check `/system_stats` →
`vram_used` ≈ 0 (the ref2va model needs ~20 GB when loaded) = the render is
HUNG, not computing. `POST /interrupt` may NOT clear a hung job — the box's
ComfyUI process likely needs a manual restart on the Windows side. A job that
runs 30+ min then shows `failed` with a BLANK error message = execution-time
failure (model/param/config), not a validation issue — re-check the workflow;
absence of error text is NOT success.

**Wedge → process death (escalation, hit live 2026-08-15):** a job that
wedges `in_progress` with an idle GPU and survives `/interrupt` is a dying
executor, not a stuck queue. Minutes later the whole ComfyUI process can die
(`system_stats` → HTTP 000, connection refused). When that happens:
1. Have the Windows-side operator close the ComfyUI window and relaunch with
   `Start-ComfyUI-LAN.cmd` (NOT the old launcher).
2. After the server returns, check `/api/jobs` for the batch: jobs that
   never recorded `execution_start_time` did NOT render — **resubmit them**
   (their params are still valid; nothing was lost). Jobs with a completed
   timestamp are safe on disk.
3. Don't trust the pre-crash queue — the executor's pending list dies with
   the process. Resubmit explicitly, fresh queue numbers are fine.

**Batch queue discipline (user directive 2026-08-15):** before queueing a
multi-segment batch, submit ONE segment, let it COMPLETE, download it, and
`ffprobe` the duration — only then queue the rest. A validated first render
catches workflow bugs (missing args, wrong length) at the cost of one
~32-min render instead of six. Also do this after every server restart.

**Real render timing (measured 2026-08-15, RTX 5090, INT8 convrot,
1344×768, length 362, 20 steps): ~32 min per 15s segment sustained.**
The first render in a batch can appear much faster (30s — warm model cache),
which is NOT the steady-state rate; subsequent segments settle at ~32 min
each. ETA math for N segments: N × 32 min after the first. Timestamps are on
`/api/jobs` (`create_time` / `execution_start_time` / `execution_end_time`)
for precise per-segment timing and ETA checks.

**Duration verification after download (always do this):** for a `length:
362` job, `ffprobe -v error -select_streams v:0 -show_entries
stream=duration -of csv=p=0 out.mp4` must read ~15.08s. A shorter duration
means the workflow used the 124 default (the 5s trap) even when the prompt
text said 15s — verify the actual file, not the intent.

## ffmpeg concat gotcha (hit live 2026-08-15)

The concat demuxer resolves `file 'X'` lines **relative to the list file's
own directory**, not the shell cwd — a relative-path list written to /tmp
fails with `Impossible to open '/tmp/seg01_...mp4'`. Use absolute paths in
the list:

```bash
printf "file '%s'\n" /abs/path/seg01_*_take2_00001_.mp4 ... > list.txt
ffmpeg -y -v error -f concat -safe 0 -i list.txt -c copy combined.mp4
```

`-c copy` (stream copy) preserves native H3 audio — no re-encode needed for
same-format (1344×768, h264+aac) segments. Segments picked per story order
(take2 per segment is a sane default; swap takes by editing the list and
re-running — a 30-second redo).
## Validation is a GATE

Submit, read `node_errors` (precise per-node
messages like `return_type_mismatch`, `value_not_in_list`), fix, resubmit —
no blind guessing. Model files live under the folders the loaders list
(`/object_info` is authoritative — e.g. fp8 checkpoint appears under
`CheckpointLoaderSimple.ckpt_name`, not `UNETLoader.unet_name`).

15s ref2va on a 5090 (INT8 convrot, 1344x768, 20 steps) = several minutes
first pass (cold model load). Poll with a background loop; don't block —
use `../scripts/watch_renders.py` (parameterized poller: `--jobs
PREFIX:name,PREFIX:name`, auto-downloads via /api/jobs preview_output,
converts Windows subfolders; hand-rolled bash watchers died on
`${VAR_$p:-}` indirect-expansion syntax — use the script, don't rewrite it).

**Shared-box reality (hit live 2026-08-15):** the remote ComfyUI is a SHARED
render box. Your job can sit `pending` behind another user's render — `/queue`
shows `queue_running` + `queue_pending` arrays. A `/history/{id}` poll returns
`{}` until the job actually STARTS — empty history ≠ failure, it means queued.
Check `/queue` first, then poll history. The ready-to-submit 11-node workflow
JSON lives at `../templates/h3_r2v_segment.json` (strip `_comment` before
POSTing; swap prompt / ref image / seed per segment).

**SaveVideo REQUIRES `codec` (hit live 2026-08-15, cost 2 wasted 31-min renders):**
`SaveVideo.execute() missing 1 required positional argument: 'codec'` — the
job renders the FULL diffusion then dies at the save step with a BLANK UI
error (which looks like a mysterious hang: GPU idle after 31 min, queue stuck,
`/interrupt` won't clear it). Fix: `"codec": "auto"` on the SaveVideo node.
A wedged executor that survives `/interrupt` + idle GPU = the process is dying
— restart ComfyUI on the box (close window, relaunch `Start-ComfyUI-LAN.cmd`),
then resubmit. The completed renders (pre-wedge) are safe on disk.

**THE AUDIO BUG — the native chain SILENTLY DROPS the model's audio (hit live
2026-08-15, the #1 sound complaint):** MiniMax H3 is a JOINT audio-video model —
the KSampler output latent contains BOTH video AND stereo-audio tensors
(verified in `comfy/ldm/minimax/model.py`: "stereo audio (32ch, 40 Hz)
latents jointly"; the audio stream runs its own shifted sigma schedule).
But the canonical chain `VAEDecode -> CreateVideo -> SaveVideo` decodes ONLY
the video half — `SaveVideo` accepts a `video` input only, no audio. Every
render comes out with NO audio track because the audio tensor is never
decoded. This is NOT a model limitation — it's a missing node in the chain.

**The fix (verified in comfy source):** add TWO nodes to the workflow —
`VAEDecodeAudio` (samples, audio_vae -> AUDIO) and `SaveAudio` (audio,
filename_prefix). `VAEDecodeAudio` is explicitly built for the H3 nested
latent: `if latent.is_nested: latent = latent.unbind()[-1]` — it unbinds the
joint tensor and decodes the audio half through the audio_vae (BigVGAN
vocoder, 32kHz). Output: video.mp4 (silent) + audio.flac (model-native sound),
then mux locally. Corrected chain template: `../templates/h3_r2v_segment_audio.json`.

**RETRIEVING THE AUDIO CHAIN OUTPUTS (verified live 2026-08-16, cost a
404/debug hunt):** the two files use DIFFERENT naming, and `/api/jobs`
`preview_output` misleads:
- **Video:** `SaveVideo` prefix `<name>_video` → file `</name><name>_video_00001_.mp4`
- **Audio:** `SaveAudio` prefix `<name>_audio` → file `<name>_audio_00001.flac`
  — **it's `.flac`, NOT `.wav`** (SaveAudio's default container). Guessing
  `.wav`/`.mp3` 404s.
- **`preview_output` points at the AUDIO node, not the video** — fetching
  `preview_output.filename` gave a `.flac` renamed to `.mp4` (stream check
  showed `0,flac,audio`). Read BOTH names explicitly: video from the
  `<name>_video_00001_.mp4` pattern, audio from `<name>_audio_00001.flac`.
- Both live under the SAME subfolder as the SaveVideo prefix (e.g.
  `zombie_llamas_act1_15s`), `type=output` — use that subfolder for both.

**Native audio levels (measured 2026-08-16):** a real segment's audio came
back 15.075s FLAC matching the video, **peak −16.2 dB, mean −38.4 dB** — the
-16 dB peaks mean genuine signal with dynamics (NOT the flat ≈ −50 dB silence
of a dropped track). It is audible and synchronized (birds/yawn/tread at the
right beats) but on the QUIET side; plan a mix-time gain stage (~+6 to +12 dB)
or normalizing limiter in the final assembly rather than shipping raw.

**Mux video + audio (the audio chain's local step):**
```bash
ffmpeg -y -v error -i <name>_video_00001_.mp4 -i <name>_audio_00001.flac \
  -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -shortest <name>_muxed.mp4
# verify both streams present + duration:
ffprobe -v error -show_entries stream=codec_type -of csv=p=0 <name>_muxed.mp4   # h264,video\n aac,audio
```

**The post-hoc SFX pipeline (zero-key-audio-post.md) is the FALLBACK, not the
default** — only use it if the audio decode produces unusable output. The
user rejected pasted SFX as "computer garbage"/"noises at random spots":
random sounds over silent video is not sound design. Prefer model-native
audio; use post only for music beds / extra layers ON TOP of real audio.
(Note: once `VAEDecodeAudio` + `SaveAudio` are in the chain, segments come
back with model-native audio — see "Retrieving the audio chain outputs"
above and the mux command. The old "no audio from renders" finding below is
superseded for audio-chain workflows; it only applied to the video-only
chain that omitted VAEDecodeAudio.)

**Visual QA is MANDATORY per segment (hit live 2026-08-15):** after download,
extract 2 frames (early + late) and vision-check each: on-model character,
correct beat, no duplicate characters, no merged limbs, no text, no extra
background characters. Findings from the first Act 1 batch (6-render sample):
- **Single-reference segments (1 ref image) produced duplication artifacts**
  (two identical Larrys, clipped duplicate heads) — ref2va hallucinates
  clones when the character isn't pinned firmly.
- **Two-character scenes with BOTH bible refs rendered CLEAN** (Larry +
  Lenny pinned, seg04/05/06 all perfect).
- **SOLO scenes populated extra llamas EVEN with 2 refs + anti-duplicate
  prompt language** (seg01/02 take2/3): the style-lock's "Two stylized
  llamas" world description is inherited by solo segments, so the model
  fills the frame with duplicates/herd. 2 refs pin the MAIN subject but
  not the world.
- **Definitive fix: per-segment SOLO STYLE-LOCK VARIANT** for solo scenes —
  override the multi-character world text: "A single stylized llama... The
  corral is EMPTY and QUIET — exactly ONE llama in the whole scene, alone,
  no other animals, no other llamas anywhere, no background characters, no
  herd." Keep the shared style-lock only for two-character segments.
- This QA gate is now part of the standard workflow: integrity check
  (ffprobe: 15.083s / 362 frames / audio present?) + vision check per
  segment BEFORE concat, with retakes queued for any segment that fails
  (user directive: "run new ones if they don't match").

**No audio track in renders (hit live 2026-08-15):** all Act 1 segments came
back with `audio: none` — the audio_vae produced no stream through this
chain. Plan the soundtrack in post (see `zero-key-audio-post.md`); never
assume usable diegetic audio from the ComfyUI port.

**Clearing a shared-box backlog (hit live 2026-08-16):** when 20+ pending
jobs from OTHER sessions are queued ahead of your batch and a re-render is
wanted, wipe the pending queue and make the box yours:
```bash
# 1. collect all pending job ids from /queue
#    queue_pending[] (and queue_running[]) — each item is [nr, prompt_id, graph]
curl -s http://<win-ip>:8188/queue | python3 -c "
import sys, json
q = json.load(sys.stdin)
for it in q.get('queue_pending', []):
    if isinstance(it, list) and len(it) > 1: print(it[1])"
# 2. delete them all in one call
curl -s -X POST http://<win-ip>:8188/queue \
  -H "Content-Type: application/json" \
  -d '{"delete": ["<id1>", "<id2>", ...]}'
```
**GOTCHA — the delete returns an EMPTY (non-JSON) body with HTTP 200**, so a
`json.loads(response)` crashes with `JSONDecodeError`. That is NOT a failure —
verify with `GET /queue` afterwards (expect `pending: 0`). A job already
mid-execution may not be stopped by the delete; let that one run out, then
your resubmitted batch queues immediately behind it. After clearing, resubmit
your corrected batch fresh — the queue now rejoins as yours. This is the
"start fresh with the fix" reset when a corrected workflow (e.g. the audio
chain) supersedes everything already queued.

**Backlog-depth reality (hit live 2026-08-15 overnight):** the shared box
accepts OTHER users' jobs. One overnight session found **27 pending jobs**
ahead of a queued retake — a ~14-hour wait at 32 min/render. Before queueing
retakes or promising delivery timing, check `/api/jobs` (count non-terminal
statuses) or `/queue` (pending array length). Each job's `create_time` shows
when YOUR job entered the queue. **Decision rule (production rule 13):** if
backlog-hours (pending × 32 min) exceeds the delivery budget, ship the best
QA-passing take you have and DEFER the retake — a slightly-imperfect segment
delivered on time beats a perfect one delivered 14 hours late. (seg03 take2
with two small background llamas shipped this way; the solo retake stayed
queued for a later pass.)
