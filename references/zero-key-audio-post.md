# Zero-key audio post-production (SFX + ambience + voices, all local)

Context: MiniMax H3's audio VAE output is **near-silent** (mean ≈ −50 dB
measured on a 5.2s clip) — never plan on usable diegetic audio from renders.
Every segment's soundtrack is built in post. This is the no-API-key pipeline:
synthesized cartoon SFX + archive.org public-domain ambience + Hermes TTS
voices, assembled with one ffmpeg command per segment. (Chosen 2026-08-15 for
the Zombie Llamas project over Suno/ElevenLabs — the user picked "zero key".)

Working kit (copy/patch into any video project):
`~/dev/zombie-llamas/audio/`
- `make_sfx.py` — 21 cartoon SFX via ffmpeg synthesis (deterministic, regen)
- `get_ambience.py` — archive.org keyless ambience fetch
- `make_voices.py` — raw TTS line → per-character pitch variants
- `mix_segment.py` — spec-driven layered mix (usage + JSON spec format inside)
- `specs/` — one JSON per segment: `{video, out, ambience, ambience_vol,
  events: [{file, t, vol}]}`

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

**Verify:** `ffmpeg -i out.mp4 -af volumedetect -f null -` — target
mean ≈ −20 to −25 dB, max ≈ −12 dB. If you see −50 dB, the H3 track leaked
through or nothing mixed.

## Movie-bible integration

Per-segment SFX events come from the bible's Audio lines, timed to the
storyboard beats (yawn at 1.8s, thud at 2.5s…). Final titles/taglines are
overlaid with ffmpeg drawtext in the same pass family. The result is a
listen-and-iterate loop: render → frame-eyeball → place SFX → mix → review.
