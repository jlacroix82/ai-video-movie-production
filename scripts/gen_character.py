#!/usr/bin/env python3
"""Generate a single character-bible image via OpenRouter (Gemini Nano Banana 2).
No GPU, no FAL key — uses OPENROUTER_API_KEY from ~/.hermes/.env.

Usage: python3 gen_character.py <name> [seed]
Saves to <project>/bible-images/bible_<name>.png

KEY GOTCHA: OpenRouter image models return the image in message.images[]
(NOT message.content, which is null on success). See
references/openrouter-image-gen.md in this skill.
"""
import base64, json, os, sys, urllib.request

ENV = os.path.expanduser("~/.hermes/.env")
KEY = None
for line in open(ENV):
    if line.startswith("OPENROUTER_API_KEY="):
        KEY = line.strip().split("=", 1)[1]
        break
if not KEY:
    sys.exit("no OPENROUTER_API_KEY in ~/.hermes/.env")

STYLE = ("Pixar-style 3D animated character, soft and warm kid-friendly look, "
         "squash-and-stretch cartoon proportions, expressive large cartoon eyes, "
         "gentle golden-hour lighting, cozy high-desert llama farm background with "
         "adobe barn, wooden corral fence and old windmill, navy-blue and slate fur "
         "with coral-orange accents on ears and muzzle, large goofy white buck teeth, "
         "wide expressive eyes, warm color palette, soft shadows, playful animated "
         "toy-like texture, high quality render, centered character portrait, full body")

# Per-character prompts. Edit STYLE/CHARS for the project's own bible.
CHARS = {
    "larry": STYLE + ", a tall anxious llama with navy-blue fur, slate underbelly, a small coral-orange flame-shaped tuft on top of his head, banana-shaped ears with coral-orange edges, big goofy white buck teeth, worried wide-eyed expression, one eyebrow raised in panic, standing in the corral, golden-hour light",
    "lenny": STYLE + ", a short round plump llama with navy-blue fur, slate underbelly, coral-orange inner ears, big goofy white buck teeth, permanently skeptical deadpan expression with one eyebrow raised, half-closed sleepy eyes, standing beside a hay bale, golden-hour light",
    "aria": "Pixar-style 3D animated character, soft and warm kid-friendly look, squash-and-stretch cartoon proportions, expressive large cartoon eyes, gentle golden-hour lighting, cozy high-desert llama farm background with adobe barn and corral, a cheerful 7-year-old girl with brown messy hair in pigtails, wearing denim overalls over a mustard-yellow shirt, holding a thick red quilt under one arm, warm smile, playful animated toy-like texture, high quality render, centered character portrait, full body",
    "gary": "Pixar-style 3D animated character, soft and warm kid-friendly look, squash-and-stretch cartoon proportions, expressive large cartoon eyes, gentle golden-hour lighting, cozy high-desert llama farm background, a very old grumpy goat with shaggy grey-white fur, long curved horns, one ear flopped over, deeply judgmental deadpan expression, chewing a piece of hay, standing by a wooden fence, warm color palette, playful animated toy-like texture, high quality render, centered character portrait, full body",
}

def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "larry"
    if name not in CHARS:
        sys.exit(f"unknown character: {name} (have {list(CHARS)})")
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 42

    payload = {
        "model": "google/gemini-3.1-flash-image",
        "messages": [{"role": "user", "content": CHARS[name]}],
        "seed": seed,
    }
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"},
    )
    print(f"generating {name} (seed {seed}) ...")
    with urllib.request.urlopen(req, timeout=180) as r:
        resp = json.loads(r.read())

    msg = resp["choices"][0]["message"]
    # OpenRouter image models return images in message.images[] (data: URLs)
    images = msg.get("images") or []
    if not images:
        content = msg.get("content")
        if isinstance(content, list):
            images = [p for p in content if p.get("type") == "image_url"]
    for part in images:
        data = part.get("image_url", {}).get("url") or part.get("url")
        if data and data.startswith("data:image"):
            b64 = data.split(",", 1)[1]
            os.makedirs("bible-images", exist_ok=True)
            out = f"bible-images/bible_{name}.png"
            with open(out, "wb") as f:
                f.write(base64.b64decode(b64))
            print(f"SAVED: {out}")
            print("CHECK: run vision_analyze on it (legs/anatomy/style) before adding to bible")
            return
    txt = msg.get("content") if isinstance(msg.get("content"), str) else str(msg)[:300]
    print("no image in response (transient — retry same seed):", txt[:300])

if __name__ == "__main__":
    main()
