"""One job: script + images ZIP (+ optional voice MP3) -> final MP4."""
import json, os, re, zipfile, shutil
from . import voice, captions, render, sound

IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")


class JobError(Exception):
    pass


def image_scenes(script):
    return [s for s in script["scenes"] if s.get("kind", "image") != "info"]


def check_script(script):
    spoken = [voice.norm(w) for w in voice.spoken_words(script["voice_text"]) if voice.norm(w)]
    scen = [voice.norm(w) for s in script["scenes"] for w in s["text"].split() if voice.norm(w)]
    if spoken != scen:
        i = next((k for k, (a, b) in enumerate(zip(spoken, scen)) if a != b), min(len(spoken), len(scen)))
        raise JobError(f"Script aur scenes ke shabd match nahi kar rahe (shabd #{i + 1} ke paas). "
                       f"voice_text: '{' '.join(spoken[max(0, i - 3):i + 4])}' | scenes: '{' '.join(scen[max(0, i - 3):i + 4])}'")


def extract_images(zip_path, dest):
    os.makedirs(dest, exist_ok=True)
    with zipfile.ZipFile(zip_path) as z:
        names = [n for n in z.namelist() if n.lower().endswith(IMG_EXT) and not os.path.basename(n).startswith(".") and "__MACOSX" not in n]
        files = []
        for n in names:
            base = os.path.basename(n)
            m = re.findall(r"\d+", base)
            if not m:
                continue
            out = os.path.join(dest, base)
            with z.open(n) as src, open(out, "wb") as dst:
                shutil.copyfileobj(src, dst)
            files.append((int(m[-1]), out))
    files.sort()
    return files


def run(job_dir, script, zip_path, settings, voice_mp3=None, scale=1.0, progress=lambda stage, p: None):
    os.makedirs(job_dir, exist_ok=True)
    check_script(script)
    progress("images", 0)
    imgs = extract_images(zip_path, os.path.join(job_dir, "img"))
    need = len(image_scenes(script))
    if len(imgs) < need:
        raise JobError(f"ZIP mein {len(imgs)} images mili, script ko {need} chahiye. Naam 01, 02, 03... rakho.")
    nums = [n for n, _ in imgs[:need]]
    if nums != list(range(nums[0], nums[0] + need)):
        missing = sorted(set(range(1, need + 1)) - set(n for n, _ in imgs))
        if missing:
            raise JobError(f"Ye image number nahi mile: {', '.join(map(str, missing[:15]))}")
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
        audio, al = voice.tts_with_timestamps(settings["elevenlabs_key"], settings["voice_id"], script["voice_text"],
                                              settings.get("model_id", "eleven_v3"))
        open(orig, "wb").write(audio)
        wt = voice.words_from_alignment(al, words_list)
    voice.speed_up(orig, fast, rate)
    if wt:
        wt = [[w, round(a / rate, 3), round(b / rate, 3)] for w, a, b in wt]
    else:
        wt = voice.align_by_silence(fast, words_list)
    vdur = voice.duration(fast)
    handle = settings.get("handle", "")
    outro = float(settings.get("outro_seconds", 3.8)) if handle else 0.0
    dur = round(vdur + (0.35 + outro if outro else 0.75), 2)
    outro_at = round(vdur + 0.3, 2) if outro else None
    json.dump(wt, open(os.path.join(job_dir, "words.json"), "w"), ensure_ascii=False)

    # scenes -> shots
    progress("prepare", 0)
    shots, k, img_i, info_events = [], 0, 0, []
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
        else:
            sh["img"] = render.prep_image(imgs[img_i][1]); img_i += 1
        shots.append(sh)
    for i, sh in enumerate(shots):
        sh["end"] = shots[i + 1]["start"] if i + 1 < len(shots) else dur

    punch = []
    pw = [voice.norm(p) for p in script.get("punch_words", []) if voice.norm(p)]
    for w, a, b in wt:
        if any(voice.norm(w).startswith(p) for p in pw):
            punch.append(a)
    breaks, k2 = set(), 0
    for sc in script["scenes"]:
        k2 += len([w for w in sc["text"].split() if voice.norm(w)]); breaks.add(k2 - 1)
    caps = captions.build(wt, script.get("caption_replacements", []), breaks=breaks)
    json.dump(caps, open(os.path.join(job_dir, "caps.json"), "w"), ensure_ascii=False)

    progress("sound", 0)
    sfx = os.path.join(job_dir, "sfx.wav"); mixw = os.path.join(job_dir, "mix.wav")
    sound.make_sfx(sfx, dur, info_events)
    sound.mix(fast, sfx, settings.get("bgm_path"), mixw, dur, float(settings.get("bgm_vol", 0.22)))

    out = os.path.join(job_dir, "preview.mp4" if scale < 1 else "final.mp4")
    render.render(shots, wt, caps, punch, mixw, out, dur, scale=scale, crf="24" if scale < 1 else "19",
                  progress=lambda p: progress("render", p), handle=handle, outro_at=outro_at)
    progress("done", 1)
    return {"video": out, "duration": dur, "images": need}
