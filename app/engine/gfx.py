"""Infographic-only scenes (no images): black background, Poppins, kinetic data graphics.

Kinds: headline, number, compare, line, percent, list (+ the existing bar chart 'info' in render.py).
Every element lives between y≈400 and y≈1330 so the Reels UI and the bottom captions stay clear.
"""
import math
import numpy as np, cv2
from PIL import Image, ImageDraw
from .render import W, H, font, FB, FX, FS, ease, eout, eio

KINDS = ("headline", "number", "compare", "line", "percent", "list", "character", "map", "impact", "stack", "cta", "logo", "versus", "photo", "set")
BG = (11, 11, 11)
WHT = (245, 245, 245); GRY = (150, 156, 166); DIM = (70, 72, 78); CARD = (22, 23, 26); PILL = (40, 40, 42)
COL = {"green": (34, 197, 120), "red": (255, 77, 94), "gold": (255, 194, 75), "grey": (154, 163, 175),
       "white": WHT, "blue": (90, 160, 255)}


def col(name, default="gold"):
    return COL.get(str(name or default).lower(), COL[default])


def mixc(c, a, base=BG):
    a = max(0.0, min(1.0, a))
    return tuple(int(base[i] + (c[i] - base[i]) * a) for i in range(3))


# ---------- background: black + faint drifting dot grid + vignette ----------
def _bg():
    g = np.zeros((H + 60, W, 3), np.float32) + np.array(BG, np.float32)
    for y in range(0, H + 60, 60):
        for x in range(30, W, 60):
            cv2.circle(g, (x, y), 2, (24, 25, 27), -1, cv2.LINE_AA)
    yy, xx = np.mgrid[0:H + 60, 0:W]
    v = 1 - 0.35 * np.clip(np.hypot((xx - W / 2) / (W * 1.1), (yy - H * 0.45) / (H * 0.9)), 0, 1) ** 2
    return np.clip(g * v[..., None], 0, 255).astype(np.uint8)


_BG = _bg()


_PR = np.random.RandomState(5)
_BOKEH = [(_PR.uniform(0, W), _PR.uniform(0, H), _PR.uniform(3, 9), _PR.uniform(12, 40), _PR.uniform(0, 6.28), _PR.choice([0, 1, 2])) for _ in range(34)]
_BCOL = [(255, 194, 75), (34, 197, 120), (90, 160, 255)]


def bg(t):
    off = int(t * 9) % 60
    g = _BG[off:off + H].copy()
    small = np.zeros((H // 4, W // 4, 3), np.float32)
    for (x, y, r, sp, ph, c) in _BOKEH:
        yy = (y - t * sp) % H; xx = x + 25 * math.sin(t * 0.6 + ph); a = 0.35 + 0.35 * math.sin(t * 1.5 + ph)
        col = _BCOL[c]
        cv2.circle(small, (int(xx / 4), int(yy / 4)), max(1, int(r / 4)), (col[0] * a, col[1] * a, col[2] * a), -1, cv2.LINE_AA)
    small = cv2.GaussianBlur(small, (0, 0), 2.2) * 0.55
    return np.clip(g.astype(np.float32) + cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR), 0, 255).astype(np.uint8)


def burst(d, x, y, tr, color, n=14, r0=60, r1=230):
    """Radial spark burst when something lands (tr = seconds since landing)."""
    if tr < 0 or tr > 0.5:
        return
    p = eout(tr / 0.5); a = 1 - tr / 0.5
    for i in range(n):
        ang = i * 2 * math.pi / n + 0.3
        ra, rb = r0 + (r1 - r0) * p * 0.6, r0 + (r1 - r0) * p
        d.line((x + ra * math.cos(ang), y + ra * math.sin(ang), x + rb * math.cos(ang), y + rb * math.sin(ang)), fill=mixc(color, a), width=6)


def fmt_num(v, decimals=0):
    """Indian grouping: 12,50,000."""
    neg = v < 0; v = abs(v)
    s = f"{v:.{decimals}f}"
    ip, _, dp = s.partition(".")
    if len(ip) > 3:
        head, tail = ip[:-3], ip[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:]); head = head[:-2]
        if head:
            parts.insert(0, head)
        ip = ",".join(parts + [tail])
    return ("-" if neg else "") + ip + ("." + dp if dp else "")


def fit_font(d, text, path, size, maxw, minsize=34):
    while size > minsize and d.textlength(text, font=font(path, size)) > maxw:
        size -= 4
    return font(path, size)


def title_pill(d, title, t, s):
    if not title:
        return
    p = ease((t - s) / 0.35)
    f = fit_font(d, title, FB, 40, 860); tw = d.textlength(title, font=f); y = 470 - int(14 * (1 - p))
    d.rounded_rectangle((W / 2 - tw / 2 - 34, y - 40, W / 2 + tw / 2 + 34, y + 40), 40, fill=mixc(PILL, p))
    d.text((W / 2, y), title, font=f, fill=mixc(WHT, p), anchor="mm")


def takeaway(d, text, t, t0, y=1300):
    if not text or t < t0:
        return
    p = ease((t - t0) / 0.35)
    f = fit_font(d, text, FX, 46, 900)
    d.text((W / 2, y - int(10 * (1 - p))), text, font=f, fill=mixc(COL["red"], p), anchor="mm")


def glow(arr, mask_img, color, strength=0.55):
    """Add a soft coloured bloom from a white-on-black L mask (half resolution)."""
    m = np.asarray(mask_img, np.float32) / 255.0
    if not m.any():
        return arr
    m = cv2.GaussianBlur(m, (0, 0), 22)
    m = cv2.resize(m, (W, H), interpolation=cv2.INTER_LINEAR)[..., None]
    return np.clip(arr.astype(np.float32) + m * np.array(color, np.float32) * strength, 0, 255).astype(np.uint8)


def wrap_words(d, words, f, maxw):
    lines, cur = [], []
    for w in words:
        test = " ".join(cur + [w])
        if cur and d.textlength(test, font=f) > maxw:
            lines.append(cur); cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(cur)
    return lines


# ---------- kinds ----------
def k_headline(img, d, sp, s, t, cues):
    title_pill(d, sp.get("title"), t, s)
    words = str(sp.get("text", "")).split()
    hl = {w.lower().strip(".,!?") for w in str(sp.get("highlight", "")).split()}
    hc = col(sp.get("color"), "gold")
    size = 104
    while True:
        f = font(FX, size); lines = wrap_words(d, words, f, 900)
        if len(lines) <= 4 or size <= 60:
            break
        size -= 8
    lh = int(size * 1.18); y0 = 860 - lh * len(lines) / 2 + lh / 2
    k = 0; under = []
    for li, ln in enumerate(lines):
        lw = d.textlength(" ".join(ln), font=f); x = W / 2 - lw / 2; y = y0 + li * lh
        for w in ln:
            p = eout((t - s - 0.05 - k * 0.07) / 0.28); k += 1
            ww = d.textlength(w, font=f)
            if p > 0:
                is_h = w.lower().strip(".,!?") in hl
                c = hc if is_h else WHT
                d.text((x, y + 40 * (1 - p)), w, font=f, fill=mixc(c, p), anchor="lm")
                if is_h:
                    under.append((x, ww, y, p))
            x += ww + d.textlength(" ", font=f)
    for x, ww, y, p in under:
        u = ease((t - s - 0.45) / 0.4)
        if u > 0:
            d.rounded_rectangle((x, y + size * 0.52, x + ww * u, y + size * 0.52 + 10), 5, fill=hc)
    sub = sp.get("sub")
    if sub:
        p = ease((t - s - 0.6) / 0.4)
        d.text((W / 2, y0 + len(lines) * lh + 10), sub, font=fit_font(d, sub, FS, 44, 900), fill=mixc(GRY, p), anchor="mm")
    return img


