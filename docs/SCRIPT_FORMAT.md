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
- About one image per 0.9-1.2 s of fast voice (≈50 images for a 1-minute reel).
- `fx`: `embers` (warm sparks, hook / tension), `dust` (old / sepia scenes), `smoke` (light haze only), `none`.
- `info.bars[].color`: `grey`, `red`, `green`, `gold`. `word` = the spoken word on which that bar grows.
