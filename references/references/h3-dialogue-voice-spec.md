# H3 dialogue & voice spec (speaker IDs + voice bible) — official, distilled

Source: MiniMax-AI/MiniMax-H3 repo → `.agents/skills/h3-prompt-writing/` →
`references/ref-en.txt` (full-reference/Ref2VA) and `references/base-en.txt`
(shared shot/speaker/dialogue grammar). These are the AUTHORITATIVE prompt
structures — reading them is worth it before a dialogue-heavy project.

## Why this matters (what happened when it was ignored)

Dialogue written as PROSE — `"Larry says: It is happening, Lenny."` — gets NO
structured speech instruction from H3, so the model free-associates the audio:
**voices come out as gibberish/hallucinated near-words.** Verified live on
seg04-06 of Zombie Llamas (2026-08-16): every "voice" was jibberish, not
real words. The root cause is a MISSING prompt structure, not a model that
can't do speech — H3 is omni-modal with 11 dialogue languages.

## The voice bible (user-driven insight 2026-08-16)

Treat H3 like a voice-casting director, not a speech box. Each speaking
character needs a **stable speaker identity + voice spec**, defined ONCE and
reused at every appearance. This is a first-class part of the movie bible,
parallel to the character (visual) bible.

## The exact format

```
The <IDENTIFYING PHRASE + VOICE SPEC> (S1) says: <d>[English] Actual words.</d>
```

Concrete (from the official examples):
```
The young woman with a quiet, breathy voice (S1) says: <d>[English] I get off at the next station.</d>
The two children (S1,S2) shout together, <d>[English] Wait for us!</d>
```

Voiceover (add lip-closure lock):
```
The man (S1) says in an off-screen voiceover: <d>[English] I still remember that road.</d> while his lips remain completely closed.
```

## The rules (from base-en.txt §4.4 — treat as binding)

1. **Stable speaker IDs** `(S1)`, `(S2)`: every character who vocalizes gets
   an ID, kept the SAME across all shots. Compound IS `(S1,S2)` when they
   speak together. Characters who never vocalize get NO ID.
2. **Voice spec OUTSIDE `<d>`**: when a speaker first appears, give identity
   + voice from the audio context: character type, age, gender, on/off-screen,
   **pitch, timbre, speaking rate, accent, delivery**. Put the identifying
   phrase, the action, and the delivery OUTSIDE `<d>`.
3. **Inside `<d>`, ONLY the language tag + verbatim words**: `<d>[English]
   I get off at the next station.</d>`. Preserve every original word and
   punctuation verbatim — do not translate or rewrite dialogue. (Scene text
   stays in the writing language; dialogue stays in its own.)
4. **Keep the language realistic**: `[English]` / `[French]` etc. = the
   actual language of the line.

## Accents (UK / Australian / etc.)

- **Accents are free-text natural-language descriptors, NOT an enum.** There
  is no fixed dropdown of available accents — you write the desired accent in
  the identifying phrase and H3 attempts it. So:
  `The tall anxious llama with a nervous reedy tenor and a mild British accent (S1) says:`
  `The short round llama with a flat deadpan monotone and a relaxed Australian drawl (S2) says:`
- H3 natively supports **11 dialogue languages** (Arabic, Chinese, English,
  French, German, Italian, Japanese, Korean, Portuguese, Russian, Spanish;
  others "to varying degrees") — the `[English]` tag selects the language.
- **Caveat (honest):** because accents are described in prose, results are
  probabilistic — the model attempts "British"/"Australian" but it is NOT a
  guaranteed exact dialect, and accent fidelity on the ComfyUI port is
  unverified. Test with a quick line before committing an accent as a
  character-defining choice. Distinct accents between characters still help
  separate voices even if each is approximate.

## Cross-shot continuity tokens

- `<scenetrans>` at both sides of a cut where dialogue/lyrics continue.
- `<cutoff>` when speech is truncated by the clip end.
- Say "continues seamlessly across the cut" / "carries over from the previous
  shot" to keep a line continuous across a segment boundary.

## Ref2VA six-section structure (full-reference mode, from ref-en.txt)

A full-reference (Ref2VA) rewrite is SIX labeled sections, IN ORDER:
`subject_definitions` → `summary` → `retention_analysis` →
`detailed_description` → `overall_soundscape` → `non_diegetic_music`.

- `subject_definitions`: define each referenced item and its label
  (`<Subject N>` visible content, `<Picture N>` image anchor, `<Video N>`
  video source, `<Audio N>` audio asset). Once a label is assigned it keeps
  the same meaning across all sections.
- `summary`: task type, target video, main reference relationships.
- `retention_analysis`: where each reference appears + fully/partially
  preserved, transferred, or reused.
- `detailed_description`: per-shot composition, subject appearance/position,
  environment/lighting, actions/state, camera, current sound, and where
  referenced content appears — WITH speakers/dialogue inline per the format
  above. This is where the `<d>`-token dialogue lives.
- `overall_soundscape`: 1-4 sentences, ambient + non-verbal physical + human
  sounds (wind, steps, impacts, breathing). Dialogue/music NOT repeated here.
  `N/A` only for deliberate total silence.
- `non_diegetic_music`: 1-3 sentences, background music only the audience
  hears (instrumentation, tempo, dynamics — NOT mood words). `N/A` if none.

- `<Audio N>` referencing a target speaker: `is the voice-timbre reference
  for <Subject 1> (S1)` — reuse the speaker's global ID, don't renumber it.

## Why scribbling structure matters

H3's quality hinges on the PROMPT STRUCTURE, not just the words. Freeform
prose "scene: Larry says the zombie thing" works for visuals but silently
fails for SPEECH. Writing the six-section Ref2VA structure + speaker-ID
dialogue is how you get real, on-voice, correctly-worded lines. The official
skill is worth fully reading (both reference files above) before a
dialogue-heavy project — this file is the condensed version.

## Zombie Llamas voice bible (reference example, 2026-08-16)

- **Larry (S1)** — tall nervous llama, male, worried tenor, higher pitch,
  fast anxious delivery, **mild British accent**:
  `The tall nervous anxious llama with a worried, reedy, slightly high-pitched
  tenor and a mild British accent (S1) says:`
- **Lenny (S2)** — short round llama, deadpan, **relaxed Australian drawl**:
  `The short round startled llama with a low, flat, deadpan monotone and a
  relaxed Australian drawl (S2) says:`
- **Elise (S3)** — human kid, bright/light/quick (Act 3):
  `The little girl with a bright, light, quick voice (S3) says:`

Reuse these full phrases verbatim at every speaking appearance, paired with
`(S1)`/`(S2)`/`(S3)`. This is a voice bible in exactly the form H3 consumes.