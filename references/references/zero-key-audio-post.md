# Zero-key audio post-production (SFX + ambience + voices, all local)

**⚠️ ROLE CLARIFICATION (2026-08-16):** this is the **FALLBACK / LAYERING**
pipeline, NOT the default. The default is **model-native audio** — MiniMax H3
generates synchronized stereo audio in the joint AV latent; add `VAEDecodeAudio`
+ `SaveAudio` nodes to the workflow so the audio half actually gets decoded
(see `native-h3-nodes-comfyui.md` / `templates/h3_r2v_segment_audio.json`).
Only when the model audio is unusable do you build a post soundtrack: **real**
ambience + **real** SFX + Hermes TTS voices, assembled with one ffmpeg
command per segment. (Chosen 2026-08-15 for the Zombie Llamas project over
Suno/ElevenLabs — the user chose "zero key".)

**⚠️ REALISM IS REQUIRED (user correction 2026-08-15):** the first mix used
the synthesized `aevalsrc` SFX below as the primary layer. The user rejected
the result: *"the audio sounds like computer garbage."* Pure-tone synthesis
(sine sweeps, saw waves) reads as broken, not cartoonish. Use REAL
recordings first: archive.org field recordings (ambience), CC0-tagged
freesound items (SFX — filter strictly by license), or your own Foley.
The `aevalsrc` recipes are now a LAST-RESORT fallback / abstract-riser
toolkit only, and only for sounds a human won't scrutinize.

**⚠️ LICENSE DISCIPLINE (user correction 2026-08-15/16):** archive.org HOSTS
many copyrighted studio libraries (classic cartoon SFX like
`HannaBarberaCartoonSoundFX`) — hosting ≠ public domain. BUT the user has
explicitly decided these classic-cartoon SFX are fine for his project
(*"Add the HB sounds. It's public domain at this point"* — 2026-08-16,
overriding the assistant's caution). He judges the classic Hanna-Barbera
cartoon sound vocabulary as effectively part of the public cultural canon for
this creative project. So: **HB/retro-cartoon SFX are ACCEPTED for the user's
own render projects** — use them freely for character/movie work. Still avoid
clearly-commercial studio masters (e.g. a specific track under active
copyright) and anything behind an explicit rights restriction. Safe defaults
where you lack the user's override: original field recordings (archive.org
`aporee_*` etc.), CC0-tagged freesound, your own Foley. Verify an item's
license metadata before download; big download counts mean nothing for rights.

Working kit (copy/patch into any video project):
`~/dev/zombie-llamas/audio/`
- `get_ambience.py` — archive.org keyless ambience fetch
- `make_voices.py` — raw TTS line → per-character pitch variants
- `mix_segment.py` — spec-driven layered mix (usage + JSON spec format inside)
- `specs/` — one JSON per segment: `{video, out, ambience, ambience_vol,
  events: [{file, t, vol}]}`
- (Legacy, deprecated for primary use: `make_sfx.py` — 21 cartoon SFX via
  ffmpeg `aevalsrc` synthesis. Keep only for fallback risers; see realism
  note above.)

## 1. Synthesized cartoon SFX (ffmpeg `aevalsrc`)

Proven recipes (all `-f lavfi -i "aevalsrc=<expr>:s=48000"`):
- **boing** — `sin(2*PI*(220+380*exp(-3*t)*(sin(2*PI*7*t))+380*t*exp(-1.5*t))*t)*exp(-2.2*t)`
- **thud/bonk** — low sine × fast decay: `sin(2*PI*85*t)*exp(-9*t)`
- **creak** — saw w/ LFO: `(2*mod(t*130,1)-1)*0.6*(1+0.35*sin(2*PI*2.3*t))*min(t/0.4,1)*exp(-0.8*t)`
- **sad_trombone** — saw glissando + vibrato: `(2*mod(t*(196-90*t),1)-1)*(1+0.08*sin(2*PI*5.5*t))*min(t/0.15,1)`
- **rhythmic gates** (steps, flutters) — `0.6*sin(2*PI*70*t)*exp(-14*mod(t,0.42))*if(lt(mod(t,0.42),0.14),1,0)`

