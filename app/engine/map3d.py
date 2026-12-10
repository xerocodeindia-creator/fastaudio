"""3D-style map explainer: tilted extruded map (India states or world countries), rising highlights,
dropping pins with labels and animated arcs. India uses India's official outline (Natural Earth, India view)."""
import json, math, os
import numpy as np, cv2
from PIL import Image, ImageDraw
from .render import W, H, font, FB, FX, FS, ease, eout, eio

GEO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "geo")
_W = _S = None
COL = {"green": (34, 197, 120), "red": (255, 77, 94), "gold": (255, 194, 75), "blue": (90, 160, 255), "grey": (154, 163, 175), "white": (245, 245, 245)}
TOP = (44, 47, 54); SIDE = (20, 21, 24); EDGE = (78, 82, 92); BG = (11, 11, 11)

STATE_ALIAS = {"uttarakhand": "Uttaranchal", "odisha": "Orissa", "telangana": "Andhra Pradesh", "ladakh": "Jammu and Kashmir",
               "j&k": "Jammu and Kashmir", "jammu & kashmir": "Jammu and Kashmir", "pondicherry": "Tamil Nadu", "puducherry": "Tamil Nadu"}
COUNTRY_ALIAS = {"usa": "United States of America", "us": "United States of America", "america": "United States of America",
                 "united states": "United States of America", "uk": "United Kingdom", "britain": "United Kingdom", "england": "United Kingdom",
                 "uae": "United Arab Emirates", "dubai": "United Arab Emirates", "russia": "Russia", "china": "China", "korea": "South Korea"}
CITIES = {"mumbai": (72.88, 19.08), "delhi": (77.21, 28.61), "new delhi": (77.21, 28.61), "bengaluru": (77.59, 12.97), "bangalore": (77.59, 12.97),
          "kolkata": (88.36, 22.57), "chennai": (80.27, 13.08), "hyderabad": (78.49, 17.39), "pune": (73.86, 18.52), "ahmedabad": (72.57, 23.02),
          "surat": (72.83, 21.17), "jaipur": (75.79, 26.91), "lucknow": (80.95, 26.85), "kanpur": (80.33, 26.45), "nagpur": (79.09, 21.15),
          "indore": (75.86, 22.72), "bhopal": (77.41, 23.26), "patna": (85.14, 25.59), "dehradun": (78.03, 30.32), "chandigarh": (76.78, 30.73),
          "guwahati": (91.74, 26.14), "kochi": (76.27, 9.93), "goa": (73.83, 15.49), "varanasi": (82.97, 25.32), "srinagar": (74.8, 34.08),
          "noida": (77.39, 28.54), "gurugram": (77.03, 28.46), "gurgaon": (77.03, 28.46), "visakhapatnam": (83.22, 17.69), "amritsar": (74.87, 31.63),
          "jamnagar": (70.06, 22.47), "kutch": (69.86, 23.73), "bihar": (85.3, 25.6),
          "new york": (-74.0, 40.71), "london": (-0.13, 51.51), "dubai": (55.27, 25.2), "singapore": (103.82, 1.35), "tokyo": (139.69, 35.69),
          "beijing": (116.4, 39.9), "shanghai": (121.47, 31.23), "hong kong": (114.17, 22.32), "washington": (-77.04, 38.9), "moscow": (37.62, 55.76),
          "paris": (2.35, 48.86), "frankfurt": (8.68, 50.11), "sydney": (151.21, -33.87), "karachi": (67.0, 24.86), "dhaka": (90.41, 23.81),
          "riyadh": (46.72, 24.71), "san francisco": (-122.42, 37.77), "silicon valley": (-122.03, 37.37), "zurich": (8.54, 47.37), "seoul": (126.98, 37.57)}
REGIONS = {"india": (67.5, 6.0, 98.0, 37.6), "world": (-165, -50, 180, 75), "asia": (40, -10, 150, 55), "europe": (-12, 35, 45, 70),
           "usa": (-126, 23, -66, 50), "north america": (-140, 10, -55, 65), "south america": (-85, -56, -33, 13), "africa": (-20, -36, 52, 38),
           "middle east": (25, 12, 63, 42), "china": (72, 17, 136, 54), "south asia": (60, 5, 100, 38), "gulf": (44, 16, 60, 31)}


