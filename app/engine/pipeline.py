"""One job: script + images ZIP (+ optional voice MP3) -> final MP4."""
import json, os, re, zipfile, shutil
from . import voice, captions, render, sound, gfx

IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")


class JobError(Exception):
    pass


def image_scenes(script):
    return [s for s in script["scenes"] if s.get("kind", "image") == "image"]


def check_script(script):
    spoken = [voice.norm(w) for w in voice.spoken_words(script["voice_text"]) if voice.norm(w)]
    scen = [voice.norm(w) for s in script["scenes"] for w in s["text"].split() if voice.norm(w)]
    if spoken != scen:
        i = next((k for k, (a, b) in enumerate(zip(spoken, scen)) if a != b), min(len(spoken), len(scen)))
        raise JobError(f"Script aur scenes ke shabd match nahi kar rahe (shabd #{i + 1} ke paas). "
                       f"voice_text: '{' '.join(spoken[max(0, i - 3):i + 4])}' | scenes: '{' '.join(scen[max(0, i - 3):i + 4])}'")


def _nat(name):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]


def extract_images(zip_path, dest):
    """Return image paths in reel order.
    If the file names are numbered 1..N (or 0..N-1) use that; otherwise use the order they were
    downloaded/saved (zip time), then natural name order. Names that are not numbered are kept too."""
    os.makedirs(dest, exist_ok=True)
    items = []
    with zipfile.ZipFile(zip_path) as z:
        for k, info in enumerate(z.infolist()):
            n = info.filename
            base = os.path.basename(n)
            if info.is_dir() or not n.lower().endswith(IMG_EXT) or base.startswith(".") or "__MACOSX" in n:
                continue
            out = os.path.join(dest, f"{k:05d}{os.path.splitext(base)[1].lower()}")
            with z.open(info) as src, open(out, "wb") as dst:
                shutil.copyfileobj(src, dst)
            m = re.findall(r"\d+", os.path.splitext(base)[0])
            items.append({"num": int(m[-1]) if m else None, "time": info.date_time, "name": base, "k": k, "path": out})
    nums = [it["num"] for it in items]
    if items and None not in nums and sorted(nums) == list(range(min(nums), min(nums) + len(nums))) and min(nums) in (0, 1):
        items.sort(key=lambda it: it["num"])
    else:
        items.sort(key=lambda it: (it["time"], _nat(it["name"]), it["k"]))
    return [(i + 1, it["path"]) for i, it in enumerate(items)]