**GOTCHA — commas:** ffmpeg splits lavfi `-i` option values on commas, so
function calls inside aevalsrc (`min(a,b)`, `mod(a,b)`) must be escaped as
`\,`. If a wrapper helper auto-escapes commas (`.replace(",", "\\,")`), do NOT
also hand-escape in the source — double escaping (`\\,`) breaks the
expression with a generic "Invalid argument". Pick one strategy.

**GOTCHA — `<` is invalid:** the expression evaluator rejects comparison
operators (`(mod(t,0.42)<0.14)` → `Missing ')'`). Use the ternary form
`if(lt(a,b),1,0)` instead (lt/gt/and are supported, with escaped commas).

**GOTCHA — `aecho` on short inputs** fails ("missing delay samples"); use
`tremolo=f=38:d=0.9` for wobble/scratch effects instead.

## 2. Ambience — archive.org (keyless, public domain)

- Search: `https://archive.org/advancedsearch.php?q=<urlencoded>&fl[]=identifier&fl[]=title&rows=6&output=json`
- File list: `https://archive.org/metadata/<identifier>` → `files[]`; prefer
  an mp3 ≤ ~40 MB (flac/ogg as fallback).
- Download: `https://archive.org/download/<id>/<urlencoded filename>` with a
  descriptive UA header (default Python UA can 403).
- HTTP 500s are transient — retry with backoff and fall back to other items.
- **Always `ffprobe` the download** — corrupt/partial files land silently
  (146 KB mp3 with "Header missing" from a 5.4 MB expected). Verify duration,
  not just size. Re-probe with one `-i` per file; ffprobe rejects multiple
  positional files.
- Verified good: aporee_* Prague morning birds (640 s); "Daytime natural
  ambience - trees in the wind, birds, flies" (896 s).

## 3. Voices — Hermes TTS + ffmpeg pitch shift

- `text_to_speech` tool → mp3 line assets (edge provider, works keyless).
- Per-character variant: `aresample=48000,asetrate=48000*P,aresample=48000,atempo=T,highpass=f=120,lowpass=f=7500`
  Larry (worried tenor): P=1.05–1.12, T=0.90–0.97. Lenny (deadpan flat):
  P≈0.82, T=1.0.
- Pure blurbles ("huh?", sighs) are better synthesized than TTS'd — no
  syllable timing to fight.

## 4. Mix — one ffmpeg command per segment

`mix_segment.py <spec.json>`; spec keys: `video`, `out`, `ambience`,
`ambience_vol` (≈0.25–0.35), `music`/`music_vol` (optional bed), `events` =
`[{file, t, vol}]`.

Filter architecture:
- Per sound input: `[i:a]volume=V,adelay=TTT|TTT,apad[aN]` — adelay is
  milliseconds and stereo needs both channels.
- Beds: `-stream_loop -1 -i` on the input, `volume`, `afade` in/out sized to
  the video duration, `apad`.
- Sum: `amix=inputs=N:duration=longest:normalize=0,atrim=0:DUR,asetpts=N/SR/TB,alimiter=limit=0.95`
- Output: `-map 0:v -c:v copy -map [aout] -c:a aac -b:a 192k -shortest`.

**PITFALL — input-index bookkeeping:** inputs are `[0]=video, 1..N=sounds,
then beds`. Capture the input index BEFORE incrementing it; the label
(`s3`) is for the pad output, not the input specifier — `[s3:a]` or a
post-increment index both fail with "Invalid stream specifier … matches no
streams".

**Real-SFX inputs are often MP3 (hit live 2026-08-16):** the mixer's generic
`-i` + `[idx:a]` handles mp3 input fine (ffmpeg demuxes any format) — you do
NOT need to transcode downloaded HB/freesound mp3s to wav first. Just point
the spec `file:` at the .mp3 and set volumes/`adelay` the same as wav. The
only files that must be wav are ones you rescale or regenerate (voice
pitch-shift intermediates).

**Verify:** `ffmpeg -i out.mp4 -af volumedetect -f null -` — target
mean ≈ −20 to −25 dB, max ≈ −12 dB. If you see −50 dB, the H3 track leaked
through or nothing mixed.

## Movie-bible integration

Per-segment SFX events come from the bible's Audio lines, timed to the
storyboard beats (yawn at 1.8s, thud at 2.5s…). Final titles/taglines are
overlaid with ffmpeg drawtext in the same pass family. The result is a
listen-and-iterate loop: render → frame-eyeball → place SFX → mix → review.
