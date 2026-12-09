# Reel Studio script format (JSON)

The daily Claude task (or a person) posts scripts to `POST /api/scripts` with header `X-Api-Token: <token>`.
Body: one object or a list of objects in this shape.

```json
{
  "channel": "ashish",                  // channel slug (must exist in Settings → Channels)
  "title": "Parle-G ka shrinkflation",
  "topic": "Parle-G price vs weight",
  "target_seconds": 50,
  "voice_text": "[curious] Pachchees saal tak Parle-G ka daam nahi badla. ...",   // exactly what ElevenLabs speaks (tags allowed)
  "style_prompt": "Cinematic film still, golden light, sun rays, dust, deep environment, 9:16 vertical ...",
  "scenes": [
    {"n": 1, "text": "Pachchees saal tak Parle-G", "prompt": "Close-up of an old Indian kirana shelf ...", "fx": "embers"},
    {"n": 2, "text": "ka daam nahi badla.", "prompt": "...", "fx": "none"},
    {"n": 27, "text": "Pehle sau gram. Phir saadhe baanve gram. Phir atthaasi gram.", "kind": "info",
     "info": {"title": "Rs 4 wale packet ka wazan",
              "bars": [{"label": "1994", "value": 100, "display": "100g", "color": "grey", "word": "sau"},
                       {"label": "Phir", "value": 92.5, "display": "92.5g", "color": "red", "word": "saadhe"},
                       {"label": "Phir", "value": 88, "display": "88g", "color": "red", "word": "atthaasi"}],
              "takeaway": "12 gram kam, daam wahi Rs 4"}}
  ],
  "prompt_batches": ["<Flow prompt for images 01-17>", "<18-34>", "<35-50>"],
  "punch_words": ["chauraanve", "mehenga", "shrinkflation"],
  "caption_replacements": [["unnees sau chauraanve", "1994"], ["sau gram", "100 gram"]],
  "post": {"caption": "...", "hashtags": ["#..."], "yt_title": "...", "yt_description": "...", "cover_text": "..."},
  "facts": "1-2 lines: what is verified, sources"
}
```

Rules
- The scenes' `text` joined in order must equal the spoken words of `voice_text` (tags like `[curious]` removed).
- Every `kind: "image"` scene (default) needs one image. Images are numbered in scene order among image scenes only: 01, 02, 03 ... `info` scenes need no image.
- **1 image per second of the final video** (after the 1.25x speed-up): 50 s video = ~50 image scenes, 100 s = ~100. Estimate final seconds from the script length (≈3.4 spoken words per second at 1.25x) and split the text into that many scenes of 2-4 words each. Infographic scenes are extra and need no image.
- `fx`: `embers` (warm sparks, hook / tension), `dust` (old / sepia scenes), `smoke` (light haze only), `none`.
- `info.bars[].color`: `grey`, `red`, `green`, `gold`. `word` = the spoken word on which that bar grows.

## Flow prompt batches
- Split the image scenes into batches of at most 17 (17 + 17 + 16 for ~50 images; more batches for longer reels).
- Each batch is one self-contained prompt the user pastes into Google Flow. Start it with: the style line, the recurring character description, the product rule, "Make N separate 9:16 vertical images, one per numbered scene, in this order", then the numbered scenes ("01. ...", "02. ...") using the global image numbers.
- Every scene prompt is concrete and literal to the words spoken in that scene (who, where, what is happening, light, mood colour, camera angle).
