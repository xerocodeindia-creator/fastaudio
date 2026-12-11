"""Cover / thumbnail for Instagram Reels and YouTube Shorts (1080x1920).

Picks the most eye-catching frame of the finished video (not the CTA end), darkens it a little and puts the
reel's cover text on it in big Poppins Bold, with one word in a yellow highlight box. The text stays inside
the centre 3:4 area, so it is also readable in the Instagram profile grid.
"""
import os, re, subprocess

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .render import FX, font

W, H = 1080, 1920
YEL = (255, 204, 0)


def _duration(path):
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                             capture_output=True, text=True, timeout=30).stdout
        return float(out.strip())
    except Exception:  # noqa: BLE001
        return 0.0


def _frame(path, t):
    cap = cv2.VideoCapture(path)
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
    ok, fr = cap.read()
    cap.release()
    return fr if ok else None


def _score(fr):
    small = cv2.resize(fr, (270, 480))
    mid = small[90:400]                       # the content zone, not the caption
    hsv = cv2.cvtColor(mid, cv2.COLOR_BGR2HSV)
    sat = hsv[..., 1].mean(); val = hsv[..., 2].mean()
    edges = cv2.Canny(cv2.cvtColor(mid, cv2.COLOR_BGR2GRAY), 60, 160).mean()
    return sat * 0.6 + val * 0.4 + edges * 2.0


def best_frame(path):
    d = _duration(path) or 30.0
    best, bs = None, -1
    for k in range(14):
        t = 0.8 + (d * 0.82 - 0.8) * k / 13      # skip the last ~18% (CTA card)
        fr = _frame(path, t)
        if fr is None:
            continue
        s = _score(fr)
        if s > bs:
            best, bs = fr, s
    return best


def _wrap(d, words, f, maxw):
    lines, cur = [], []
    for w in words:
        test = " ".join(cur + [w])
        if not cur or d.textlength(test, font=f) <= maxw:
            cur.append(w)
        else:
            lines.append(cur); cur = [w]
    if cur:
        lines.append(cur)
    return lines


def _scene_still(data):
    """Render the best 3D scene of the script again, clean (no caption, no title pill)."""
    from . import gfx
    sc = [x for x in data.get("scenes", []) if x.get("kind") in gfx.KINDS]
    order = {"set": 0, "stack": 2, "character": 3, "impact": 4}
    cand = sorted([x for x in sc if x.get("kind") in order],
                  key=lambda x: (order[x["kind"]] - (1 if x["kind"] == "set" and (x.get("gfx") or {}).get("who") else 0)
                                 - (0.5 if x["kind"] == "set" and ((x.get("gfx") or {}).get("logo") or (x.get("gfx") or {}).get("label")) else 0)))
    if not cand:
        return None
    x = cand[0]; spec = dict(x.get("gfx") or {})
    for k in ("title", "say", "say2", "label_text"):
        spec.pop(k, None)
    if x["kind"] == "impact":
        spec.pop("value", None); spec.pop("label", None)
    arr = gfx.frame(x["kind"], spec, 0.0, 2.6, [0.6, 0.9])
    return Image.fromarray(arr)


def make(video_path, data, out_path):
    img = None
    try:
        img = _scene_still(data)
    except Exception as e:  # noqa: BLE001
        print("thumb scene render failed:", e)
    if img is None:
        fr = best_frame(video_path)
        img = Image.new("RGB", (W, H), (10, 10, 12)) if fr is None else Image.fromarray(cv2.cvtColor(cv2.resize(fr, (W, H)), cv2.COLOR_BGR2RGB))
    # punch the frame: a little zoom, contrast, top and bottom darkening for the text
    img = img.resize((int(W * 1.08), int(H * 1.08)), Image.LANCZOS).crop((int(W * 0.04), int(H * 0.06), int(W * 0.04) + W, int(H * 0.06) + H))
    arr = np.asarray(img).astype(np.float32)
    arr = np.clip((arr - 128) * 1.12 + 128 + 6, 0, 255)
    g = np.ones(H, np.float32)
    g[:760] = np.linspace(0.35, 1.0, 760)
    g[1500:] = np.linspace(1.0, 0.45, H - 1500)
    img = Image.fromarray((arr * g[:, None, None]).astype(np.uint8))

    post = data.get("post") or {}
    text = (post.get("cover_text") or data.get("title") or "").strip()
    text = re.sub(r"\s+", " ", text)[:60]
    words = text.split()
    if words:
        d = ImageDraw.Draw(img)
        # the highlight word: a number if there is one, else the longest word
        hi = next((i for i, w in enumerate(words) if re.search(r"\d", w)), max(range(len(words)), key=lambda i: len(words[i])))
        size = 150
        while size > 70:
            f = font(FX, size)
            lines = _wrap(d, words, f, 900)
            if len(lines) <= 3:
                break
            size -= 10
        lh = int(size * 1.18)
        y = 430 - (len(lines) * lh) // 2
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
        idx = 0
        for ln in lines:
            full = " ".join(ln); x = W / 2 - d.textlength(full, font=f) / 2
            for w in ln:
                ww = d.textlength(w, font=f)
                if idx == hi:
                    ld.rounded_rectangle((x - 18, y + 6, x + ww + 18, y + lh - 2), 18, fill=YEL + (255,))
                    ld.text((x, y + lh * 0.48), w, font=f, fill=(15, 15, 15), anchor="lm")
                else:
                    ld.text((x + 5, y + lh * 0.48 + 6), w, font=f, fill=(0, 0, 0, 200), anchor="lm")
                    ld.text((x, y + lh * 0.48), w, font=f, fill=(255, 255, 255), anchor="lm")
                x += ww + d.textlength(" ", font=f); idx += 1
            y += lh
        sh = layer.split()[3].filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(v * 0.5))
        shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0)); shadow.putalpha(sh)
        img = Image.alpha_composite(Image.alpha_composite(img.convert("RGBA"), shadow), layer).convert("RGB")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    img.save(out_path, "JPEG", quality=92)
    return out_path


def for_job(job):
    """Path of the job's thumbnail, made on first use."""
    if not job or not job["video"] or not os.path.exists(job["video"]):
        return None
    out = os.path.join(os.path.dirname(job["video"]), "thumb.jpg")
    if not os.path.exists(out):
        import json
        from .. import db
        s = db.q("select data from scripts where id=?", (job["script_id"],), one=True)
        make(job["video"], json.loads(s["data"]) if s else {}, out)
    return out