def run(job_dir, script, zip_path, settings, voice_mp3=None, scale=1.0, progress=lambda stage, p: None):
    os.makedirs(job_dir, exist_ok=True)
    check_script(script)
    progress("images", 0)
    need = len(image_scenes(script))
    imgs = extract_images(zip_path, os.path.join(job_dir, "img")) if need else []
    if len(imgs) < need:
        raise JobError(f"Sirf {len(imgs)} images mili, is script ko {need} chahiye. Baaki {need - len(imgs)} images bana ke saari ek saath daalo.")
    imgs = imgs[:need]

    rate = float(settings.get("speed", 1.25))
    words_list = voice.spoken_words(script["voice_text"])
    orig = os.path.join(job_dir, "voice_orig.mp3"); fast = os.path.join(job_dir, "voice_fast.mp3")
    progress("voice", 0)
    wt = None
    if voice_mp3:
        shutil.copy(voice_mp3, orig)
    else:
        if not settings.get("elevenlabs_key") or not settings.get("voice_id"):
            raise JobError("ElevenLabs key ya voice ID set nahi hai (Settings mein daalo), ya apni voice MP3 upload karo.")
        vid = None
        try:
            vid = voice.resolve_voice(settings["elevenlabs_key"], settings["voice_id"])
            audio, al = voice.tts_with_timestamps(settings["elevenlabs_key"], vid, script["voice_text"], settings.get("model_id", "eleven_v4"))
        except RuntimeError as e:
            m = str(e).lower()
            if vid and settings.get("model_id", "eleven_v4") != "eleven_v3" and ("model" in m or "422" in m or "400" in m):
                try:
                    audio, al = voice.tts_with_timestamps(settings["elevenlabs_key"], vid, script["voice_text"], "eleven_v3")
                except RuntimeError as e2:
                    raise JobError(str(e2))
            else:
                raise JobError(str(e))
        open(orig, "wb").write(audio)
        wt = voice.words_from_alignment(al, words_list)
    voice.speed_up(orig, fast, rate)
    if wt:
        wt = [[w, round(a / rate, 3), round(b / rate, 3)] for w, a, b in wt]
    else:
        wt = voice.align_by_silence(fast, words_list)
    vdur = voice.duration(fast); dur = round(vdur + 0.75, 2)
    json.dump(wt, open(os.path.join(job_dir, "words.json"), "w"), ensure_ascii=False)

    # scenes -> shots
    progress("prepare", 0)
    shots, k, img_i, info_events, off = [], 0, 0, [], []
    for si, sc in enumerate(script["scenes"]):
        n = len([w for w in sc["text"].split() if voice.norm(w)])
        start = 0.0 if si == 0 else wt[k][1]
        rng = (k, k + n)
        k += n
        kind = sc.get("kind", "image")
        sh = {"start": start, "kind": kind, "fx": sc.get("fx", "none")}
        if kind == "info":
            info = sc.get("info", {}); bt = []
            pos = rng[0]
            for i, b in enumerate(info.get("bars", [])[:5]):
                t0 = None
                if b.get("word"):
                    target = voice.norm(b["word"])
                    for j in range(pos, rng[1]):
                        if voice.norm(wt[j][0]).startswith(target):
                            t0 = wt[j][1]; pos = j + 1; break
                if t0 is None:
                    t0 = start + 0.15 + 0.6 * i
                bt.append(max(t0, start + 0.05))
            sh["info"] = info; sh["bar_times"] = bt
            info_events.append((bt, (bt[-1] + 0.55) if (bt and info.get("takeaway")) else None))
        elif kind in gfx.KINDS:
            spec = sc.get("gfx") or sc.get(kind) or {}
            cues, pos = [], rng[0]
            for i, wd in enumerate(gfx.cue_words(kind, spec)):
                t0 = None
                if wd:
                    target = voice.norm(str(wd).split()[0])
                    for j in range(pos, rng[1]):
                        if target and voice.norm(wt[j][0]).startswith(target):
                            t0 = wt[j][1]; pos = j + 1; break
                if t0 is None:
                    t0 = start + 0.12 + 0.55 * i
                cues.append(max(t0, start + 0.05))
            sh.update({"kind": "gfx", "gkind": kind, "spec": spec, "cues": cues})
            if kind not in ("headline", "cta"):
                info_events.append((cues, None, "pop"))
            if kind in ("headline", "cta") and not spec.get("caption"):
                off.append(rng)
        else:
            sh["img"] = render.prep_image(imgs[img_i][1]); img_i += 1
        shots.append(sh)
    for i, sh in enumerate(shots):
        sh["end"] = shots[i + 1]["start"] if i + 1 < len(shots) else dur
    whooshes = []
    for i, sh in enumerate(shots):
        if sh["kind"] in ("info", "gfx"):
            whooshes += render.beats(sh["start"], sh["end"])
            if i > 0:
                whooshes.append(sh["start"])

    punch = []
    pw = [voice.norm(p) for p in script.get("punch_words", []) if voice.norm(p)]
    for w, a, b in wt:
        if any(voice.norm(w).startswith(p) for p in pw):
            punch.append(a)
    breaks, k2 = set(), 0
    for sc in script["scenes"]:
        k2 += len([w for w in sc["text"].split() if voice.norm(w)]); breaks.add(k2 - 1)
    off_t = [(wt[a][1] - 0.01, wt[b - 1][2] + 0.01) for a, b in off if b > a]
    caps = captions.build(wt, script.get("caption_replacements", []), off_ranges=off_t, breaks=breaks)
    json.dump(caps, open(os.path.join(job_dir, "caps.json"), "w"), ensure_ascii=False)

    progress("sound", 0)
    sfx = os.path.join(job_dir, "sfx.wav"); mixw = os.path.join(job_dir, "mix.wav")
    sound.make_sfx(sfx, dur, info_events, whooshes)
    sound.mix(fast, sfx, settings.get("bgm_path"), mixw, dur, float(settings.get("bgm_vol", 0.22)))

    out = os.path.join(job_dir, "preview.mp4" if scale < 1 else "final.mp4")
    render.render(shots, wt, caps, punch, mixw, out, dur, scale=scale, crf="24" if scale < 1 else "19",
                  progress=lambda p: progress("render", p))
    progress("done", 1)
    return {"video": out, "duration": dur, "images": need}
