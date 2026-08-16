# OpenRouter image generation (character bible images, no GPU needed)

Working alternative to local ComfyUI for single-image generation (verified 2026-08-15
on this box). Uses the existing `OPENROUTER_API_KEY` in `~/.hermes/.env` — no FAL
key, no local GPU, no ComfyUI. Good for character-bible reference images.

## The key API gotcha

OpenRouter image models return the image in **`message.images[]`**, NOT
`message.content`. `content` is `null` on success. Shape:

```json
{
  "choices": [{
    "message": {
      "role": "assistant",
      "content": null,
      "reasoning": null,
      "images": [{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,/9j/..."}}]
    }
  }]
}
```

Parse `message.images[].image_url.url`, strip the `data:image/...;base64,` prefix,
base64-decode, write bytes. (The `data:` URL may also appear in `message.content`
as a list on some models — check both.)

## Model choice

`google/gemini-3.1-flash-image` (Gemini "Nano Banana 2") — 11 image-output models
are listed on OpenRouter; this one gave clean Pixar-style renders. Others seen:
`google/gemini-3-pro-image` (Nano Banana Pro), `openai/gpt-5.4-image-2`,
`openai/gpt-5-image-mini`, `google/gemini-3.1-flash-lite-image`.

## Usage

```bash
cd ~/dev/zombie-llamas
python3 gen_character.py larry 42      # character name + seed
# -> bible-images/bible_larry.png
```

Script: `scripts/gen_character.py` (in this skill dir). Per-character prompt
templates live in `character-bible-prompts.py` in the project — the STYLE_BASE
constant mirrors the movie's style-lock paragraph so bible images match the
video's look.

## Known quirks

- Occasional empty response (`content: None`, no `images` key) — just retry the
  same seed; it's transient, not a rejection.
- Style drift: "Pixar-style 3D" sometimes renders photorealistic (Gary the goat
  came back as a real photo). Add explicit style reinforcement ("stylized
  cartoon proportions, toy-like texture, exaggerated features") and re-roll
  with a different seed rather than editing.
- Anatomy artifacts happen (extra legs). Check each render with vision_analyze
  ("exactly 4 legs? no deformities?") and re-roll with the same prompt +
  "anatomy correct, exactly four legs" if needed.
- Verify the rendered character with vision_analyze before adding to the bible —
  a 6-legged llama is not a reference image.
