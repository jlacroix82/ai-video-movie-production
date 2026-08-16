# AI Video Movie Production

**Build long AI-generated movies (minutes) from chained short segments with consistent characters.**

A production-grade workflow for creating multi-minute AI videos by chaining 15-second generations — with the same characters, style, and world kept consistent across every segment. The method is model-agnostic and proven against **MiniMax H3** running natively in **ComfyUI** on a single GPU (verified live on an RTX 5090).

---

## The problem

Generation models cap out around 4–15s of coherent output. A 5-minute movie = ~20 chained segments. The hard part is **character consistency**: each segment must re-ground the world from the same anchors, or faces drift, styles morph, and props melt.

## The method (4 parts)

1. **Movie Bible** — written *before* any rendering:
   - **Style-lock paragraph**: one byte-identical prose block pinning the world's look (art style, palette, lighting, tone, negatives). Copied verbatim into every segment prompt — the #1 anti-drift anchor.
   - **Character Bible**: per-character appearance definitions + canonical **reference images** (the "who is this person" source of truth).
   - **Beat sheet**: the movie split into 15s segments, each with timestamped storyboard (`[0-2s] Shot 1: ...`), camera, and audio.
   - **Render notes**: segment count, chaining mode, retake budget (2-3 takes/segment is normal).
2. **Character Bible Images** — generate via `scripts/gen_character.py` (OpenRouter image models, no GPU needed). Every segment re-cites these — never rely on model memory.
3. **Chained Rendering** — Segment 1 = text/image-to-video. Segment N+1 = reference-to-video with [bible images + prior segment] as references. See `templates/h3_r2v_segment.json` for the ready-to-submit workflow.
4. **Post-production** — title cards overlaid with ffmpeg drawtext (AI text = typos), segments concatenated (they carry native audio).

## Why MiniMax H3

- Omni-modal: text/image/video/audio in → **video + stereo audio** out
- 4–15s output at 24fps, up to 2K — 15s segments are the model's ceiling
- Two reference variants that make chaining possible:
  - **FL2VA** — first/last-frame mode (feed segment N's final frame to start N+1)
  - **Ref2VA** — omni-reference: up to 3 video clips + 9 images + 3 audio clips; the model *watches* prior segments (motion-aware continuity)
- Ships as **native ComfyUI nodes** (0.30.0+) — no custom packs needed

## Quick start

```bash
# 1. Character bible images (needs OPENROUTER_API_KEY in ~/.hermes/.env)
python3 scripts/gen_character.py larry 42

# 2. Drive a remote ComfyUI (H3 native nodes, --listen 0.0.0.0 --port 8188)
curl -s -X POST http://<gpu-box>:8188/upload/image -F "image=@bible_larry.png" -F "type=input"
# submit templates/h3_r2v_segment.json (strip _comment first!) via POST /prompt
# poll GET /history/<prompt_id> until success, fetch via /view
```

See `SKILL.md` for the complete method, production rules, and pitfalls.

## Production rules (hard-won)

- **Duration is the node's `length` param, NOT the prompt** — `124` frames ≈ 5s (default trap), `362` ≈ 15s. A 15s storyboard with the default length renders 5s.
- **Action density**: ≤2-3 physical actions per segment or the character morphs into the prop.
- **Object permanence**: props touching characters melt into fur/cloth — prompt them as solid simplified shapes.
- **No text in renders**: AI text = typos. Title cards in post via ffmpeg drawtext.
- **Dialogue minimalism**: 2-4 word lines max; lean on physical acting (H3 lip-sync is the weak link).
- **Render on a dedicated GPU box** — the serving fleet stays on serving duty.
- **ComfyUI has NO authentication** — the firewall rule IS the access control (single-IP scope).

## Repository layout

```
SKILL.md                        The full method (bible -> chain -> pitfalls)
scripts/gen_character.py        Character bible images via OpenRouter
templates/h3_r2v_segment.json   Ready-to-submit 11-node H3 ref2va workflow
references/
  native-h3-nodes-comfyui.md    Native H3 nodes: schemas, duration fix, full chain
  minimax-h3-remote.md          LAN driving of remote ComfyUI
  comfyui-render-debug.md       Execution debugging + safe LAN exposure
  openrouter-image-gen.md       Character image generation gotchas
  zero-key-audio-post.md        No-API-key soundtrack pipeline (ffmpeg + archive.org)
  zombie-llamas-bible.md        Full working example bible
```

## Example

`references/zombie-llamas-bible.md` — a complete 20-segment Pixar-style kid's short bible ("Zombie Llamas: Just Tired"), showing the style-lock paragraph, character bible, per-segment format, and how an external review hardened the production rules. The first act (segments 1-6, 2 takes each) was rendered end-to-end on an RTX 5090 to validate the pipeline.

## License

MIT
