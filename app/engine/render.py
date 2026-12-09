"""Image-reel renderer (generalised from the Parle-G method).

Shots: one image per scene, starting on the scene's first spoken word.
Per image: slow zoom/pan, hand-held sway, zoom-punch on punch words, 0.14 s zoom-blur transition,
smoke haze, embers / dust per scene, dark shade behind captions. Info scenes = black bar chart.
"""
import math, subprocess, os
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.environ.get("FONTS_DIR", os.path.join(HERE, "..", "..", "fonts"))
FB, FX, FS = (os.path.join(FONTS, f) for f in ("Poppins-Bold.ttf", "Poppins-ExtraBold.ttf", "Poppins-SemiBold.ttf"))
_FC = {}


def font(p, s):
    k = (p, s)
    if k not in _FC:
        _FC[k] = ImageFont.truetype(p, s)
    return _FC[k]


def ease(x): x = min(max(x, 0), 1); return 1 - (1 - x) ** 3
def eout(x): x = min(max(x, 0), 1); return 1 - (1 - x) ** 2.4
def eio(x): x = min(max(x, 0), 1); return x * x * (3 - 2 * x)


MOV = [(1.04, 1.14, .5, .5, .5, .47), (1.16, 1.05, .5, .48, .5, .5), (1.08, 1.12, .44, .5, .56, .5),
       (1.12, 1.08, .56, .5, .44, .5), (1.05, 1.15, .5, .55, .5, .45), (1.14, 1.04, .5, .45, .5, .52)]

rng = np.random.RandomState(7)


def fractal(hh, ww, octv=5):
    acc = np.zeros((hh, ww), np.float32); amp = 1
    for o in range(octv):
        g = rng.rand(max(2, hh >> (octv - o)), max(2, ww >> (octv - o))).astype(np.float32)
        acc += cv2.resize(g, (ww, hh), interpolation=cv2.INTER_CUBIC) * amp; amp *= 0.5
    acc -= acc.min(); acc /= acc.max(); return acc


SMOKE, SMOKE2 = fractal(480, 270), fractal(480, 270)
EMB = [(rng.uniform(0, W), rng.uniform(0, 1), rng.uniform(3, 7), rng.uniform(70, 190), rng.uniform(0, 6.28)) for _ in range(95)]
DUST = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(1.5, 3), rng.uniform(5, 18), rng.uniform(0, 6.28)) for _ in range(45)]
smy = np.linspace(0, 1, 480)[:, None]
SMASK = ((0.35 + 0.65 * smy ** 1.5) * (1 - 0.8 * np.exp(-((smy - 0.74) / 0.07) ** 2))).astype(np.float32)
_y = np.arange(H)
GRAD = np.ones((H, 1, 1), np.float32)
GRAD[:, 0, 0] = 1 - 0.58 * np.clip((_y - 1180) / 260, 0, 1) * np.clip((1760 - _y) / 200, 0.35, 1)
GLOWY = (np.clip((np.arange(H)[:, None] - H * 0.55) / (H * 0.45), 0, 1)[..., None] ** 1.6).astype(np.float32)


