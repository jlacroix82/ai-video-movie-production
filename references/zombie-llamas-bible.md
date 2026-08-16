# Worked example: "Zombie Llamas: Just Tired" (20-segment bible)

The first movie through the ai-video-movie-production workflow (2026-08-15).
Pixar-style kid's short; source art = a "ZOMBIE LLAMAS" poster the user's
daughter made. Format example + proof that a review pass hardens the rules.

## Style-lock paragraph (byte-identical in all 20 segment prompts)
"Pixar-style 3D animated short film, soft and warm kid-friendly look,
squash-and-stretch character animation, expressive cartoon eyes, gentle
golden-hour lighting on a cozy high-desert llama farm with an adobe barn,
wooden corral fence and an old windmill. Two stylized llamas: navy-blue and
slate fur with coral-orange accents on ears and muzzle, large goofy white
buck teeth, wide expressive cartoon eyes. Warm color palette, soft shadows,
bouncy physical comedy. No horror, no gore, no violence — only comedic falls,
soft bangs and silly expressions. No text, subtitles, logos or watermarks of
any kind, no live-action, no realistic fur rendering, keep the playful
animated toy-like texture."

## Character bible
- **Larry** — tall anxious llama, navy fur, coral-orange flame tuft on head.
  Convinced he is becoming a zombie. Has a "survival plan" (a list of snacks).
  The dramatic one. Big buck teeth.
- **Lenny** — shorter, rounder, equally tired best friend. The skeptic. One
  eyebrow permanently raised. Coral-orange ear interiors.
- **Aria** — the human kid (7-ish, overalls, messy hair, kind). Loves her
  llamas, finds everything they do hilarious. Appears in Act 3.
- **Gary** — very old, very judgmental goat. Says nothing. Makes funny faces
  in cutaways ("what is happening" energy). The stationary gag character.

## Story arc (3 acts, 20 segments x 15s = 5:00)
- **Act 1 — The Symptoms** (segs 1-6): Larry wakes weird -> the yawn that
  sounds like a zombie moan -> wakes Lenny -> lists "evidence" (zombie eyes /
  shuffle / moan — all just tiredness) -> declares the plan (a snack list).
- **Act 2 — The Zombie Training** (segs 7-14): shuffle practice, staring
  contest with a chicken (the chicken wins), Gary cutaway, eating "brains"
  (a cauliflower — reads as a brain in silhouette), hay-bale shelter collapse,
  proof keeps failing (3 gags), the argument that ends in a yawn.
- **Act 3 — The Reveal** (segs 15-20): dramatic goodbye -> slow-mo topple into
  an instant snore -> Lenny curls up beside him -> Aria arrives (they stayed
  up all night "guarding the farm" from nothing) -> she tucks them in (solid
  red quilt) -> Gary's zombie-tip-over gag -> END CARD: llamas asleep standing
  up at noon (real llama behavior). Title/tagline overlaid in post:
  "ZOMBIE LLAMAS / Just Tired — Zombies don't nap. Llamas do."

## Per-segment anatomy (the H3 plain-text format)
Each segment = Scene + timestamped Storyboard + Camera + Audio, prefixed by
the style-lock block + character defs. Example (Segment 1 "The Weird Morning"):
- Scene: farm at early golden hour; Larry's head rises from a hay pile,
  eyes half-closed, feels wrong.
- Storyboard: [0-3s] wide shot, farm waking, sun cresting hills.
  [3-7s] close on Larry squinting, eyelids droop, sways.
  [7-11s] blinks slowly, looks at his own hoof like a stranger.
  [11-15s] stands, wobbles, one slow dragging step. Freeze on alarmed face.
- Camera: gentle wide establishing, slow push-in, handheld wobble.
- Audio: birdsong fading, soft wind, one long slow yawn, a tiny "huh?" hum.

## Review-hardening pass (external review, 2026-08-15) — the lessons
An external reviewer (Gemini) validated the bible and flagged AI-video
failure modes; all were folded into the production rules:
1. Action density: seg 11 (shelter build) had 5 actions in one 15s prompt
   (morph risk) -> rewritten to focus on wobble -> collapse -> pop-out, with
   construction implied via cut-in. Montage seg 13 trimmed 4 gags -> 3.
2. Object permanence: blanket over llama fur melts -> prompted as "heavy
   thick solid red quilt" (solid simplified shape with clean edges).
3. Text in renders = typos -> seg 20 renders text-free; title + tagline
   overlaid in post via ffmpeg drawtext (local, no paid editor).
4. Carrot -> cauliflower for the "brains" gag (reads as a brain in
   silhouette; better visual comedy).
5. Dialogue minimalism: spoken lines kept to 2-4 words max, physical acting
   primary (H3 lip-sync is the weakest link) — the one gap the reviewer
   missed; added to the tone rules.

## Production bible location
Full 20-segment bible lives at ~/dev/zombie-llamas/MOVIE-BIBLE.md
(reviewed and patched; next step is character-bible images + seg 1 render via
Ref2VA on the remote ComfyUI box).
