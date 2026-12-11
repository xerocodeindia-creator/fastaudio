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

## Infographic-only reels (channels whose rules say "MODE: INFOGRAPHIC", e.g. `finance`)
No images at all: every scene is a graphic the website draws on a black background (Poppins, animated). Do NOT write `prompt`, `prompt_batches` or image scenes for these channels (`prompt_batches` = []).
STRICT: a new scene every ~2 seconds of final video (a 30-40 s reel = 16-22 scenes). A graphic scene holds at most 8 spoken words (5-7 is best); the website rejects longer ones. Inside a scene the camera also re-frames every 1.6 s, and cuts use whip-pan / zoom-through transitions automatically. Mix the kinds so the reel keeps changing; never two of the same kind in a row if avoidable. First scene = the hook, almost always an `impact` scene (visual 3D hook, not a text headline); a `map` hook only when the story is about places. Never open with a plain text `headline`. Hook rules are in the channel rules; never use the banned hook lines listed there. Last scene = `cta`. Prefer visuals over text everywhere: `impact`, `stack`, `character`, `map`, `line`, `percent` before `headline`/`list`; at most 2 `headline` scenes per reel.

Each scene: `{"text": "<spoken words of this scene>", "kind": "<kind>", "gfx": {...}}` (bar chart keeps using `"kind":"info","info":{...}` as above). On-screen text: short, numbers in digits, ₹ sign, no long sentences.
- `headline`: `{"text": "₹10,000 har mahina 10 saal tak", "highlight": "10 saal", "color": "gold", "sub": "optional small grey line", "title": "optional pill"}` — big bold words pop in, highlighted words coloured + underlined. Captions are hidden on headline scenes (the screen already says it), so keep its on-screen text close to what is spoken.
- `number`: `{"value": 1730000, "prefix": "₹", "suffix": "", "decimals": 0, "label": "FD: 10 saal baad", "sub": "optional", "color": "green", "word": "satrah", "takeaway": "optional red line"}` — counts up from 0 (or `from`) and lands on `value` when `word` is spoken. Indian grouping (17,30,000) is automatic. For crores/lakhs you may use `value: 4.5, suffix: " lakh crore", decimals: 1`.
- `compare`: `{"title": "optional", "left": {"label": "FD", "display": "₹17.3L", "color": "grey", "sub": "7% byaaj"}, "right": {"label": "SIP", "display": "₹23L", "color": "green", "word": "SIP"}, "takeaway": "optional"}` — two cards; the right card appears on its `word`.
- `line`: `{"title": "Sone ka daam (₹/10g)", "points": [{"label": "2016", "value": 29000, "display": "₹29k"}, ... up to 12], "display": "₹1.3L", "color": "green" (or "red" for a fall), "takeaway": "optional"}` — the line draws itself; `display` is the bubble on the last point. Use real data points only.
- `percent`: `{"value": 72, "decimals": 0, "label": "logon ke paas term insurance nahi", "color": "red", "word": "bahattar"}` — ring fills to the value.
- `list`: `{"title": "3 galtiyan", "style": "num" | "check" | "cross", "items": [{"text": "Minimum due mat bharo", "word": "minimum"}, ...]}` — 2-5 short items, each appears on its `word`.
- `info`: the bar chart described above (2-5 bars).
- `cta` (ALWAYS the last scene): end card on black: the question in big Poppins Bold (highlight 1-2 words), a small blocky character, and a pulsing Instagram-style "Comment karo" button with a tap animation. `{"text": "Tum poora bharte ho ya minimum?", "highlight": "poora minimum", "who": "riya", "mood": "happy", "color": "gold", "keyword": "SIP", "button": "Comment karo"}`. Its `text` (scene text) holds the whole spoken CTA (it may be up to ~12 words, it is the only scene allowed over 8). `keyword` only when the voice asks to comment a keyword. Never end with a plain text `headline` like "Comment mein likho".
- `impact` (BEST HOOK, use it for scene 1 of every infographic reel): 3D hook — camera slams in, coloured flash, screen shake, a blocky character reacts, a big number slams onto the screen and money rains. `{"who": "ashu", "mood": "shock", "prop": "card", "value": 100000, "prefix": "₹", "suffix": "", "label": "Credit card bill", "color": "red", "rain": "notes" | "coins" | "none", "count": false, "word": "lakh"}`. Keep `label` to 2-4 words. Also good mid-reel for the twist number ("Ab bhi baaki!").
- `stack`: 3D cash stacks (note bundles) rising brick by brick, up to 3 stacks with values on top. `{"title": "1 saal mein", "stacks": [{"label": "Bhara", "value": 58900, "display": "₹58,900", "color": "gold", "word": "unsath"}, {"label": "Sirf byaaj", "value": 46700, "display": "₹46,700", "color": "red", "word": "sataalis"}]}`. Use it instead of a plain number when money is compared.
- `env`: do NOT set it. Ashish prefers every scene on the black background (3D characters stand on a glowing platform).
- `character`: blocky 3D (voxel) character(s) on a glowing platform with a speech bubble. `{"who": "ashu", "mood": "shock", "prop": "coin", "say": "₹6 lakh ka fark?!", "word": "fark", "title": "optional", "who2": "professor", "mood2": "explain", "say2": "Compounding!", "word2": "compounding", "color": "green"}`.
  Characters: `ashu` (young man, blue checked shirt – the main hero/aam aadmi), `professor` (white hair, glasses, lab coat – explains), `riya` (young woman, pink top – asks questions), `bhaiya` (shopkeeper, yellow kurta), `uncle` (older man, white kurta – traditional saver), `rocky` (cool guy, black jacket, shades – risky investor). Moods: `happy`, `shock`, `sad`, `think`, `explain`, `angry`. Props (single character only, held in hand): `coin`, `phone`, `bag` (money bag), `card` (credit card), or none. `say` max ~6 words, appears on `word`. Use characters for reactions, questions, mistakes and the twist — the human moment of the story.