def k_number(img, d, sp, s, t, cues):
    title_pill(d, sp.get("title"), t, s)
    tc = cues[0] if cues else s + 0.1
    t0 = s + 0.08
    dur_c = min(max(0.9, tc - t0 + 0.4), 2.6)
    v1 = float(sp.get("value", 0)); v0 = float(sp.get("from", 0)); dec = int(sp.get("decimals", 0))
    p = eout((t - t0) / dur_c)
    v = v0 + (v1 - v0) * p
    txt = f"{sp.get('prefix', '')}{fmt_num(v, dec)}{sp.get('suffix', '')}"
    final = f"{sp.get('prefix', '')}{fmt_num(v1, dec)}{sp.get('suffix', '')}"
    c = col(sp.get("color"), "green")
    a = ease((t - t0) / 0.25)
    f = fit_font(d, final, FX, 190, 960, 80)
    sc = 0.86 + 0.14 * eout((t - t0) / 0.35)
    if a > 0:
        m = Image.new("L", (W // 2, H // 2), 0)
        ImageDraw.Draw(m).text((W / 4, 430), final, font=font(FX, max(10, int(f.size * sc / 2))), fill=int(150 * a), anchor="mm")
        d.text((W / 2, 860), txt, font=font(FX, max(10, int(f.size * sc))), fill=mixc(c, a), anchor="mm")
    burst(d, W / 2, 860, t - (t0 + dur_c), c, r0=200, r1=480)
    lab = sp.get("label")
    if lab:
        q = ease((t - t0 - 0.35) / 0.35)
        d.text((W / 2, 1010), lab, font=fit_font(d, lab, FS, 48, 920), fill=mixc(WHT, q), anchor="mm")
    sub = sp.get("sub")
    if sub:
        q = ease((t - t0 - 0.6) / 0.35)
        d.text((W / 2, 1080), sub, font=fit_font(d, sub, FS, 38, 920), fill=mixc(GRY, q), anchor="mm")
    takeaway(d, sp.get("takeaway"), t, t0 + dur_c + 0.2)
    arr = np.array(img)
    return glow(arr, m, c, 0.5) if a > 0 else arr


def _card(d, box, side, t, t0, label_y):
    x0, y0, x1, y1 = box
    p = eout((t - t0) / 0.4)
    if p <= 0:
        return
    c = col(side.get("color"), "grey")
    dy = int(50 * (1 - p))
    d.rounded_rectangle((x0, y0 + dy, x1, y1 + dy), 34, fill=mixc(CARD, p), outline=mixc(c, p), width=5)
    cx = (x0 + x1) / 2
    lab = str(side.get("label", ""))
    d.text((cx, y0 + 80 + dy), lab, font=fit_font(d, lab, FB, 42, x1 - x0 - 40), fill=mixc(WHT, p), anchor="mm")
    val = str(side.get("display", side.get("value", "")))
    d.text((cx, (y0 + y1) / 2 + 30 + dy), val, font=fit_font(d, val, FX, 96, x1 - x0 - 40, 40), fill=mixc(c, p), anchor="mm")
    sub = side.get("sub")
    if sub:
        d.text((cx, y1 - 70 + dy), str(sub), font=fit_font(d, str(sub), FS, 32, x1 - x0 - 40), fill=mixc(GRY, p), anchor="mm")


def k_compare(img, d, sp, s, t, cues):
    title_pill(d, sp.get("title"), t, s)
    tl = s + 0.08
    tr = max(cues[1] if len(cues) > 1 else tl + 0.6, tl + 0.35)
    _card(d, (90, 620, 520, 1180), sp.get("left", {}), t, tl, 0)
    _card(d, (560, 620, 990, 1180), sp.get("right", {}), t, tr, 0)
    p = ease((t - tr - 0.15) / 0.3)
    if p > 0:
        r = 52 * (0.6 + 0.4 * eout((t - tr - 0.15) / 0.3))
        d.ellipse((W / 2 - r, 900 - r, W / 2 + r, 900 + r), fill=mixc((255, 255, 255), p), outline=BG, width=8)
        d.text((W / 2, 900), str(sp.get("vs", "VS")), font=font(FX, 36), fill=BG, anchor="mm")
    takeaway(d, sp.get("takeaway"), t, tr + 0.7)
    return img


def k_line(img, d, sp, s, t, cues):
    title_pill(d, sp.get("title"), t, s)
    pts = sp.get("points", [])[:12]
    if len(pts) < 2:
        return img
    t0 = min(cues[0] if cues else s + 0.15, s + 0.3)
    X0, X1, Y0, Y1 = 150, 930, 660, 1160
    vals = [float(p.get("value", 0)) for p in pts]
    lo, hi = min(vals), max(vals)
    if sp.get("zero", True) and lo > 0:
        lo = 0
    rngv = (hi - lo) or 1
    xy = [(X0 + (X1 - X0) * i / (len(pts) - 1), Y1 - (v - lo) / rngv * (Y1 - Y0)) for i, v in enumerate(vals)]
    a = ease((t - s) / 0.3)
    for k in range(4):
        y = Y0 + (Y1 - Y0) * k / 3
        d.line((X0, y, X1, y), fill=mixc((32, 33, 37), a), width=2)
    d.line((X0, Y1, X1, Y1), fill=mixc((90, 90, 90), a), width=4)
    c = col(sp.get("color"), "green")
    p = eout((t - t0) / 1.4)
    total = p * (len(xy) - 1)
    full = int(total)
    draw = xy[:full + 1]
    if full < len(xy) - 1:
        fr = total - full; (ax, ay), (bx, by) = xy[full], xy[full + 1]
        draw = draw + [(ax + (bx - ax) * fr, ay + (by - ay) * fr)]
    if len(draw) >= 2 and t >= t0:
        poly = [(draw[0][0], Y1)] + draw + [(draw[-1][0], Y1)]
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(ov).polygon(poly, fill=c + (40,))
        img.paste(Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB"))
        d = ImageDraw.Draw(img)
        d.line(draw, fill=c, width=10, joint="curve")
    n = len(pts)
    for i, (x, y) in enumerate(xy):
        if t >= t0 and i <= total + 0.001:
            d.ellipse((x - 11, y - 11, x + 11, y + 11), fill=c, outline=BG, width=4)
        if n <= 7 or i in (0, n - 1):
            d.text((x, Y1 + 46), str(pts[i].get("label", "")), font=font(FS, 32 if n <= 7 else 30), fill=mixc(GRY, a), anchor="mm")
    if p > 0.98 or (t - t0) > 1.4:
        q = ease((t - t0 - 1.4) / 0.3)
        x, y = xy[-1]
        lab = str(sp.get("display") or pts[-1].get("display") or fmt_num(vals[-1]))
        f = font(FX, 50); tw = d.textlength(lab, font=f)
        bx = min(max(x, tw / 2 + 50), W - tw / 2 - 50)
        d.rounded_rectangle((bx - tw / 2 - 24, y - 110, bx + tw / 2 + 24, y - 40), 20, fill=mixc(c, q))
        d.text((bx, y - 75), lab, font=f, fill=mixc(BG, q, c), anchor="mm")
        if pts[0].get("display"):
            x0_, y0_ = xy[0]
            d.text((x0_, y0_ - 50), str(pts[0]["display"]), font=font(FB, 40), fill=mixc(GRY, q), anchor="lm")
    takeaway(d, sp.get("takeaway"), t, t0 + 1.8)
    return img


def k_percent(img, d, sp, s, t, cues):
    title_pill(d, sp.get("title"), t, s)
    tc = cues[0] if cues else s + 0.1
    t0 = s + 0.08
    dur_c = min(max(1.0, tc - t0 + 0.4), 2.6)
    v = max(0.0, min(100.0, float(sp.get("value", 0))))
    c = col(sp.get("color"), "gold")
    a = ease((t - s) / 0.3)
    cx, cy, R, wd = W / 2, 840, 250, 44
    d.ellipse((cx - R, cy - R, cx + R, cy + R), outline=mixc((34, 35, 39), a), width=wd)
    p = eout((t - t0) / dur_c)
    if p > 0:
        d.arc((cx - R, cy - R, cx + R, cy + R), -90, -90 + 360 * v / 100 * p, fill=c, width=wd)
        dec = int(sp.get("decimals", 0))
        d.text((cx, cy), f"{fmt_num(v * p, dec)}%", font=font(FX, 130), fill=WHT, anchor="mm")
        burst(d, cx, cy, t - (t0 + dur_c), c, r0=R + 30, r1=R + 170)
    lab = sp.get("label")
    if lab:
        q = ease((t - t0 - 0.4) / 0.35)
        d.text((W / 2, cy + R + 90), lab, font=fit_font(d, lab, FS, 46, 920), fill=mixc(WHT, q), anchor="mm")
    takeaway(d, sp.get("takeaway"), t, t0 + dur_c + 0.2, y=cy + R + 170)
    return img


def _icon(d, x, y, style, i, c, p):
    r = 34
    d.ellipse((x - r, y - r, x + r, y + r), fill=mixc(c, p))
    ink = mixc(BG, p, c)
    if style == "check":
        d.line([(x - 15, y + 1), (x - 4, y + 13), (x + 17, y - 12)], fill=ink, width=8, joint="curve")
    elif style == "cross":
        d.line([(x - 13, y - 13), (x + 13, y + 13)], fill=ink, width=8); d.line([(x - 13, y + 13), (x + 13, y - 13)], fill=ink, width=8)
    else:
        d.text((x, y + 2), str(i + 1), font=font(FX, 38), fill=ink, anchor="mm")


def k_list(img, d, sp, s, t, cues):
    title_pill(d, sp.get("title"), t, s)
    items = sp.get("items", [])[:5]
    style = sp.get("style", "num")
    c = col(sp.get("color"), {"check": "green", "cross": "red"}.get(style, "gold"))
    n = len(items)
    gap = 150 if n <= 4 else 125
    y0 = 860 - gap * (n - 1) / 2
    for i, it in enumerate(items):
        txt = it.get("text", "") if isinstance(it, dict) else str(it)
        ti = cues[i] if i < len(cues) else s + 0.15 + 0.5 * i
        if i == 0:
            ti = min(ti, s + 0.5)
        p = eout((t - ti) / 0.35)
        if p <= 0:
            continue
        y = y0 + i * gap; x = 120 - 60 * (1 - p)
        d.rounded_rectangle((x, y - 58, 980, y + 58), 30, fill=mixc(CARD, p))
        _icon(d, x + 70, y, style, i, c, p)
        d.text((x + 130, y), txt, font=fit_font(d, txt, FB, 46, 980 - (x + 130) - 30, 30), fill=mixc(WHT, p), anchor="lm")
    return img


def _bubble(d, x, y, text, p, tail_x):
    if not text or p <= 0:
        return
    f = font(FB, 44)
    words = str(text).split(); lines = wrap_words(d, words, f, 560)
    tw = max(d.textlength(" ".join(l), font=f) for l in lines); lh = 58
    bw, bh = tw + 60, lh * len(lines) + 36
    sc = 0.7 + 0.3 * eout(p)
    bw2, bh2 = bw * sc, bh * sc
    x = min(max(x, bw2 / 2 + 40), W - bw2 / 2 - 40)
    fill = mixc(WHT, p)
    d.rounded_rectangle((x - bw2 / 2, y - bh2, x + bw2 / 2, y), 30, fill=fill)
    tx = min(max(tail_x, x - bw2 / 2 + 40), x + bw2 / 2 - 40)
    d.polygon([(tx - 18, y - 2), (tx + 18, y - 2), (tx, y + 30)], fill=fill)
    if p > 0.6:
        for i, l in enumerate(lines):
            d.text((x, y - bh2 + 18 + lh / 2 + i * lh * sc), " ".join(l), font=font(FB, max(10, int(44 * sc))), fill=BG, anchor="mm")


def _world(env, t, boxes, cx, base_y, scale, yaw, pitch=14):
    """Coloured 3D world: sky + ground + scenery + the given boxes, one camera."""
    from . import voxel, env3d
    arr = env3d.sky(env, t)
    arr[base_y - 60:] = env3d.ENVS[env][2]
    voxel.draw_boxes(arr, env3d.ground_boxes(env), cx=cx, base_y=base_y, scale=scale, yaw=yaw, pitch=pitch)
    voxel.draw_boxes(arr, env3d.layout(env, t) + boxes, cx=cx, base_y=base_y, scale=scale, yaw=yaw, pitch=pitch)
    return arr


def k_character(img, d, sp, s, t, cues):
    from . import voxel, env3d
    two = bool(sp.get("who2"))
    tl = t - s
    a = eout(tl / 0.45)
    specs = [(sp.get("who", "ashu"), sp.get("mood", "explain"), sp.get("prop", ""), sp.get("say"))]
    if two:
        specs.append((sp.get("who2"), sp.get("mood2", "explain"), sp.get("prop2", ""), sp.get("say2")))
    env = env3d.name(sp.get("env"))
    scale = (25 if two else 28) * (1 + 0.12 * eout(tl / 3.0))
    yaw = (-0.5 + 1.0 * eio(tl / 3.2)) + 0.1 * math.sin(tl * 2.1)
    boxes = []
    offs = [-7.5, 7.5] if two else [0.0]
    for i, ((who, mood, prop, say), ox) in enumerate(zip(specs, offs)):
        q = (tl - 0.12 * i) / 0.42
        lift = 14 * (1 - q) ** 2 if 0 <= q < 1 else (14 if q < 0 else 0.7 * math.sin(min(1.0, (q - 1) * 2.2) * math.pi) * math.exp(-(q - 1)))
        boxes += voxel.char_boxes(who, mood, prop, t=tl, ph=i * 1.7, ox=ox - (2 if two else 0) * 0, oy=lift)
    base_y = 1330
    if env:
        arr = _world(env, t, boxes, 540, base_y, scale, yaw)
    else:
        arr = np.array(img)
        for ox in offs:
            voxel.platform(arr, 540 + ox * scale * math.cos(yaw), base_y + 8, rx=(150 if two else 200) * scale / 28,
                           color=col(sp.get("color"), "green"), a=a)
        voxel.draw_boxes(arr, boxes, cx=540, base_y=base_y, scale=scale, yaw=yaw, pitch=14, ground=voxel.SAND)
    img2 = Image.fromarray(arr); d2 = ImageDraw.Draw(img2)
    title_pill(d2, sp.get("title"), t, s)
    for i, ((who, mood, prop, say), ox) in enumerate(zip(specs, offs)):
        tb = cues[i] if i < len(cues) else s + 0.5 + 0.8 * i
        sx = 540 + ox * scale * math.cos(yaw) * 0.95
        head_top = base_y - 19.5 * scale * 0.95
        _bubble(d2, sx + (50 if not two else 0), head_top - 30, say, ease((t - tb) / 0.3), sx + 20)
    return np.array(img2)

# ---------- impact: 3D hook (camera slam + flash + shake + character + slamming number + raining money) ----------
_RNG = np.random.RandomState(11)
_RAIN = [(_RNG.uniform(60, W - 60), _RNG.uniform(-1.0, 0.0), _RNG.uniform(500, 900), _RNG.uniform(24, 44), _RNG.uniform(0, 6.28), _RNG.uniform(4, 9)) for _ in range(22)]


def _coin(d, x, y, r, ang, a):
    sq = abs(math.cos(ang)); rx = max(3, r * sq); th = max(2, r * 0.18)
    edge = mixc((168, 118, 20), a); face = mixc((255, 200, 60), a); hi = mixc((255, 232, 140), a)
    d.ellipse((x - rx, y - r + th, x + rx, y + r + th), fill=edge)
    d.ellipse((x - rx, y - r, x + rx, y + r), fill=face)
    if sq > 0.55:
        d.ellipse((x - rx * 0.72, y - r * 0.72, x + rx * 0.72, y + r * 0.72), outline=hi, width=max(2, int(r * 0.08)))
        d.text((x, y + 1), "₹", font=font(FX, max(10, int(r * 1.05 * sq))), fill=mixc((150, 98, 10), a), anchor="mm")


def _note(d, x, y, r, ang, a):
    w = r * 2.6; h = r * 1.3 * max(0.15, abs(math.cos(ang)))
    c, sn = math.cos(ang * 0.6), math.sin(ang * 0.6)
    pts = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
    P = [(x + px * c - py * sn, y + px * sn + py * c) for px, py in pts]
    d.polygon(P, fill=mixc((46, 160, 90), a), outline=mixc((20, 90, 50), a))
    d.ellipse((x - r * 0.35, y - r * 0.35, x + r * 0.35, y + r * 0.35), outline=mixc((200, 240, 210), a), width=3)


def k_impact(img, d, sp, s, t, cues):
    """Hook: extreme close-up on a shocked character, then a camera whip-out with the number slamming in,
    shockwave, shake and money burst; optional hero prop (sp['set']) next to the character."""
    from . import voxel, props
    tl = t - s
    c = col(sp.get("color"), "red")
    t0 = max(min(cues[0] if cues else s + 0.55, s + 0.75), s + 0.45)   # short close-up first, the slam never waits long
    th = t0 - s
    hero = props.name(sp.get("set")) if sp.get("set") else None
    # camera: close-up on the face -> whip back -> slow push-in + orbit
    if tl < th:
        q = tl / max(th, 0.01)
        scale = 74 - 10 * eout(q); face_y = 930; yaw = -0.25 + 0.18 * q; tilt = -3.0 * (1 - q); focus = 1.0
    else:
        q = (tl - th) / 0.28
        e = eout(min(1.0, q))
        over = 0.06 * math.sin(min(1.0, q) * math.pi) if q < 1 else 0
        scale = (64 + ((34 if hero else 42) - 64) * e) * (1 - over) + 1.2 * eio(min(1.0, (tl - th) / 3.0)) * 4
        face_y = 930 + ((850 if hero else 800) - 930) * e; focus = 1 - e
        yaw = -0.07 + 0.45 * eio(min(1.0, (tl - th) / 3.2)); tilt = 0.0
    base_y = face_y + 17.06 * scale
    who = sp.get("who", "ashu")
    ox = -6.5 if hero else 0.0
    cb = voxel.char_boxes(who, sp.get("mood", "shock"), sp.get("prop", ""), t=tl, ox=ox,
                          oy=0.5 * abs(math.sin(tl * 9)) * max(0.0, 1 - abs(tl - th) / 0.6))
    boxes = list(cb); pl = []
    if hero:
        bx, pn = props.PROPS[hero](sp, max(0.0, tl - 0.2))
        dx = 10.5
        boxes += [(f"h_{b[0]}", b[1] + dx, b[2], b[3] - 2, b[4], b[5], b[6], b[7], b[8], b[9]) for b in bx]
        for p in pn:
            if p["kind"] == "globe":
                continue
            x0, y0, z0 = p["x"] + dx, p["y"], p["z"] - 2 + 0.03
            im = props.panel_img(p, max(0.0, tl - 0.35), int(max(64, p["w"] * 40)), int(max(48, p["h"] * 40)))
            pl.append({"img": im, "quad": [[x0, y0 + p["h"], z0], [x0 + p["w"], y0 + p["h"], z0], [x0 + p["w"], y0, z0], [x0, y0, z0]]})
    arr = _stage(t)
    # close-up is centred on the character's face, the wide shot on the whole group
    cxs = 540 - (ox * focus + (2.0 if hero else 0.0) * (1 - focus)) * scale * math.cos(yaw)
    voxel.draw_boxes(arr, boxes, cx=cxs, base_y=base_y, scale=scale, yaw=yaw, pitch=12, panels=pl, ground=voxel.SAND)
    pil = Image.fromarray(arr); d2 = ImageDraw.Draw(pil)
    rain = sp.get("rain", "coins")
    if rain in ("coins", "notes") and tl >= th:
        for i, (x, ph, sp_, r, a0, spin) in enumerate(_RAIN):
            # burst outward from behind the character, then fall
            k = tl - th
            vx = (x - 540) / 540 * 900; vy = -900 - 400 * ph
            xx = 540 + vx * k; yy = 700 + vy * k + 1400 * k * k
            if -60 < yy < H - 250:
                (_coin if rain == "coins" else _note)(d2, xx, yy, r, a0 + tl * spin, 1.0)
    # shockwave ring at the slam
    k = tl - th
    if 0 <= k < 0.5:
        rr = 80 + 900 * eout(k / 0.5)
        d2.ellipse((540 - rr, 560 - rr * 0.5, 540 + rr, 560 + rr * 0.5), outline=mixc(c, 1 - k / 0.5), width=int(14 * (1 - k / 0.5)) + 2)
    # slamming number + label
    if "value" in sp and t >= t0:
        q = (t - t0) / 0.24
        sc = 2.6 - 1.6 * eout(q) if q < 1 else 1 + 0.05 * math.sin((t - t0) * 6)
        dec = int(sp.get("decimals", 0)); v1 = float(sp["value"])
        v = v1 * eout((t - t0) / 0.6) if sp.get("count", True) and v1 >= 10 else v1
        txt = f"{sp.get('prefix', '')}{fmt_num(v, dec)}{sp.get('suffix', '')}"
        final = f"{sp.get('prefix', '')}{fmt_num(v1, dec)}{sp.get('suffix', '')}"
        f0 = fit_font(d2, final, FX, 210, 960, 80)
        f = font(FX, max(10, int(f0.size * sc)))
        a = min(1.0, q * 3)
        m = Image.new("L", (W // 2, H // 2), 0)
        ImageDraw.Draw(m).text((W / 4, 260), final, font=font(FX, max(10, f0.size // 2)), fill=int(190 * a), anchor="mm")
        d2.text((W / 2 + 6, 526), txt, font=f, fill=(0, 0, 0), anchor="mm")
        d2.text((W / 2, 520), txt, font=f, fill=mixc(c, a), anchor="mm")
        lab = sp.get("label")
        if lab:
            p2 = ease((t - t0 - 0.25) / 0.25)
            fl_ = fit_font(d2, lab, FB, 58, 900); tw = d2.textlength(lab, font=fl_)
            d2.rounded_rectangle((W / 2 - tw / 2 - 26, 660 - 40, W / 2 + tw / 2 + 26, 660 + 40), 40, fill=mixc((20, 20, 22), p2))
            d2.text((W / 2, 660), lab, font=fl_, fill=mixc(WHT, p2), anchor="mm")
        arr = glow(np.array(pil), m, c, 0.75)
    else:
        arr = np.array(pil)
    # white flash on the slam + shake + dutch tilt during the close-up
    if 0 <= k < 0.12:
        arr = cv2.addWeighted(arr, 1 - 0.55 * (1 - k / 0.12), np.full_like(arr, 255), 0.55 * (1 - k / 0.12), 0)
    sh = max(0.0, 1 - abs(k - 0.04) / 0.4)
    dx = 22 * sh * math.sin(tl * 71); dy = 16 * sh * math.cos(tl * 63)
    M = cv2.getRotationMatrix2D((W / 2, H * 0.5), tilt + 0.8 * sh * math.sin(tl * 40), 1.0)
    M[0, 2] += dx; M[1, 2] += dy
    return cv2.warpAffine(arr, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


# ---------- stack: 3D cash stacks rising brick by brick ----------
def k_stack(img, d, sp, s, t, cues):
    from . import voxel, env3d
    env = env3d.name(sp.get("env"))
    stacks = sp.get("stacks", [])[:3]
    n = max(1, len(stacks))
    vmax = max([float(x.get("value", 0)) for x in stacks] + [1e-6])
    xs = {1: [0], 2: [-7, 7], 3: [-10.5, 0, 10.5]}[n]
    boxes = []; tops = []
    MAXB = 16
    for i, st in enumerate(stacks):
        ti = cues[i] if i < len(cues) else s + 0.2 + 0.6 * i
        if i == 0:
            ti = min(ti, s + 0.25)
        nb = max(1, round(MAXB * float(st.get("value", 0)) / vmax))
        p = eout((t - ti) / 0.9)
        shown = int(nb * p + 0.0001) if t >= ti else 0
        cc = col(st.get("color"), "green")
        dark = tuple(int(v * 0.62) for v in cc)
        for b in range(shown):
            yb = b * 1.05
            jit = 0.25 * math.sin(b * 2.3 + i)
            boxes.append((f"n{i}_{b}", xs[i] - 4 + jit, yb, -2.2, 8, 0.85, 4.4, cc if b % 2 == 0 else dark, 0.0, 0.0))
            boxes.append((f"band{i}_{b}", xs[i] - 0.9 + jit, yb, -2.25, 1.8, 0.86, 4.5, (235, 225, 190), 0.0, 0.0))
        if shown:
            drop = (1 - eout(((t - ti) * nb / 0.9) % 1)) * 3 if shown < nb else 0
            tops.append((xs[i], shown * 1.05 + 1.2, st, ti, shown == nb))
    SC = 32 * (1 + 0.08 * eout((t - s) / 3.0)); YAW = -0.45 + 0.9 * eio((t - s) / 3.5)
    if env:
        arr = env3d.sky(env, t)
        arr[1190:] = env3d.ENVS[env][2]
        voxel.draw_boxes(arr, env3d.ground_boxes(env), cx=540, base_y=1250, scale=SC, yaw=YAW, cam_h=9, pitch=18)
        voxel.draw_boxes(arr, env3d.layout(env, t) + boxes, cx=540, base_y=1250, scale=SC, yaw=YAW, cam_h=9, pitch=18)
    else:
        arr = np.array(img)
        voxel.draw_boxes(arr, boxes, cx=540, base_y=1250, scale=SC, yaw=YAW, cam_h=9, pitch=18, ground=voxel.SAND)
    pil = Image.fromarray(arr); d2 = ImageDraw.Draw(pil)
    title_pill(d2, sp.get("title"), t, s)
    for i, st in enumerate(stacks):
        lab = str(st.get("label", ""))
        sx = 540 + xs[i] * SC * math.cos(YAW) * 1.0
        d2.text((sx, 1300), lab, font=fit_font(d2, lab, FB, 40, 300), fill=WHT, anchor="mm")
    for (x, h, st, ti, done) in tops:
        sx = 540 + x * SC * math.cos(YAW); sy = 1250 - (h + 1.6) * SC * 0.95
        disp = str(st.get("display", fmt_num(float(st.get("value", 0)))))
        a = ease((t - ti - 0.85) / 0.3)
        if a > 0:
            f = fit_font(d2, disp, FX, 52, 320); tw = d2.textlength(disp, font=f)
            cc = col(st.get("color"), "green")
            d2.rounded_rectangle((sx - tw / 2 - 20, sy - 36, sx + tw / 2 + 20, sy + 36), 22, fill=mixc(cc, a))
            d2.text((sx, sy), disp, font=f, fill=mixc(BG, a, cc), anchor="mm")
    takeaway(d2, sp.get("takeaway"), t, max([c_ for c_ in cues] + [s]) + 1.2, y=1420)
    return np.array(pil)


# ---------- cta: question + character + pulsing Instagram-style comment button ----------
def _comment_icon(d, x, y, r, colr, w=6):
    d.ellipse((x - r, y - r, x + r, y + r * 0.92), outline=colr, width=w)
    d.polygon([(x - r * 0.75, y + r * 0.45), (x - r * 1.05, y + r * 1.15), (x - r * 0.25, y + r * 0.82)], fill=colr)


def k_cta(img, d, sp, s, t, cues):
    from . import voxel
    tl = t - s
    c = col(sp.get("color"), "gold")
    # question (Poppins Bold), words pop in
    words = str(sp.get("text", "")).split()
    hl = {w.lower().strip("?.,!") for w in str(sp.get("highlight", "")).split()}
    f = font(FB, 78); lines = wrap_words(d, words, f, 900)
    lh = 96; y0 = 520 - (len(lines) - 1) * lh / 2; k = 0
    for li, ln in enumerate(lines):
        lw = d.textlength(" ".join(ln), font=f); x = W / 2 - lw / 2; y = y0 + li * lh
        for wd in ln:
            p = eout((tl - 0.05 - k * 0.06) / 0.25); k += 1
            if p > 0:
                cc = c if wd.lower().strip("?.,!") in hl else WHT
                d.text((x, y + 30 * (1 - p)), wd, font=f, fill=mixc(cc, p), anchor="lm")
            x += d.textlength(wd + " ", font=f)
    arr = np.array(img)
    # character
    a = eout(tl / 0.4)
    q = tl / 0.42
    lift = 14 * (1 - q) ** 2 if q < 1 else 0.6 * math.sin(min(1.0, (q - 1) * 2.2) * math.pi) * math.exp(-(q - 1))
    if str(sp.get("who", "riya")).lower() == "none":
        pil = Image.fromarray(arr); d2 = ImageDraw.Draw(pil)
        pb = eout(tl / 0.45); pr = (88 + 10 * math.sin(tl * 4)) * (0.4 + 0.6 * pb)
        for r_i in range(3):
            ph = (tl * 0.6 + r_i / 3) % 1
            rr = pr + ph * 150
            d2.ellipse((540 - rr, 880 - rr, 540 + rr, 880 + rr), outline=mixc(c, (1 - ph) * 0.55 * pb), width=5)
        _comment_icon(d2, 540, 872, pr, mixc(c, pb), w=12)
        for j in range(3):
            dp = ease((tl - 0.35 - j * 0.12) / 0.2) * (0.6 + 0.4 * abs(math.sin(tl * 3 + j)))
            d2.ellipse((540 - 44 + j * 44 - 11, 860 - 11, 540 - 44 + j * 44 + 11, 860 + 11), fill=mixc(c, dp))
    else:
        voxel.platform(arr, 540, 1108, rx=170, color=c, a=a)
        voxel.draw_boxes(arr, voxel.char_boxes(sp.get("who", "riya"), sp.get("mood", "happy"), "", t=tl, oy=lift), cx=540, base_y=1100,
                         scale=22, yaw=-0.35 + 0.7 * eio(tl / 2.5), pitch=14)
        pil = Image.fromarray(arr); d2 = ImageDraw.Draw(pil)
    # comment button
    tb = s + 0.45
    if t >= tb:
        p = eout((t - tb) / 0.35)
        pulse = 1 + 0.05 * math.sin((t - tb) * 7)
        label = str(sp.get("button", "Comment karo"))
        fb = font(FB, 52); tw = d2.textlength(label, font=fb)
        bw = (tw + 170) * pulse * (0.6 + 0.4 * p); bh = 118 * pulse * (0.6 + 0.4 * p)
        cx, cy = W / 2, 1240
        # ripples (tap)
        for r_i in range(2):
            ph = ((t - tb) * 1.1 + r_i * 0.5) % 1
            rr = 40 + ph * 160
            d2.rounded_rectangle((cx - bw / 2 - rr * 0.6, cy - bh / 2 - rr * 0.3, cx + bw / 2 + rr * 0.6, cy + bh / 2 + rr * 0.3), 80,
                                 outline=mixc(c, (1 - ph) * 0.8 * p), width=4)
        d2.rounded_rectangle((cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2), int(bh / 2), fill=mixc(WHT, p))
        ix = cx - bw / 2 + 70 * pulse
        _comment_icon(d2, ix, cy - 4, 26 * pulse, mixc(BG, p, WHT))
        d2.text((ix + 50 * pulse, cy), label, font=font(FB, max(10, int(52 * pulse * (0.6 + 0.4 * p)))), fill=mixc(BG, p, WHT), anchor="lm")
        # finger tap
        tp = (t - tb) % 1.2
        fx_, fy_ = cx + bw / 2 - 40, cy + 30 + 60 * max(0.0, 1 - tp / 0.25) + 60 * max(0.0, (tp - 0.6) / 0.6)
        d2.ellipse((fx_ - 26, fy_ - 26, fx_ + 26, fy_ + 26), fill=mixc((255, 220, 190), p), outline=mixc(BG, p, WHT), width=4)
        kw = sp.get("keyword")
        if kw:
            k2 = ease((t - tb - 0.4) / 0.3)
            txt = f"Likho: {kw}"; fk = font(FB, 44); kw_w = d2.textlength(txt, font=fk)
            d2.rounded_rectangle((W / 2 - kw_w / 2 - 26, 1362, W / 2 + kw_w / 2 + 26, 1426), 32, fill=mixc(c, k2))
            d2.text((W / 2, 1394), txt, font=fk, fill=mixc(BG, k2, c), anchor="mm")
    return np.array(pil)


_MAPS = {}


def k_map(img, d, sp, s, t, cues):
    from . import map3d
    key = id(sp)
    if key not in _MAPS:
        _MAPS[key] = map3d.Scene(sp)
    return map3d.frame(sp, s, t, cues, _MAPS[key])


# ---------- real logos / photos (Wikimedia Commons, see webimg.py) ----------
_PICS = {}


def _pic(ref):
    if not ref:
        return None
    if ref not in _PICS:
        from . import webimg
        m = webimg.resolve(ref)
        im = None
        if m:
            try:
                im = Image.open(m["path"]).convert("RGBA")
            except Exception:  # noqa: BLE001
                im = None
        _PICS[ref] = im
    return _PICS[ref]


def _logo_ref(sp):
    return sp.get("logo") or sp.get("img") or (f"search:{sp['name']} logo" if sp.get("name") else None)


def _rounded_mask(w, h, r):
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), r, fill=255)
    return m


def _logo_card(pic, name, w, h, accent):
    """White card with the logo fitted inside (or the name, if no logo was found)."""
    card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle((0, 0, w - 1, h - 1), int(min(w, h) * 0.12), fill=(250, 250, 250, 255), outline=accent + (255,), width=6)
    pad = int(min(w, h) * 0.14)
    if pic is not None:
        lw, lh = w - 2 * pad, h - 2 * pad
        sc = min(lw / pic.width, lh / pic.height)
        lg = pic.resize((max(1, int(pic.width * sc)), max(1, int(pic.height * sc))), Image.LANCZOS)
        card.alpha_composite(lg, ((w - lg.width) // 2, (h - lg.height) // 2))
    else:
        nm = str(name or "?")
        f = fit_font(cd, nm, FX, int(h * 0.22), w - 2 * pad, 30)
        cd.text((w / 2, h / 2), nm, font=f, fill=(20, 20, 20), anchor="mm")
    return card


def _place(img, card, cx, cy, p, rot=0.0):
    """Pop-in (scale from 0.6, overshoot) + small tilt, alpha-composited at centre."""
    if p <= 0:
        return
    sc = 0.6 + 0.4 * eout(p) + 0.06 * math.sin(min(p, 1) * math.pi)
    c = card.resize((max(1, int(card.width * sc)), max(1, int(card.height * sc))), Image.LANCZOS)
    if abs(rot) > 0.05:
        c = c.rotate(rot, resample=Image.BICUBIC, expand=True)
    if p < 1:
        a = c.getchannel("A").point(lambda v: int(v * min(1, p * 1.6)))
        c.putalpha(a)
    base = img if img.mode == "RGBA" else None
    if base is None:
        img.paste(c, (int(cx - c.width / 2), int(cy - c.height / 2)), c)
    else:
        base.alpha_composite(c, (int(cx - c.width / 2), int(cy - c.height / 2)))


def _shadow(d, cx, cy, w, h, p):
    if p > 0:
        d.ellipse((cx - w * 0.42, cy + h * 0.52, cx + w * 0.42, cy + h * 0.52 + 46), fill=mixc((34, 34, 38), p * 0.8))


def k_logo(img, d, sp, s, t, cues):
    title_pill(d, sp.get("title"), t, s)
    t0 = cues[0] if cues else s + 0.1
    t0 = min(t0, s + 0.25)
    c = col(sp.get("color"), "gold")
    p = (t - t0) / 0.45
    bob = 10 * math.sin((t - s) * 2.2)
    rot = 4 * math.sin((t - s) * 1.3) * min(1, max(0, p))
    card = _logo_card(_pic(_logo_ref(sp)), sp.get("name"), 600, 600, c)
    _shadow(d, W / 2, 840, 600, 600, min(1, max(0, p)))
    burst(d, W / 2, 840, t - t0 - 0.4, c, r0=330, r1=520)
    _place(img, card, W / 2, 840 + bob, p, rot)
    lab = sp.get("label")
    if lab:
        q = ease((t - t0 - 0.4) / 0.35)
        d.text((W / 2, 1210), lab, font=fit_font(d, lab, FB, 52, 920), fill=mixc(WHT, q), anchor="mm")
    return img


def k_versus(img, d, sp, s, t, cues):
    title_pill(d, sp.get("title"), t, s)
    L, R = sp.get("left", {}), sp.get("right", {})
    tl = s + 0.08
    tr = max(cues[1] if len(cues) > 1 else tl + 0.6, tl + 0.35)
    for side, x0, tt, dirn in ((L, 285, tl, -1), (R, 795, tr, 1)):
        p = (t - tt) / 0.4
        if p <= 0:
            continue
        c = col(side.get("color"), "grey")
        slide = 260 * (1 - eout(min(1, p))) * dirn
        bob = 8 * math.sin((t - s) * 2.0 + x0)
        card = _logo_card(_pic(_logo_ref(side)), side.get("name"), 400, 400, c)
        _place(img, card, x0 + slide, 820 + bob, p, -3 * dirn * min(1, p))
        q = ease((t - tt - 0.3) / 0.3)
        nm = side.get("name")
        if nm:
            d.text((x0, 1070), str(nm), font=fit_font(d, str(nm), FB, 46, 440), fill=mixc(WHT, q), anchor="mm")
        disp = side.get("display")
        if disp:
            d.text((x0, 1150), str(disp), font=fit_font(d, str(disp), FX, 70, 440, 34), fill=mixc(c, q), anchor="mm")
    p = ease((t - tr - 0.15) / 0.3)
    if p > 0:
        r = 62 * (0.5 + 0.5 * eout((t - tr - 0.15) / 0.3))
        d.ellipse((W / 2 - r, 820 - r, W / 2 + r, 820 + r), fill=mixc(COL["red"], p), outline=BG, width=8)
        d.text((W / 2, 820), str(sp.get("vs", "VS")), font=font(FX, 44), fill=mixc(WHT, p), anchor="mm")
        burst(d, W / 2, 820, t - tr - 0.15, COL["red"], r0=80, r1=260)
    takeaway(d, sp.get("takeaway"), t, tr + 0.7)
    return img


def k_photo(img, d, sp, s, t, cues):
    title_pill(d, sp.get("title"), t, s)
    t0 = min(cues[0] if cues else s + 0.1, s + 0.2)
    pic = _pic(sp.get("img") or sp.get("logo"))
    c = col(sp.get("color"), "gold")
    fw, fh = 900, 680
    p = (t - t0) / 0.4
    if pic is None:
        return k_logo(img, d, {**sp, "logo": None, "img": None}, s, t, cues)
    z = 1.0 + 0.10 * min(1, max(0, (t - t0) / 3.0))
    sc = max(fw / pic.width, fh / pic.height) * z
    big = pic.convert("RGB").resize((max(fw, int(pic.width * sc)), max(fh, int(pic.height * sc))), Image.LANCZOS)
    dx = int((big.width - fw) * (0.5 + 0.3 * math.sin((t - s) * 0.5)))
    dy = int((big.height - fh) / 2)
    crop = big.crop((dx, dy, dx + fw, dy + fh)).convert("RGBA")
    crop.putalpha(_rounded_mask(fw, fh, 40))
    frame_ = Image.new("RGBA", (fw + 16, fh + 16), (0, 0, 0, 0))
    ImageDraw.Draw(frame_).rounded_rectangle((0, 0, fw + 15, fh + 15), 46, fill=c + (255,))
    frame_.alpha_composite(crop, (8, 8))
    _place(img, frame_, W / 2, 830, p, 2.0 * math.sin((t - s) * 0.9) * min(1, max(0, p)))
    lab = sp.get("label")
    if lab:
        q = ease((t - t0 - 0.35) / 0.35)
        f = fit_font(d, lab, FB, 48, 860); tw = d.textlength(lab, font=f)
        d.rounded_rectangle((W / 2 - tw / 2 - 30, 1215 - 38, W / 2 + tw / 2 + 30, 1215 + 38), 38, fill=mixc(PILL, q))
        d.text((W / 2, 1215), lab, font=f, fill=mixc(WHT, q), anchor="mm")
    return img


# ---------- set: the thing the script talks about, as a 3D prop on a lit stage (FSSAI building, ATM, data center...) ----------
_GROUND = {}


def _stage(t):
    """Black world with a dim horizon glow and a warm-lit floor (mostly black, never empty)."""
    if "bg" not in _GROUND:
        g = np.zeros((H, W, 3), np.uint8)
        yy = np.arange(H)[:, None].astype(np.float32)
        hz = 1010.0
        sky = np.clip(1 - np.abs(yy - hz) / 520.0, 0, 1) ** 2
        g[:] = (np.array([18, 22, 44], np.float32)[None, :] * sky).astype(np.uint8)[:, None, :]
        _GROUND["bg"] = g
    arr = _GROUND["bg"].copy()
    return arr


def _spot(arr, cx, cy, rx, ry, color=(255, 196, 120), a=0.35):
    key = ("spot", int(cx), int(cy), int(rx), int(ry), color)
    if key not in _GROUND:
        lay = np.zeros((H // 4, W // 4, 3), np.uint8)
        cv2.ellipse(lay, (int(cx / 4), int(cy / 4)), (int(rx / 4), int(ry / 4)), 0, 0, 360, color, -1, cv2.LINE_AA)
        lay = cv2.GaussianBlur(lay, (0, 0), 15)
        _GROUND[key] = cv2.resize(lay, (W, H), interpolation=cv2.INTER_LINEAR)
    cv2.addWeighted(arr, 1.0, _GROUND[key], a, 0, dst=arr)


def _fx_overlay(d, fx, x, y, t, tc):
    p = ease((t - tc) / 0.3)
    if p <= 0 or not fx:
        return
    if fx == "x":
        r = 120 * (1.4 - 0.4 * eout((t - tc) / 0.25))
        w = int(26 * p)
        d.line((x - r, y - r, x + r, y + r), fill=mixc(COL["red"], p), width=w)
        d.line((x - r, y + r, x + r, y - r), fill=mixc(COL["red"], p), width=w)
    elif fx == "error":
        b = 8 * math.sin(t * 6)
        r = 70
        d.polygon([(x, y - r + b), (x + r * 1.1, y + r * 0.8 + b), (x - r * 1.1, y + r * 0.8 + b)], fill=mixc((240, 190, 30), p), outline=mixc((40, 30, 0), p))
        d.text((x, y + 18 + b), "!", font=font(FX, 90), fill=mixc((30, 20, 0), p), anchor="mm")
    elif fx == "check":
        r = 70
        d.ellipse((x - r, y - r, x + r, y + r), fill=mixc(COL["green"], p))
        d.line((x - r * 0.45, y, x - r * 0.1, y + r * 0.38, x + r * 0.5, y - r * 0.35), fill=mixc(WHT, p), width=16, joint="curve")
    elif fx == "lock":
        b = 6 * math.sin(t * 4)
        d.rounded_rectangle((x - 60, y - 20 + b, x + 60, y + 70 + b), 14, fill=mixc((240, 190, 40), p))
        d.arc((x - 40, y - 80 + b, x + 40, y + 20 + b), 180, 360, fill=mixc((240, 190, 40), p), width=16)
    elif fx in ("up", "down"):
        up = fx == "up"; c = COL["green"] if up else COL["red"]
        k = (t - tc) % 1.0
        oy = (-40 if up else 40) * k
        pts = [(x, y - 70 + oy), (x + 60, y + oy), (x + 22, y + oy), (x + 22, y + 70 + oy), (x - 22, y + 70 + oy), (x - 22, y + oy), (x - 60, y + oy)]
        if not up:
            pts = [(px, 2 * y - py + 2 * oy) for px, py in pts]
        d.polygon(pts, fill=mixc(c, p))


def k_set(img, d, sp, s, t, cues):
    from . import props, voxel
    tl = t - s
    names = sp.get("set") or sp.get("prop") or "govt"
    names = names if isinstance(names, list) else [names]
    items = [n for n in (props.name(n) for n in names[:3]) if n]
    if not items:
        items = ["govt"]
    who = sp.get("who")
    # layout along x
    widths = {"govt": 34, "bank": 30, "atm": 11, "phone": 12, "laptop": 16, "datacenter": 30, "clock": 22, "factory": 32, "shop": 24,
              "tower": 14, "house": 18, "truck": 22, "scooter": 15, "safe": 16, "product": 12, "cart": 18, "billboard": 22, "court": 34,
              "gold": 20, "globe": 16, "crowd": 40, "trophy": 12, "warehouse": 34, "car": 15}
    total = sum(widths.get(n, 20) for n in items) + 6 * (len(items) - 1) + (12 if who else 0)
    x = -total / 2 + (12 if who else 0)
    boxes, panels = [], []
    for i, n in enumerate(items):
        wdt = widths.get(n, 20)
        cxp = x + wdt / 2
        q = (tl - 0.12 * i) / 0.5
        lift = 22 * (1 - q) ** 2 if 0 <= q < 1 else (22 if q < 0 else 0.8 * math.sin(min(1.0, (q - 1) * 2.5) * math.pi) * math.exp(-(q - 1)))
        spi = dict(sp); spi.pop("who", None)
        if i > 0:
            spi["label"] = sp.get(f"label{i + 1}", "" if n not in ("govt", "court", "bank") else sp.get("label"))
            spi["screen"] = sp.get(f"screen{i + 1}", sp.get("screen"))
        bx, pn = props.PROPS[n](spi, max(0.0, tl - 0.3))
        boxes += [(b[0] + f"_{i}", b[1] + cxp, b[2] + lift, b[3], b[4], b[5], b[6], b[7], b[8], b[9]) for b in bx]
        panels += [dict(p, _dx=cxp, _dy=lift) for p in pn]
        x += wdt + 6
    span = max(total, 30)
    scale = min(38.0, 860.0 / span) * (1 + 0.10 * eio(tl / 3.0))
    yaw = -0.26 + 0.52 * eio(tl / 3.4) + 0.03 * math.sin(tl * 1.7)
    base_y = 1330
    arr = _stage(t)
    cb = []
    if who:
        q = (tl - 0.25) / 0.42
        lift = 14 * (1 - q) ** 2 if 0 <= q < 1 else (14 if q < 0 else 0.7 * math.sin(min(1.0, (q - 1) * 2.2) * math.pi) * math.exp(-(q - 1)))
        cb = voxel.char_boxes(who, sp.get("mood", "explain"), sp.get("hold", ""), t=tl, ph=0.4, ox=-total / 2 + 6, oy=lift, oz=7)
    if voxel.gl_on():
        pl = []
        for p in panels:
            if p["kind"] == "globe":
                continue
            x0, y0, z0 = p["x"] + p["_dx"], p["y"] + p["_dy"], p["z"] + 0.03
            img_p = props.panel_img(p, max(0.0, tl - 0.35), int(max(64, p["w"] * 40)), int(max(48, p["h"] * 40)))
            pl.append({"img": img_p, "quad": [[x0, y0 + p["h"], z0], [x0 + p["w"], y0 + p["h"], z0], [x0 + p["w"], y0, z0], [x0, y0, z0]]})
        voxel.draw_boxes(arr, boxes + cb, cx=540, base_y=base_y, scale=scale, yaw=yaw, pitch=14, panels=pl, ground=voxel.SAND)
        for p in panels:
            if p["kind"] == "globe":
                props.draw_panel(arr, p, max(0.0, tl - 0.35), 540, base_y, scale, yaw, 14, dx=p["_dx"], dy=p["_dy"])
    else:
        _spot(arr, 540, base_y - 20, 520, 150, a=0.55)
        ground = [("ground", -300, -0.6, -260, 600, 0.6, 300, (58, 46, 36), 0.0, 0.0)]
        voxel.draw_boxes(arr, ground, cx=540, base_y=base_y, scale=scale, yaw=yaw, pitch=14)
        _spot(arr, 540, base_y - 40, 380, 110, a=0.5)
        voxel.draw_boxes(arr, boxes, cx=540, base_y=base_y, scale=scale, yaw=yaw, pitch=14)
        for p in panels:
            props.draw_panel(arr, p, max(0.0, tl - 0.35), 540, base_y, scale, yaw, 14, dx=p["_dx"], dy=p["_dy"])
        if cb:
            voxel.draw_boxes(arr, cb, cx=540, base_y=base_y, scale=scale, yaw=yaw, pitch=14)
    im2 = Image.fromarray(arr); d2 = ImageDraw.Draw(im2)
    title_pill(d2, sp.get("title"), t, s)
    tc = cues[0] if cues else s + 0.7
    fx = sp.get("fx")
    if fx in ("x", "check", "error", "lock", "up", "down"):
        _fx_overlay(d2, fx, 540 + (60 if who else 0), base_y - 14 * scale * (1 if fx != "x" else 0.6), t, tc)
    if fx in ("fire", "smoke"):
        top = props.project([(sum(widths.get(n, 20) for n in items[:1]) / 2 - total / 2 + (12 if who else 0) + (11 if items[0] == "factory" else 0), 20 if items[0] == "factory" else 14, -7)],
                            540, base_y, scale, yaw, pitch=14)[0]
        smoke_x, smoke_y = float(top[0]), float(top[1])
        for k in range(26):
            ph = (tl * 0.9 + k * 0.137) % 1.0
            px = smoke_x + math.sin(k * 7.1) * 40 + ph * 120 + math.sin(tl * 2 + k) * 14
            py = smoke_y - ph * 420
            r = 18 + ph * 50
            c = (255, 120 + int(80 * (1 - ph)), 40) if fx == "fire" and ph < 0.4 else (90, 90, 96)
            d2.ellipse((px - r, py - r, px + r, py + r), fill=mixc(c, (1 - ph) * 0.8))
    if fx == "coins":
        for (x0, y0, spd, r, a0, sp_) in _RAIN:
            yy = y0 * 400 + (t - s) * spd
            if -60 < yy < 1500:
                _coin(d2, x0, yy, r, a0 + (t - s) * sp_, 1.0)
    if who and sp.get("say"):
        tb = cues[1] if len(cues) > 1 else s + 0.7
        sx = 540 + (-total / 2 + 6) * scale * math.cos(yaw)
        _bubble(d2, sx + 60, base_y - 20.5 * scale, sp.get("say"), ease((t - tb) / 0.3), sx + 20)
    return np.array(im2)


DRAW = {"cta": k_cta, "impact": k_impact, "stack": k_stack, "character": k_character, "map": k_map, "headline": k_headline, "number": k_number, "compare": k_compare, "line": k_line, "percent": k_percent, "list": k_list, "logo": k_logo, "versus": k_versus, "photo": k_photo, "set": k_set}


def frame(kind, spec, s, t, cues):
    if kind == "map":
        return k_map(None, None, spec, s, t, cues)
    img = Image.fromarray(bg(t))
    if kind in ("logo", "versus", "photo"):
        img = img.convert("RGBA")
    d = ImageDraw.Draw(img)
    out = DRAW[kind](img, d, spec, s, t, cues)
    if isinstance(out, Image.Image) and out.mode == "RGBA":
        out = out.convert("RGB")
    return np.array(out) if isinstance(out, Image.Image) else out


def cue_words(kind, spec):
    """Which spoken words trigger each element (None = automatic stagger)."""
    if kind in ("compare", "versus"):
        return [spec.get("left", {}).get("word"), spec.get("right", {}).get("word")]
    if kind == "list":
        return [(it.get("word") if isinstance(it, dict) else None) for it in spec.get("items", [])[:5]]
    if kind == "character":
        return [spec.get("word"), spec.get("word2")] if spec.get("who2") else [spec.get("word")]
    if kind == "stack":
        return [x.get("word") for x in spec.get("stacks", [])[:3]]
    if kind == "set":
        return [spec.get("word"), spec.get("word2")]
    if kind == "map":
        from . import map3d
        return map3d.cue_words(spec)
    return [spec.get("word")]