_yy, _xx = np.mgrid[0:H, 0:W]
FADE = np.clip(1.25 - np.hypot((_xx - W / 2) / 560.0, (_yy - 900) / 620.0), 0, 1)[..., None].astype(np.float32)
FADE = FADE * FADE * (3 - 2 * FADE)


def _load():
    global _W, _S
    if _W is None:
        _W = json.load(open(os.path.join(GEO, "world.json")))
        _S = json.load(open(os.path.join(GEO, "india_states.json")))
    return _W, _S


def _cent(rings):
    best = max(rings, key=lambda r: abs(_area(r)))
    a = np.array(best, np.float64); x, y = a[:, 0], a[:, 1]
    cr = x[:-1] * y[1:] - x[1:] * y[:-1]; A = cr.sum() / 2 or 1e-9
    return float(((x[:-1] + x[1:]) * cr).sum() / (6 * A)), float(((y[:-1] + y[1:]) * cr).sum() / (6 * A))


def _area(r):
    a = np.array(r); return 0.5 * float(np.sum(a[:-1, 0] * a[1:, 1] - a[1:, 0] * a[:-1, 1]))


def find(name):
    """-> ('state'|'country'|'city', key, (lon, lat))"""
    Wd, Sd = _load()
    n = str(name or "").strip(); low = n.lower()
    if low in CITIES:
        return "city", n, CITIES[low]
    st = STATE_ALIAS.get(low) or next((k for k in Sd if k.lower() == low), None)
    if st:
        return "state", st, _cent(Sd[st])
    c = COUNTRY_ALIAS.get(low) or next((k for k in Wd if k.lower() == low), None)
    if c and c in Wd:
        return "country", c, _cent(Wd[c]["r"])
    return None, n, None


def _lonlat_bbox(sp):
    reg = str(sp.get("region", "")).lower()
    if isinstance(sp.get("bbox"), list) and len(sp["bbox"]) == 4:
        return tuple(sp["bbox"]), reg
    if reg in REGIONS:
        return REGIONS[reg], reg
    pts = []
    for it in sp.get("highlight", []) + sp.get("pins", []):
        k, _, ll = find(it.get("name") or it.get("place"))
        if ll:
            pts.append(ll)
    for a in sp.get("arrows", []):
        for e in ("from", "to"):
            k, _, ll = find(a.get(e))
            if ll:
                pts.append(ll)
    if not pts:
        return REGIONS["india"], "india"
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    if all(67 <= x <= 98 and 6 <= y <= 38 for x, y in pts):
        return REGIONS["india"], "india"
    pad = max(8, (max(xs) - min(xs)) * 0.25)
    return (min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad), "auto"


class Scene:
    def __init__(self, sp):
        self.sp = sp
        (x0, y0, x1, y1), self.reg = _lonlat_bbox(sp)
        lat0 = math.radians((y0 + y1) / 2); self.kx = math.cos(lat0)
        w = (x1 - x0) * self.kx; h = (y1 - y0)
        self.s = min(980 / w, 1000 / h)               # px per degree on the flat plane
        self.c = ((x0 + x1) / 2, (y0 + y1) / 2)
        Wd, Sd = _load()
        self.india_mode = self.reg == "india"
        hl = {}
        for it in sp.get("highlight", []):
            k, key, ll = find(it.get("name"))
            if key:
                hl[key] = it
        self.hl = hl
        polys = []
        if self.india_mode:
            for name, d in Wd.items():
                if name == "India":
                    continue
                for r in d["r"]:
                    polys.append((name, r, False))
            for name, rings in Sd.items():
                for r in rings:
                    polys.append((name, r, True))
        else:
            for name, d in Wd.items():
                for r in d["r"]:
                    polys.append((name, r, True))
        self.polys = []
        for name, r, main in polys:
            a = np.array(r, np.float32)
            if a[:, 0].max() < x0 - 25 or a[:, 0].min() > x1 + 25 or a[:, 1].max() < y0 - 25 or a[:, 1].min() > y1 + 25:
                continue
            self.polys.append((name, self.flat(a), main))

    def flat(self, a):
        a = np.asarray(a, np.float32)
        return np.stack([(a[..., 0] - self.c[0]) * self.kx * self.s, -(a[..., 1] - self.c[1]) * self.s], -1)

    def focus(self):
        if not hasattr(self, "_f"):
            pts = []
            for it in self.sp.get("highlight", []) + self.sp.get("pins", []):
                _, _, ll = find(it.get("name") or it.get("place"))
                if ll:
                    pts.append(ll)
            self._f = self.flat(np.array(pts, np.float32)).mean(0) if pts else np.zeros(2, np.float32)
        return self._f

    def M(self, t, s):
        p = eio((t - s) / 3.2)
        z = 0.92 + 0.38 * p
        fx, fy = self.focus() * 0.55 * p
        tilt = 0.18 + 0.16 * p
        src = np.float32([[-500 + fx, -500 + fy], [500 + fx, -500 + fy], [500 + fx, 500 + fy], [-500 + fx, 500 + fy]])
        cy = 900
        top_w, bot_w = 500 * (1 - tilt) * z, 500 * (1 + tilt * 0.25) * z
        dst = np.float32([[W / 2 - top_w, cy - 400 * z], [W / 2 + top_w, cy - 400 * z], [W / 2 + bot_w, cy + 430 * z], [W / 2 - bot_w, cy + 430 * z]])
        return cv2.getPerspectiveTransform(src, dst)

    def P(self, pts, M):
        return cv2.perspectiveTransform(np.asarray(pts, np.float32).reshape(-1, 1, 2), M).reshape(-1, 2)