- `map`: tilted 3D map (black, extruded land; India uses India's official outline). `{"region": "india" | "world" | "asia" | "europe" | "usa" | "middle east" | "china" | "africa" | "gulf" | "south asia", "title": "optional", "highlight": [{"name": "Maharashtra", "color": "green", "label": "₹42 lakh cr", "word": "Maharashtra"}], "pins": [{"place": "Mumbai", "label": "Mumbai", "color": "red", "word": "Mumbai"}], "arrows": [{"from": "India", "to": "USA", "label": "$80B", "color": "gold", "word": "America"}], "takeaway": "optional"}`.
  Highlight = Indian states (old names work: Uttarakhand, Odisha, Telangana→Andhra Pradesh, Ladakh→J&K) or countries. Pins = Indian/world cities (Mumbai, Delhi, Bengaluru, Dubai, New York, London, Singapore, Tokyo, Beijing ...) or countries/states (centre). Arrows between any two of these. Use maps whenever the story has a place: states, countries, trade, where money goes.
Mix for a 30-40 s infographic reel: about 1 map and 1-2 character scenes when the story allows, the rest data graphics. The hook scene may be a `character` (shock + bubble) or a `map` instead of a headline when that makes it stronger.
Colours: `green` (badhna/fayda), `red` (girna/nuksaan/galti), `gold` (highlight), `grey` (neutral/purana), `blue`, `white`.
At least 3 data scenes (`number`, `compare`, `line`, `percent`, `info`) per reel. `punch_words`, `caption_replacements`, `post`, `facts` as usual; `fx` is ignored.

### Real logos and photos (business case studies)

When a script names a real company or product (Meesho, Flipkart, Ola, Xiaomi, Campa Cola...), show the REAL logo, not a made-up one. The website downloads it from **Wikimedia Commons only** and adds the credit line to the post caption by itself.

Name the image as a Commons file title (best, check it exists first with
`https://commons.wikimedia.org/w/api.php?action=query&titles=File:<name>&prop=imageinfo&format=json`)
or as a search (`"search:Meesho logo"`). If nothing is found the card shows the name in big letters instead, so the video still works.

```json
{"text":"Meesho ne seedha Flipkart ko challenge kiya", "kind":"versus", "gfx":{"title":"Kaun jeetega?",
  "left":{"name":"Meesho","logo":"search:Meesho logo","display":"0% commission","color":"green","word":"Meesho"},
  "right":{"name":"Flipkart","logo":"search:Flipkart logo","display":"Big Billion","color":"blue","word":"Flipkart"}}}
{"text":"Ye hai Ola Electric", "kind":"logo", "gfx":{"name":"Ola Electric","logo":"search:Ola Electric logo","label":"2017 se","color":"gold","word":"Ola"}}
{"text":"Ola S1 Pro scooter launch hua", "kind":"photo", "gfx":{"img":"search:Ola S1 Pro","label":"Ola S1 Pro","word":"scooter"}}
```

- `logo`: one big logo card that pops in and floats. `versus`: two logos face off with a VS badge (counts as a data scene when `display` holds numbers). `photo`: a real product / building / place photo with slow zoom.
- NEVER use `photo` for a real person's face (no Ambani, no Bhavish Aggarwal photos). Show people as voxel `character` scenes with a name `say` bubble instead.
- No images from news sites, Google or Instagram: only Wikimedia Commons.
- Case-study scripts: use 2-4 logo/versus/photo scenes, still mixed with data scenes, characters and the `impact` hook.

### `set`: show the THING the script talks about (most important for engagement)

Ashish: "Jab FSSAI ki baat ho rahi hai to FSSAI ki building dikhni chahiye." Black background stays, but every reel needs
real objects from the story. A `set` scene puts 1-3 voxel 3D props on a lit stage, optionally with a character and an effect.

Props (`set`): govt (sarkari building: FSSAI, RBI, SEBI, ministry, tax office), court, bank, atm, phone, laptop, datacenter,
clock (clock + calendar), factory, shop, tower (company HQ with its real logo), house, truck, scooter, car, safe (vault),
product (a pack / box with the brand name, e.g. MAGGI), cart (shopping), billboard (big screen / news / post), gold,
globe, crowd, trophy, warehouse.

```json
{"text":"FSSAI ne Maggi pe ban laga diya", "kind":"set", "gfx":{"set":"govt","label":"FSSAI","fx":"x","who":"uncle","mood":"angry","title":"Ban","word":"ban"}}
{"text":"ATM band, online banking band", "kind":"set", "gfx":{"set":["bank","atm"],"label":"SBI","screen":{"title":"ERROR","x":true},"fx":"error","word":"band"}}
{"text":"Social media pe likha gaya", "kind":"set", "gfx":{"set":"billboard","screen":{"title":"BREAKING","lines":["Japan banks collapse!"],"stamp":"FAKE"},"word":"likha"}}
{"text":"6 November dopahar dedh baje", "kind":"set", "gfx":{"set":"clock","time":"1:30","month":"NOV","day":"6"}}
{"text":"UPI payment fail ho gaya", "kind":"set", "gfx":{"set":"phone","screen":{"title":"UPI","lines":["Rs 20","Payment failed"],"x":true},"who":"riya","mood":"shock"}}
{"text":"Nestle ki factory mein", "kind":"set", "gfx":{"set":"factory","label":"NESTLE","fx":"smoke"}}
{"text":"Ola ka scooter", "kind":"set", "gfx":{"set":"scooter","color":"green","fx":"down","who":"bhaiya","mood":"sad"}}
```

- `label`: text on the building sign / pack / truck (short, CAPS). For a 2nd/3rd prop use `label2`, `label3`.
- `screen` (atm, phone, laptop, billboard): `title`, `lines` (types in one by one), `x` / `check` (big mark), `stamp` ("FAKE", "BAN", "SOLD").
- `fx`: `x` (red cross on cue word), `error` (warning sign), `check`, `lock`, `up`, `down` (arrows), `smoke`, `fire`, `coins` (raining coins).
- `who` + `mood` + `say`: a character stands next to the props (optional). `word` = when the fx lands, `word2` = when the bubble pops.

RULES for infographic reels (the website rejects scripts that break them):
- At least 3 `set` scenes: every concrete thing the voice names (a regulator, company, bank, product, place, phone screen, date) gets its prop.
- Max 4 `character` scenes; never 3 scenes of the same kind in a row (except `set`).
- Mix: impact hook → set / map / data / set / character / stack / set ... → cta. A plain character on black is the LAST choice, not the default.

### The first 5 seconds (Ashish: "hook bahut boring")

- Scene 1 = `impact`, max ~2 s: it opens on an extreme close-up of the shocked character, then the camera whips back as the number slams in (shockwave, flash, shake, coin/note burst). Give it a hero prop from the story with `set` (+ `label` / `screen`), e.g. `{"who":"ashu","mood":"shock","value":20,"suffix":" bn","label":"UPI payments","set":"phone","screen":{"title":"UPI","lines":["Rs 20","Paid"],"check":true},"rain":"coins","word":"bees"}`.
- Scenes 2 and 3 must SHOW the story (a `set`, `versus`, `map`, `stack` or data scene), each 1-2 s. Never a plain character saying "Kaise? Aage bataunga" and never a headline here: put the open-loop words on a set scene (e.g. the company HQ with fx "down").
- Hook line: under 12 words, a shocking number or contradiction the viewer feels ("Tumhare 1 lakh...", "Ek order aur share 36% neeche"), no slow setup, no "aaj hum baat karenge".

### Pure infographic reels (`"style": "infographic"`)
Ashish sometimes wants reels with ONLY animated data graphics on black: no 3D characters, props or cash stacks.
Set `"style": "infographic"` on the script. Allowed kinds: number, line, percent, compare, info, versus, list, headline, map, logo, cta.
First scene = an animated graphic hook (big `number` count-up, `line`, `percent`, `compare`), never text. Last = `cta` with `"who": "none"`
(animated comment icon instead of a character). Max 2 headlines, never 3 of the same kind in a row.