def fx_layer(f, fx, t):
    f = f.astype(np.float32)
    a = np.roll(SMOKE, (int(-t * 14) % 480, int(t * 9) % 270), (0, 1))
    b = np.roll(SMOKE2, (int(-t * 22) % 480, int(-t * 6) % 270), (0, 1))
    sm = np.clip((a * 0.6 + b * 0.4 - 0.36) * 2.4, 0, 1) * SMASK
    sm = cv2.resize(sm, (W, H), interpolation=cv2.INTER_LINEAR)[..., None]
    hot = fx == "embers"
    col = np.array([235, 200, 170] if hot else [225, 220, 210], np.float32)
    amt = 0.24 if hot else (0.10 if fx == "none" else 0.14)
    f = f * (1 - sm * amt) + col * sm * amt
    small = np.zeros((H // 2, W // 2, 3), np.float32)
    if hot:
        fl = 0.75 + 0.25 * math.sin(t * 9) * math.sin(t * 5.3 + 1)
        f = f + GLOWY * np.array([90, 38, 0], np.float32) * 0.55 * fl
        for (x, ph, r, sp, o) in EMB:
            y = (1.05 - ((ph + t * sp / H * 1.8) % 1.1)) * H
            xx = x + 28 * math.sin(t * 1.7 + o); tw = 0.6 + 0.4 * math.sin(t * 11 + o)
            cv2.circle(small, (int(xx / 2), int(y / 2)), max(1, int(r / 2)), (255 * tw, 150 * tw, 40 * tw), -1, cv2.LINE_AA)
    elif fx == "dust":
        for (x, y, r, sp, o) in DUST:
            yy = (y - t * sp) % H; xx = x + 20 * math.sin(t * 0.7 + o); a_ = 0.5 + 0.5 * math.sin(t * 2 + o)
            cv2.circle(small, (int(xx / 2), int(yy / 2)), max(1, int(r / 2)), (255 * a_, 235 * a_, 200 * a_), -1, cv2.LINE_AA)
    if small.any():
        glow = cv2.GaussianBlur(small, (0, 0), 6) * 2.2 + small
        f = f + cv2.resize(glow, (W, H), interpolation=cv2.INTER_LINEAR) * 1.1
    return np.clip(f, 0, 255)


def prep_image(path):
    """Load, cover-crop to 9:16 with headroom for motion, light sharpen."""
    im = cv2.imread(path, cv2.IMREAD_COLOR)
    if im is None:
        raise ValueError(f"Image padh nahi paaya: {os.path.basename(path)}")
    h, w = im.shape[:2]
    target = 9 / 16
    if w / h > target:  # too wide: crop sides
        nw = int(h * target); x0 = (w - nw) // 2; im = im[:, x0:x0 + nw]
    elif w / h < target * 0.98:
        nh = int(w / target); y0 = (h - nh) // 2; im = im[y0:y0 + nh]
    S = (H * 1.25) / im.shape[0]
    big = cv2.resize(im, (int(im.shape[1] * S), int(im.shape[0] * S)), interpolation=cv2.INTER_LANCZOS4 if S > 1 else cv2.INTER_AREA)
    blur = cv2.GaussianBlur(big, (0, 0), 1.2)
    big = cv2.addWeighted(big, 1.3, blur, -0.3, 0)
    return cv2.cvtColor(big, cv2.COLOR_BGR2RGB)


BLK = (11, 11, 11); WHT = (245, 245, 245); GRY = (150, 156, 166); PILL = (40, 40, 42); AXIS = (90, 90, 90)
BARCOL = {"grey": (154, 163, 175), "red": (255, 77, 94), "green": (22, 180, 122), "gold": (255, 194, 75)}


def info_frame(info, s, t, bar_times):
    img = Image.new("RGB", (W, H), BLK); d = ImageDraw.Draw(img)
    def fade(col, a): return tuple(int(BLK[i] + (col[i] - BLK[i]) * max(0, min(1, a))) for i in range(3))
    pin = ease((t - s) / 0.35)
    title = info.get("title", "")
    if title:
        f = font(FB, 40); tw = d.textlength(title, font=f); y = 470 - int(14 * (1 - pin))
        d.rounded_rectangle((W / 2 - tw / 2 - 34, y - 40, W / 2 + tw / 2 + 34, y + 40), 40, fill=fade(PILL, pin))
        d.text((W / 2, y), title, font=f, fill=fade(WHT, pin), anchor="mm")
    BASE, MAXH = 1180, 520
    d.line((150, BASE, 930, BASE), fill=fade(AXIS, pin), width=4)
    bars = info.get("bars", [])[:5]
    n = max(1, len(bars)); maxv = max([b.get("value", 1) for b in bars] + [1e-6])
    span = 780; bw = min(200, int(span / n * 0.62)); step = span / n
    for i, b in enumerate(bars):
        t0 = bar_times[i]
        if t < t0:
            continue
        p = ease((t - t0) / 0.6); x = 150 + step * (i + 0.5)
        h = int(MAXH * b.get("value", 0) / maxv * p)
        col = BARCOL.get(b.get("color", "grey"), BARCOL["grey"])
        if h > 2:
            d.rounded_rectangle((x - bw / 2, BASE - h, x + bw / 2, BASE - 2), 14, fill=col)
        a = ease((t - t0 - 0.15) / 0.3)
        disp = str(b.get("display", b.get("value", "")))
        d.text((x, BASE - h - 24), disp, font=font(FX, 50 if n <= 3 else 40), fill=fade(WHT, a), anchor="ms")
        d.text((x, BASE + 52), str(b.get("label", "")), font=font(FB, 40 if n <= 3 else 32), fill=fade(WHT, ease((t - t0) / 0.3)), anchor="mm")
        if b.get("sub"):
            d.text((x, BASE + 100), str(b["sub"]), font=font(FS, 30), fill=fade(GRY, ease((t - t0) / 0.3)), anchor="mm")
    tk = info.get("takeaway")
    if tk:
        tg = (bar_times[-1] if bar_times else s) + 0.55; p = ease((t - tg) / 0.35)
        if p > 0:
            d.text((W / 2, 1345 - int(10 * (1 - p))), tk, font=font(FX, 46), fill=fade((255, 77, 94), p), anchor="mm")
    return np.array(img)


# ---------- brand: handle watermark + Instagram outro ----------
FO = os.path.join(FONTS, "Oswald.ttf")


def oswald(size, weight=b"SemiBold"):
    k = ("osw", size, weight)
    if k not in _FC:
        f = ImageFont.truetype(FO, size)
        try:
            f.set_variation_by_name(weight)
        except Exception:
            pass
        _FC[k] = f
    return _FC[k]


def ig_glyph(size, stroke):
    """White Instagram-style glyph mask (rounded square, circle, dot) as L image."""
    m = Image.new("L", (size, size), 0); d = ImageDraw.Draw(m)
    r = size * 0.28; pad = stroke / 2
    d.rounded_rectangle((pad, pad, size - pad, size - pad), radius=r, outline=255, width=stroke)
    c = size / 2; cr = size * 0.23
    d.ellipse((c - cr, c - cr, c + cr, c + cr), outline=255, width=stroke)
    dr = size * 0.06; dx, dy = size * 0.74, size * 0.26
    d.ellipse((dx - dr, dy - dr, dx + dr, dy + dr), fill=255)
    return m


IG_GRAD = None


def ig_gradient(size):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    t = np.clip((xx * 0.55 + (1 - yy) * 0.45), 0, 1)[..., None]
    stops = [(0.0, (254, 218, 117)), (0.3, (250, 126, 30)), (0.55, (214, 41, 118)), (0.8, (150, 47, 191)), (1.0, (79, 91, 213))]
    out = np.zeros((size, size, 3), np.float32)
    for (a, ca), (b, cb) in zip(stops, stops[1:]):
        m = ((t >= a) & (t <= b)).astype(np.float32); f = (t - a) / (b - a)
        out += m * (np.array(ca) + (np.array(cb) - np.array(ca)) * f)
    return np.clip(out, 0, 255)


class Brand:
    def __init__(self, handle):
        self.handle = (handle or "").strip()
        if self.handle and not self.handle.startswith("@"):
            self.handle = "@" + self.handle
        self.small = None
        if self.handle:
            g = ig_glyph(36, 3); f = oswald(21)
            tw = int(f.getlength(self.handle.upper())) + 4
            im = Image.new("RGBA", (max(tw, 40), 72), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
            im.paste((255, 255, 255, 235), (int((im.width - 36) / 2), 0), g)
            d.text((im.width / 2, 46), self.handle.upper(), font=f, fill=(255, 255, 255, 220), anchor="mt")
            sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); sh.paste((0, 0, 0, 120), (0, 0), im.getchannel("A"))
            sh = sh.filter(ImageFilter.GaussianBlur(2)); sh.alpha_composite(im)
            self.small = np.array(sh).astype(np.float32)
            BIG = 150
            self.big_mask = np.array(ig_glyph(BIG, 11)).astype(np.float32)[..., None] / 255
            self.big_grad = ig_gradient(BIG)
            fb = oswald(40); bw = int(fb.getlength(self.handle.upper())) + 10
            ti = Image.new("RGBA", (bw, 60), (0, 0, 0, 0)); ImageDraw.Draw(ti).text((bw / 2, 4), self.handle.upper(), font=fb, fill=(255, 255, 255, 255), anchor="mt")
            self.big_text = np.array(ti).astype(np.float32)

    @staticmethod
    def _blend(frame, rgba, x, y, a=1.0):
        h, w = rgba.shape[:2]; x, y = int(x), int(y)
        if x < 0 or y < 0 or x + w > frame.shape[1] or y + h > frame.shape[0]:
            return
        al = rgba[..., 3:4] / 255 * a
        reg = frame[y:y + h, x:x + w].astype(np.float32)
        frame[y:y + h, x:x + w] = (reg * (1 - al) + rgba[..., :3] * al).astype(np.uint8)

    def watermark(self, frame, t):
        if self.small is None:
            return frame
        right = int(t // 12) % 2 == 0
        w = self.small.shape[1]
        x = (W - 70 - w) if right else 70
        y = 470 if right else 1030
        self._blend(frame, self.small, x, y, 0.85)
        return frame

    def outro(self, frame, p, t):
        """p: 0..1 progress of the outro."""
        dim = ease(p / 0.15)
        f = frame.astype(np.float32) * (1 - 0.62 * dim)
        g = f.mean(axis=2, keepdims=True); f = f * (1 - 0.35 * dim) + g * 0.35 * dim
        frame = f.astype(np.uint8)
        if self.small is None:
            return frame
        k = ease((p - 0.05) / 0.2)
        if k <= 0:
            return frame
        BIG = self.big_mask.shape[0]
        col = np.full((BIG, BIG, 3), 255, np.float32)
        gmix = max(0.0, math.sin(min(1, max(0, (p - 0.15) / 0.7)) * math.pi))
        col = col * (1 - gmix) + self.big_grad * gmix
        rgba = np.concatenate([col, self.big_mask * 255], axis=2)
        s = 0.85 + 0.15 * k
        if s != 1:
            rgba = cv2.resize(rgba, (int(BIG * s), int(BIG * s)), interpolation=cv2.INTER_LINEAR)
        cy = 915
        self._blend(frame, rgba, W / 2 - rgba.shape[1] / 2, cy - rgba.shape[0] / 2, k)
        tk = ease((p - 0.12) / 0.2)
        if tk > 0:
            self._blend(frame, self.big_text, W / 2 - self.big_text.shape[1] / 2, cy + 95 + (1 - tk) * 12, tk)
        return frame


CF_SIZE = 44


def wrap(txt):
    CF = font(FB, CF_SIZE)
    if CF.getlength(txt) <= 760 and len(txt) <= 28:
        return [txt]
    ws = txt.split(); best = None
    for k in range(1, len(ws)):
        a, b = " ".join(ws[:k]), " ".join(ws[k:]); sc = abs(CF.getlength(a) - CF.getlength(b))
        if best is None or sc < best[0]:
            best = (sc, [a, b])
    return best[1] if best else [txt]


class Captioner:
    def __init__(self, caps):
        self.caps = caps; self.cache = {}

    def img(self, txt):
        if txt in self.cache:
            return self.cache[txt]
        CF = font(FB, CF_SIZE); lines = wrap(txt); lh = int(CF_SIZE * 1.15 * 1.18); hh = lh * len(lines) + 40
        im = Image.new("RGBA", (W, hh), (0, 0, 0, 0)); sh = Image.new("RGBA", (W, hh), (0, 0, 0, 0))
        d = ImageDraw.Draw(im); ds = ImageDraw.Draw(sh)
        for i, l in enumerate(lines):
            y = 20 + i * lh
            ds.text((W / 2, y + 3), l, font=CF, fill=(0, 0, 0, 153), anchor="ma")
            d.text((W / 2, y), l, font=CF, fill=(255, 255, 255, 255), anchor="ma")
        sh = sh.filter(ImageFilter.GaussianBlur(3)); sh.alpha_composite(im)
        arr = np.array(sh).astype(np.float32)
        self.cache[txt] = arr; return arr

    def draw(self, frame, t):
        for s, e, txt in self.caps:
            if s <= t < e:
                c = self.img(txt); a = min(1, (t - s) / 0.06)
                y = 1480 + 14 - c.shape[0]
                al = c[..., 3:4] / 255 * a
                reg = frame[y:y + c.shape[0]].astype(np.float32)
                frame[y:y + c.shape[0]] = (reg * (1 - al) + c[..., :3] * al).astype(np.uint8)
                return frame
        return frame


def render(shots, words, caps, punch_times, mix_wav, out_path, dur, scale=1.0, crf="20", progress=None, handle="", outro_at=None):
    """shots: list of dict(start, end, kind='image'|'info', img=array|None, info=dict, fx, bar_times)."""
    for i, sh in enumerate(shots):
        sh.setdefault("mov", MOV[i % len(MOV)])
    capr = Captioner(caps)
    brand = Brand(handle)

    def punch(t):
        v = 0
        for a in punch_times:
            d = t - a + 0.04
            if 0 <= d < 0.5:
                v = max(v, (d / 0.08 if d < 0.08 else math.exp(-(d - 0.08) * 7)))
        return v

    def shot_frame(sh, t):
        if sh["kind"] == "info":
            return info_frame(sh["info"], sh["start"], t, sh["bar_times"])
        s, e = sh["start"], sh["end"]; z0, z1, x0, y0, x1, y1 = sh["mov"]
        p = eout((t - s) / max(e - s, 0.01)); im = sh["img"]; h, w = im.shape[:2]
        base = min(w / W, h / H)
        z = (z0 + (z1 - z0) * p) * (1 + 0.045 * punch(t)) * 1.03
        cx = (x0 + (x1 - x0) * p) * w; cy = (y0 + (y1 - y0) * p) * h
        seed = sh["seed"]
        sx = 7 * math.sin(t * 1.3 + seed % 7) + 4 * math.sin(t * 2.9)
        sy = 6 * math.sin(t * 1.1 + 1.7) + 3 * math.sin(t * 3.3 + 0.4)
        rot = 0.45 * math.sin(t * 0.9 + seed % 5)
        cw, chh = W * base / z, H * base / z
        cx = min(max(cx, cw / 2 + 12), w - cw / 2 - 12); cy = min(max(cy, chh / 2 + 12), h - chh / 2 - 12)
        k = W / cw; M = cv2.getRotationMatrix2D((cx, cy), rot, k)
        M[0, 2] += W / 2 - cx + sx; M[1, 2] += H / 2 - cy + sy
        f = cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        f = fx_layer(f, sh.get("fx", "none"), t)
        return (f * GRAD).astype(np.uint8)

    for i, sh in enumerate(shots):
        sh["seed"] = i * 7919

    XF = 0.14

    def zoomed(f, z):
        M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, z); return cv2.warpAffine(f, M, (W, H), borderMode=cv2.BORDER_REFLECT)

    def frame_at(t):
        for i, sh in enumerate(shots):
            if sh["start"] <= t < sh["end"] or i == len(shots) - 1:
                f = shot_frame(sh, t)
                if i > 0 and t < sh["start"] + XF:
                    a = eio((t - sh["start"]) / XF); g = shot_frame(shots[i - 1], t)
                    g = zoomed(g, 1 + 0.10 * a); f = zoomed(f, 1.06 - 0.06 * a)
                    if a < 0.5:
                        g = cv2.GaussianBlur(g, (0, 0), 1 + 6 * a)
                    f = (g * (1 - a) + f * a).astype(np.uint8)
                return f

    ow, oh = int(W * scale) // 2 * 2, int(H * scale) // 2 * 2
    tmp = out_path + ".part.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{ow}x{oh}", "-r", str(FPS), "-i", "-",
           "-i", mix_wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf),
           "-profile:v", "main", "-level", "4.0", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
           "-movflags", "+faststart", "-shortest", tmp]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    N = int(dur * FPS)
    for k in range(N):
        t = k / FPS
        f = frame_at(t)
        if t < 0.15:
            f = (f * (t / 0.15)).astype(np.uint8)
        f = np.ascontiguousarray(f)
        if outro_at is not None and t >= outro_at:
            f = brand.outro(f, (t - outro_at) / max(0.1, dur - outro_at), t)
        else:
            f = capr.draw(f, t)
            f = brand.watermark(f, t)
        if scale != 1.0:
            f = cv2.resize(f, (ow, oh), interpolation=cv2.INTER_AREA)
        p.stdin.write(f.tobytes())
        if progress and k % 15 == 0:
            progress(k / N)
    p.stdin.close(); rc = p.wait()
    if rc != 0:
        raise RuntimeError("ffmpeg render fail")
    os.replace(tmp, out_path)