def _t(it, cues_map, key, s, i):
    return cues_map.get(key, s + 0.35 + 0.5 * i)


def frame(sp, s, t, cues, sc=None):
    sc = sc or Scene(sp)
    img = np.zeros((H, W, 3), np.uint8); img[:] = BG
    M = sc.M(t, s)
    a_in = ease((t - s) / 0.5)
    # cue times: order = highlights, pins, arrows
    items = [("h", it) for it in sp.get("highlight", [])] + [("p", it) for it in sp.get("pins", [])] + [("a", it) for it in sp.get("arrows", [])]
    tm = {}
    for i, (k, it) in enumerate(items):
        tm[id(it)] = cues[i] if i < len(cues) else s + 0.4 + 0.5 * i
    # map body: side (extrusion) then top
    base_dy = 14
    draw_list = []
    for name, flat, main in sc.polys:
        pr = sc.P(flat, M)
        it = sc.hl.get(name)
        rise = 0.0; colr = None
        if it is not None:
            p = eout((t - tm[id(it)]) / 0.5)
            rise = 34 * p; colr = COL.get(str(it.get("color", "gold")).lower(), COL["gold"])
            colr = tuple(int(TOP[i] + (colr[i] - TOP[i]) * p) for i in range(3))
        top = TOP if main else (28, 30, 34)
        if not main:
            top = (26, 27, 31)
        draw_list.append((rise, pr, top if colr is None else colr, main))
    draw_list.sort(key=lambda d: d[0])
    for rise, pr, col, main in draw_list:
        poly = np.round(pr * 4).astype(np.int32)
        dy = int((base_dy + rise) * 4 * a_in)
        side = poly.copy(); side[:, 1] += dy
        cv2.fillPoly(img, [side], SIDE, cv2.LINE_AA, shift=2)
        topp = poly.copy(); topp[:, 1] -= int(rise * 4 * a_in) - 0
        c = tuple(int(BG[i] + (col[i] - BG[i]) * a_in) for i in range(3))
        cv2.fillPoly(img, [topp], c, cv2.LINE_AA, shift=2)
        cv2.polylines(img, [topp], True, EDGE if main else (40, 42, 46), 1, cv2.LINE_AA, shift=2)
    img = (BG + (img.astype(np.float32) - BG) * FADE).astype(np.uint8)
    pil = Image.fromarray(img); d = ImageDraw.Draw(pil)
    # title
    title = sp.get("title")
    if title:
        p = ease((t - s) / 0.35); f = font(FB, 40); tw = d.textlength(title, font=f); y = 470
        d.rounded_rectangle((W / 2 - tw / 2 - 34, y - 40, W / 2 + tw / 2 + 34, y + 40), 40, fill=tuple(int(BG[i] + ((40, 40, 42)[i] - BG[i]) * p) for i in range(3)))
        d.text((W / 2, y), title, font=f, fill=tuple(int(BG[i] + (245 - BG[i]) * p) for i in range(3)), anchor="mm")

    def lab(x, y, text, col, p, big=False):
        if not text or p <= 0:
            return
        f = font(FX if big else FB, 40 if big else 34); tw = d.textlength(text, font=f)
        x = min(max(x, tw / 2 + 40), W - tw / 2 - 40); y = y - 12 * (1 - p)
        fill = tuple(int(BG[i] + (col[i] - BG[i]) * p) for i in range(3))
        d.rounded_rectangle((x - tw / 2 - 20, y - 30, x + tw / 2 + 20, y + 30), 22, fill=fill)
        d.text((x, y), text, font=f, fill=tuple(int(fill[i] + (11 - fill[i]) * p) for i in range(3)), anchor="mm")

    # highlight labels
    for it in sp.get("highlight", []):
        k, key, ll = find(it.get("name"))
        if not ll:
            continue
        p = ease((t - tm[id(it)] - 0.3) / 0.3)
        x, y = sc.P(sc.flat([ll]), M)[0]
        col = COL.get(str(it.get("color", "gold")).lower(), COL["gold"])
        lab(x, y - 34 - 40, it.get("label"), col, p)
    # arrows
    for it in sp.get("arrows", []):
        _, _, a = find(it.get("from")); _, _, b = find(it.get("to"))
        if not a or not b:
            continue
        p = eout((t - tm[id(it)]) / 1.0)
        if p <= 0:
            continue
        A, B = sc.P(sc.flat([a, b]), M) - np.array([0, 20])
        mid = (A + B) / 2 - np.array([0, max(80, np.linalg.norm(B - A) * 0.35)])
        n = 40; us = np.linspace(0, p, n)
        curve = [((1 - u) ** 2) * A + 2 * (1 - u) * u * mid + u * u * B for u in us]
        col = COL.get(str(it.get("color", "gold")).lower(), COL["gold"])
        d.line([tuple(c) for c in curve], fill=col, width=9, joint="curve")
        hx, hy = curve[-1]; d.ellipse((hx - 14, hy - 14, hx + 14, hy + 14), fill=col)
        if p > 0.95:
            q = ease((t - tm[id(it)] - 1.0) / 0.3)
            m = 0.25 * A + 0.5 * mid + 0.25 * B
            lab(m[0], m[1] - 30, it.get("label"), col, q, big=True)
    # pins
    for it in sp.get("pins", []):
        _, _, ll = find(it.get("place") or it.get("name"))
        if ll is None and "lon" in it:
            ll = (it["lon"], it["lat"])
        if not ll:
            continue
        t0 = tm[id(it)]
        if t < t0:
            continue
        x, y = sc.P(sc.flat([ll]), M)[0]
        p = (t - t0) / 0.45
        drop = 0 if p >= 1 else (1 - eout(p)) * -160
        bounce = 10 * math.sin(min(1, max(0, p - 1)) * math.pi) if p < 2 else 0
        col = COL.get(str(it.get("color", "red")).lower(), COL["red"])
        hy = y - 70 + drop - bounce
        d.ellipse((x - 16, y - 6, x + 16, y + 6), fill=(5, 5, 5))
        d.line((x, y, x, hy), fill=(230, 230, 230), width=5)
        d.ellipse((x - 22, hy - 22, x + 22, hy + 22), fill=col, outline=(245, 245, 245), width=4)
        lab(x, hy - 62, it.get("label") or it.get("place"), col, ease((t - t0 - 0.35) / 0.3))
    tk = sp.get("takeaway")
    if tk:
        last = max([tm[id(it)] for _, it in items] + [s]) + 1.0
        p = ease((t - last) / 0.35)
        if p > 0:
            f = font(FX, 46)
            d.text((W / 2, 1330), tk, font=f, fill=tuple(int(BG[i] + ((255, 77, 94)[i] - BG[i]) * p) for i in range(3)), anchor="mm")
    return np.array(pil)


def cue_count(sp):
    return len(sp.get("highlight", [])) + len(sp.get("pins", [])) + len(sp.get("arrows", []))


def cue_words(sp):
    return [it.get("word") for it in sp.get("highlight", []) + sp.get("pins", []) + sp.get("arrows", [])]
