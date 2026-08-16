# Freesound.org SFX sourcing (the proper way — verified live 2026-08-16)

Freesound is a large SFX database with **explicit Creative Commons licenses** —
search by license so everything is clean for a published movie. This replaces
the fragile archive.org scraping (vintage records, mislabeled files).

## Setup

- API key in `~/.hermes/.env` as `FREESOUND_API_KEY` (verify: it exists there)
- Auth: `Authorization: Token <key>` header on every request.

## Search (text)

```bash
curl -s "https://freesound.org/apiv2/search/text/?query=rooster+crow&page_size=10&fields=id,name,license,duration,download" \
  -H "Authorization: Token $FREESOUND_API_KEY"
```

- `fields` — request only what you need (id, name, license, duration, download).
- License is a URL (e.g. `http://creativecommons.org/publicdomain/zero/1.0/` =
  CC0 — do-anything, ideal for a published movie). Others: `by` (attribution),
  `by-nc` (non-commercial — NOT for a distributed movie). Filter with:
  `filter=license:"cc0"` (note the filter syntax was finicky in testing — a
  plain query then checking the returned license worked more reliably).
- Verified live 2026-08-16: query "rooster" → 805 results, top ones "Rooster
  Crow 1/2/3" all CC0.

## Download a sound

From the search result use `download` field OR get a sound's details:
```bash
curl -s "https://freesound.org/apiv2/sounds/<id>/?fields=download,name" \
  -H "Authorization: Token $FREESOUND_API_KEY"
```
The `download` URL is a direct file link (may need the same auth header, or is
a public S3 link depending on the sound). Previews are small preview clips via
`fields=previews` (`previews.preview-hq-mp3` etc.).

## Why it beats archive.org for SFX

- Explicit license on every sound (no guessing public-domain status)
- Modern real recordings, not vintage 78-RPM records
- Huge curated library, direct high-quality downloads
- Free with one key (once registered)

## History (what failed, so it's not repeated)

- archive.org "RoosterCrowing" item: garbage sound, not a real rooster.
- archive.org 78-RPM "Rooster Crowing": jumbled vintage-record static.
- SoundBible "Chicken" (curated): a chicken, not a rooster.
- archive.org SoundBible rooster files: these DID give the good crow, but via
  fragile direct-node URL handling.
- **Lesson: for any SFX, search Freesound with a license filter first.**

## Movie integration

Per-segment SFX events (rooster crow, boings, ambience) get mixed over the
H3-native render output in post — see `zero-key-audio-post.md` for the mix
architecture. The rooster crow at Scene 1's wake-up (~1.0s, ~-2dB over quiet
ambience) is the proven recipe (verified by the user 2026-08-16).
